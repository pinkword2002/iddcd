"""Finite relational task, competing routes, feedback-driven acquisition and transfer."""
from __future__ import annotations
from dataclasses import dataclass
from itertools import product,combinations
import numpy as np
from .access import Workspace

SPEC=((),)+tuple(s for k in (1,2,3) for s in combinations(range(8),k))
CUBE=np.array(list(product((-1,1),repeat=8)),dtype=int)
TRAIN=CUBE[CUBE.prod(1)==1]
SEALED=CUBE[CUBE.prod(1)==-1]


def encode(x):
    return np.stack([np.prod(x[...,list(s)],axis=-1) for s in SPEC],axis=-1)


F=encode(TRAIN)
T=encode(SEALED)
K=len(SPEC)
EPS=1e-12


@dataclass(frozen=True)
class Pathway:
    strategy: str='disagreement'
    slots: int=2
    compile_on: bool=True
    access: bool=True
    report: bool=True
    bypass: bool=False
    def __post_init__(self):
        if self.strategy not in ('random','disagreement','coverage'):
            raise ValueError('unknown selector')
        if type(self.slots)!=int or not 0<=self.slots<=3:raise ValueError('invalid slots')


class Environment:
    """The agent is never passed this object. Sixteen to 32 pools, shared by attempt."""
    def __init__(self,n,seed,degree=2,noise=.05,random=False):
        if degree not in (2,3) or not 0<=noise<=.5:raise ValueError('task')
        self.n=n
        r=np.random.default_rng(seed)
        self.key=r.integers(*( (9,37) if degree==2 else (37,K) ),size=n)
        self.sign=r.choice([-1,1],size=n)
        self.pool=np.argsort(r.random((n,len(TRAIN))),axis=1).reshape(n,32,4)
        self.flips=r.random((n,32))<(.5 if random else noise)
        self.random=random
        self.row=np.arange(n)

    def offer(self,attempts):
        if np.any((attempts<0)|(attempts>=32)):raise ValueError('no more offers')
        return self.pool[self.row,attempts]

    def evaluate(self,attempts,index,pred):
        truth=F[index,self.key]*self.sign
        seen=np.where(self.flips[self.row,attempts],-truth,truth)
        return pred==seen

    def transfer(self,agent,**kw):
        output=agent.heldout(**kw)
        return (output==T[:,self.key]*self.sign).mean(0)


class RuleBank:
    """U tracks 93 correlations. A limited automatic path sees a fixed subset.
    The wider path can use a compiled relation, and check it on subsequent events.
    """
    def __init__(self,n,path=Pathway()):
        self.n=n
        self.path=path
        self.ws=Workspace(n,path.slots,path.compile_on,path.access,path.report)
        self.rows=np.arange(n)
        self.seen=np.zeros(n,int)
        self.score=np.zeros((n,K),dtype=np.int32)
        self.current=np.zeros(n,int)
        self.candidate=np.zeros(n,int)
        self.checks=np.zeros(n,int)
        self.wrong=np.zeros(n,int)
        self.when=np.zeros(n,int)
        self.cache=np.zeros((n,32,2),int)
        self.coverage=np.zeros((n,8))
        self.licensed=np.zeros(n,bool)
        self.explicit=np.zeros(n,bool)
        self.first=np.zeros(n,int)
        self.first_report=np.zeros(n,int)
        self.last_query_cost=np.zeros(n,int)

    def proposals(self):
        # Signed, uniform rule prior + a null with the same prior as all the rules.
        # Likelihood assumes a 10% label flip; true simulator values can differ.
        logp=np.log(3.)*self.score
        pos,neg=np.exp(logp),np.exp(-logp)
        z=(.6**self.seen[:,None])/(2*K)
        denom=1+z*(pos+neg).sum(1,keepdims=True)
        posterior=(pos-neg)*z/denom
        mass=np.maximum(pos,neg)*z/denom
        return posterior,mass

    def choose(self,pool,capacity):
        if pool.shape!=(self.n,4):raise ValueError('four training indices')
        # All accessible candidates are train items. No labels or time of mastery.
        path=self.path
        use=((path.compile_on and path.access)&(capacity>0)) | path.bypass
        self.last_query_cost=np.zeros(self.n,int)
        if path.strategy=='random':return pool[:,0]
        if path.strategy=='coverage':
            # L2 norm of accumulated cue counts after each proposed pattern.
            merit=-((TRAIN[pool]+self.coverage[:,None,:])**2).sum(2)
            self.last_query_cost[:]=4*8
        else:
            p,_=self.proposals()
            # Maximize disagreement conditional on the finite rule family.
            merit=-np.abs((F[pool]*p[:,None,:]).sum(2))
            self.last_query_cost[:]=4*K
        # The ranked proposal is an automatic computation. Its use by the
        # controlled selector passes P. A separate direct route is an ablation.
        proposed=merit.argmax(1)
        if path.bypass:
            return pool[self.rows,proposed]
        offer=self.ws.transfer([('pool_index',proposed,np.rint)],np.ones((self.n,1)),
                             np.ones((self.n,1),bool),capacity)['pool_index']
        pick=np.where(use&np.isfinite(offer),offer,0).astype(int)
        return pool[self.rows,pick]

    def policy(self,recall=True):
        simple=np.abs(self.score[:,:9]).argmax(1)
        fallback=(simple+1)*np.where(self.score[self.rows,simple]>=0,1,-1)
        return np.where((self.current!=0)&recall,self.current,fallback)

    def predict(self,index,recall=True):
        r=self.policy(recall)
        return F[index,abs(r)-1]*np.sign(r)

    def heldout(self,recall=True):
        # Read only; the key, sign and test result never enter learning.
        r=self.policy(recall)
        return T[:,abs(r)-1]*np.sign(r)

    def update(self,index,pred,correct,participate,capacity=None,distraction=0.):
        n=self.n
        m=np.asarray(participate,bool)
        r=self.rows[m]
        if not len(r):return
        if self.seen[r].max()>=32:raise ValueError('more than 32 examples')
        y=np.where(correct,pred,-pred)
        self.cache[r,self.seen[r],0]=index[r]
        self.cache[r,self.seen[r],1]=y[r]
        self.seen[r]+=1
        self.score[r]+=F[index[r]]*y[r,None]
        self.coverage[r]+=TRAIN[index[r]]
        # Workspaces never see the generating rule, only a proposal estimated
        # from feedback, its conflict level and its evidence. Goal competition
        # is controlled by a measured-in-simulation distraction priority.
        _,mass=self.proposals()
        best=mass.argmax(1)
        sign=np.where(self.score[self.rows,best]>=0,1,-1)
        code=(best+1)*sign
        top=mass[self.rows,best]
        ready=(top>=.45)&(self.seen>=5)&m
        # priority of cue identity, evidence level, social interruption
        priorities=np.column_stack([.6+.4*top,.48+.4*top,np.broadcast_to(distraction,n)])
        items=[('relation',code,np.rint),('strength',top,lambda v:np.round(v,4)),
               ('social',np.broadcast_to(distraction,n),lambda v:np.round(v,2))]
        packet=self.ws.transfer(items,priorities,np.column_stack([ready,ready,m]),capacity)
        hasid=np.isfinite(packet['relation'])
        self.first[hasid&(self.first==0)]=self.seen[hasid&(self.first==0)]
        visible=hasid & self.ws.report & (self.first_report==0)
        self.first_report[visible]=self.seen[visible]
        self.explicit|=hasid
        compiled=hasid&np.isfinite(packet['strength'])
        # Same U evidence, different downstream access. The automatic subset is
        # index-defined, independent of the hidden target and matched across runs.
        basic=((best<9)|(((best-9)%4)==0))
        may_propose=ready&(basic|compiled|self.path.bypass)
        waiting=m&(self.candidate!=0)
        self.checks[waiting]+=1
        check=np.flatnonzero(waiting)
        rcheck=self.candidate[check]
        self.wrong[check]+=F[index[check],abs(rcheck)-1]*np.sign(rcheck)!=y[check]
        due=waiting&(self.checks==4)
        promote=due&(self.wrong<=1)&(self.candidate==code)&(top>=.92)
        self.current[promote]=self.candidate[promote]
        self.when[promote]=self.seen[promote]
        self.licensed[promote]=True
        self.candidate[due]=0
        start=may_propose&(self.candidate==0)&(self.current==0)
        self.candidate[start]=code[start]
        self.checks[start]=0
        self.wrong[start]=0

    def clear_episodes(self):
        """Remove raw episodes, leaving learned statistics and automatic policy."""
        self.cache.fill(0)


def practice(w,count=16,path=Pathway(), *, distraction=0.):
    if not 0<=count<=32:raise ValueError('count')
    a=RuleBank(w.n,path)
    used=np.ones(w.n,bool)
    total=np.zeros(w.n,int)
    for _ in range(count):
        ix=a.choose(w.offer(a.seen),np.full(w.n,path.slots))
        guess=a.predict(ix)
        right=w.evaluate(a.seen,ix,guess)
        a.update(ix,guess,right,used,distraction=distraction)
        total+=a.last_query_cost
    return a,total


def rehearse(agent,path=Pathway(strategy='random')):
    """Replay physical records once in a new search, no access to the world.
    Uses a fresh sufficient statistic; replaying the same feedback is NOT extra evidence.
    Only commit when an uncommitted row is now successful. No real need relief.
    """
    learner=RuleBank(agent.n,path)
    old=agent.current.copy()
    for t in range(int(agent.seen.max())):
        ix,y=agent.cache[:,t].T
        active=(t<agent.seen)&(y!=0)
        pred=learner.predict(ix)
        learner.update(ix,pred,pred==y,active)
    copy=(old==0)&(learner.current!=0)
    agent.current[copy]=learner.current[copy]
    agent.licensed[copy]=True
    agent.explicit|=learner.explicit
    return copy,learner


def evidence(agent):
    """Single term of an adaptive likelihood-ratio mixture versus iid fair labels.
    Predictable cue choice, uniform prior over the FIXED 2K signed hypotheses.
    """
    code=agent.current
    s=agent.score[agent.rows,np.maximum(0,abs(code)-1)]*np.sign(code)
    return np.where(code!=0,np.exp(np.log(.6)*agent.seen+np.log(3.)*s)/(2*K),0.)


def approved(agent,threshold=100.):
    if not threshold>0:raise ValueError('threshold')
    return agent.licensed & (evidence(agent)>=threshold)


def robust_evidence(agent):
    """Denominator maximized over all constant Bernoulli rates, including boundaries.
    Dominated pointwise by the full mixture ratio at *any* true stationary rate.
    The intercept score is the sum of observed +/-1 responses.
    """
    s=agent.score[:,0]
    n=agent.seen
    pos=(n+s)/2
    neg=(n-s)/2
    p=pos/np.maximum(n,1)
    penalty=pos*np.log(np.maximum(2*p,EPS))+neg*np.log(np.maximum(2*(1-p),EPS))
    return np.where(abs(agent.current)>1,evidence(agent)*np.exp(-penalty),0.)


def robust_approved(agent,threshold=100.):
    if not threshold>0:raise ValueError('threshold')
    return agent.licensed & (robust_evidence(agent)>=threshold)
