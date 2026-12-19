"""Finite combinatorial discovery, task-keyed memory, and bounded curriculum.
The solver never receives the generating rule, the order of future examples,
or transfer results. Only the simulator and the evaluator can use task labels."""
from itertools import product,combinations
import numpy as np
from learner import Student, Policy
from study import save,DEST,BONUS
from world import World

# 1 constant, 8 singles, 28 pairs and 56 triples. An eight-bit parity split avoids
# aliasing two distinct triples (complementary triples coincide on six-bit training).
D=8
SPECS=((),)+tuple((j,) for j in range(D))+tuple(combinations(range(D),2))+tuple(combinations(range(D),3))
END={1:9,2:37,3:93}
CUBE=np.array(list(product((-1,1),repeat=D)),dtype=int)
TRAIN=CUBE[CUBE.prod(1)==1]
SEALED=CUBE[CUBE.prod(1)==-1]
IDX=np.full((93,3),D,int)
for j,s in enumerate(SPECS):IDX[j,:len(s)]=s

def all_values(x,lo=0,hi=93):
    u=np.column_stack((x,np.ones(len(x),dtype=int)))
    return u[:,IDX[lo:hi]].prod(2)
def use(x,key,sign):
    u=np.column_stack((x,np.ones(len(x),dtype=int)))
    return np.take_along_axis(u,IDX[key],axis=1).prod(1)*sign

class Catalog:
    """Store a fitted rule with a known context ID. No target labels stored."""
    def __init__(self):self.entries={}
    def remember(self,context,model):
        self.entries[context]=(model.rule.copy(),model.sign.copy())
    def restore(self,context,model):
        if context in self.entries:
            rule,sign=self.entries[context]
            valid=(rule>=0)&(rule<END[model.limit])
            model.rule[valid]=rule[valid]
            model.sign[valid]=sign[valid]
            return valid.copy()
        return np.zeros(model.n,bool)

class Search:
    """A bounded symbolic solver. Propose a signed product, require four new checks.
    New degree families are constructed from observed examples only when unlocked."""
    def __init__(self,n,mode='grow'):
        if mode not in ('pair','grow','all'):raise ValueError('bad mode')
        self.mode=mode;self.limit=2 if mode=='pair' else 3
        self.n=n
        for key in ('seen','wrong','checked','bad','work','rejected'):
            setattr(self,key,np.zeros(n,int))
        self.degree=np.ones(n,int)
        self.rule=np.full(n,-1,int)
        self.candidate=np.full(n,-1,int)
        self.sign=np.ones(n,int)
        self.polarity=np.ones(n,int)
        self.scores=np.zeros((n,END[self.limit]),int)
        self.xhist=np.empty((n,32,D),int);self.yhist=np.empty((n,32),int)
    def active_rule(self):
        simple=np.argmax(np.abs(self.scores[:,:END[1]]),axis=1)
        direction=np.where(self.scores[np.arange(self.n),simple]>=0,1,-1)
        return np.where(self.rule>=0,self.rule,simple),np.where(self.rule>=0,self.sign,direction)
    def attempt(self,x):
        return use(x,*self.active_rule())
    def _expand(self,rows,degree):
        if not len(rows):return
        start=END[degree-1];stop=END[degree]
        # All rows in an expansion subgroup have the same number of observations.
        for count in np.unique(self.seen[rows]):
            r=rows[self.seen[rows]==count]
            X=self.xhist[r,:count].reshape(-1,D)
            Y=self.yhist[r,:count].reshape(-1,1)
            self.scores[r,start:stop]=(all_values(X,start,stop)*Y).reshape(len(r),count,-1).sum(1)
            self.work[r]+=count*(stop-start)
            self.degree[r]=degree
    def _evidence(self,r,degree):
        """Posterior of the proposed signed rule under a fixed 10% flip model.
        Give equal total mass to the null and to each available degree family."""
        n=self.seen[r,None]
        total=np.ones(len(r))
        num=np.zeros(len(r))
        for d in range(1,degree+1):
            lo,hi=(END[d-1] if d>1 else 0),END[d]
            scores=self.scores[r,lo:hi]
            # likelihood relative to independent fair labels
            common=(n/2)*np.log(.36)
            term=scores*(np.log(9)/2)
            norm=2*(hi-lo)
            total+=(np.exp(common+term)+np.exp(common-term)).sum(1)/norm
            mask=(self.candidate[r]>=lo)&(self.candidate[r]<hi)
            k=self.candidate[r[mask]]
            num[mask]=np.exp(common[mask,0]+self.scores[r[mask],k]*self.polarity[r[mask]]*np.log(9)/2)/norm
        return num/total
    def observe(self,x,pred,correct,spoke):
        # A non-participating row gets no example. A published rule is frozen during this block.
        active=spoke&(self.rule<0)
        r=np.flatnonzero(active)
        if not len(r):return
        if self.seen[r].max()>=32:raise ValueError('more than 32 examples in a block')
        y=np.where(correct,pred,-pred)
        self.xhist[r,self.seen[r]]=x[r]
        self.yhist[r,self.seen[r]]=y[r]
        self.seen[r]+=1
        self.wrong[r]+=(~correct[r]).astype(int)
        for d in range(1,self.limit+1):
            a=r[self.degree[r]==d]
            if len(a):
                hi=END[d]
                self.scores[a,:hi]+=all_values(x[a],0,hi)*y[a,None]
                self.work[a]+=hi
        waiting=active&(self.candidate>=0)
        check=np.flatnonzero(waiting)
        if len(check):
            self.checked[check]+=1
            self.bad[check]+=use(x[check],self.candidate[check],self.polarity[check])!=y[check]
        for d in range(2,self.limit+1):
            c=np.flatnonzero(waiting&(self.checked==4)&(self.degree==d))
            if len(c):
                ok=(self.bad[c]<=1)&(self._evidence(c,d)>=.95)
                keep=c[ok]
                self.rule[keep]=self.candidate[keep]
                self.sign[keep]=self.polarity[keep]
                self.rejected[c[~ok]]+=1
                self.candidate[c]=-1
        ready=active&~waiting&(self.seen>=6)&(self.wrong>=4)
        self._expand(np.flatnonzero(ready&(self.degree==1)),2)
        if self.limit==3:
            eligible=(self.seen>=12) if self.mode=='grow' else (self.seen>=6)
            self._expand(np.flatnonzero(ready&(self.degree==2)&eligible),3)
        for d in range(2,self.limit+1):
            a=np.flatnonzero(ready&(self.degree==d))
            if not len(a):continue
            score=np.abs(self.scores[a,:END[d]])
            k=score.argmax(1);top=score.max(1)
            ok=(k>=END[1])&((score==top[:,None]).sum(1)==1)&(2*top>=self.seen[a])
            b=a[ok];key=k[ok]
            self.candidate[b]=key
            self.polarity[b]=np.where(self.scores[b,key]>=0,1,-1)
            self.checked[b]=0
            self.bad[b]=0

def test_accuracy(solver,key,sign):
    """External assessment, exhaustively score all 128 sealed patterns."""
    f=all_values(SEALED)
    k,s=solver.active_rule()
    return ((f[:,k]*s)==(f[:,key]*sign)).mean(0)

def challenge(rng,n,degree=2):
    key=rng.integers(END[degree-1],END[degree],size=n)
    return key,rng.choice([-1,1],size=n)
def mutate(key,sign,seed):
    """Create one novel task from a committed pair. Do not copy its answer to the new solver."""
    if np.any((key<END[1])|(key>=END[2])):raise ValueError('expected a pair')
    rng=np.random.default_rng(seed)
    children=[]
    for k in key:
        unused=[j for j in range(D) if j not in SPECS[k]]
        extra=int(rng.choice(unused))
        children.append(SPECS.index(tuple(sorted((*SPECS[k],extra)))))
    return np.array(children),sign*rng.choice([-1,1],size=len(key))

def lesson(st,model,key,sign,seed,rounds=32,noise=0.,all_speak=False,random_labels=False):
    """Same sequence by attempt index, shared environmental draws by round."""
    if rounds>32:raise ValueError('exceeds lesson size')
    n=st.n
    rng=np.random.default_rng(seed)
    sequence=np.argsort(rng.random((n,len(TRAIN))),axis=1)[:,:rounds]
    flip=rng.random((n,rounds))<(.5 if random_labels else noise)
    draws=rng.random((rounds,n));replies=rng.random((rounds,n))<.75
    attempts=np.zeros(n,int);row=np.arange(n)
    for t in range(rounds):
        p=st.decide()['p']
        spoke=np.ones(n,bool) if all_speak else draws[t]<p
        # The learner only sees cues for attempted questions.
        x=TRAIN[sequence[row,attempts]].copy()
        x[~spoke]=0
        pred=model.attempt(x)
        true=use(x,key,sign)
        observed=np.where(flip[row,attempts],-true,true)
        good=spoke&(pred==observed)
        model.observe(x,pred,good,spoke)
        attempts+=spoke
        h=np.column_stack([spoke&replies[t],good]).astype(float)
        st.feedback(spoke,h,h[:,0])
    return attempts

def run(w,prior,n=768):
    # Same task generator, cue pools, and seeds across all comparisons.
    rng=np.random.default_rng(11641)
    warm=np.tile([.5,0.],(n,1))
    records=[]
    cfg=Policy('meta',BONUS)
    for degree in (2,3):
        key,sign=challenge(rng,n,degree)
        for name,noise,fixed,null in [('free',0.,False,False),('fixed24',0.,True,False),
                                     ('noisy24',.15,True,False),('null24',.5,True,True)]:
            if null and degree==3:continue
            for mode in ('pair','grow','all'):
                model=Search(n,mode)
                st=Student(warm,cfg,w,prior)
                tries=lesson(st,model,key,sign,2400+degree,24,noise,fixed,null)
                acc=test_accuracy(model,key,sign)
                approved=model.rule>=0
                records.append(dict(task='random' if null else str(degree),setting=name,mode=mode,n=n,
                  attempts=tries.mean(),pair_or_triple=approved.mean(),triple_search=(model.degree==3).mean(),
                  transfer='' if null else acc.mean(),perfect='' if null else (acc==1.).mean(),
                  false_rule=(approved if null else (approved&(acc!=1))).mean(),feature_scores=model.work.mean()))
    save('structures',records)
    # A/B/A' curriculum. Interactions and needs carry over. Only the rule memory is changed.
    key,sign=challenge(rng,n,2)
    other,osign=challenge(rng,n,3)
    records=[]
    for remembered in (False,True):
        archive=Catalog()
        st=Student(warm,cfg,w,prior)
        m=Search(n)
        t1=lesson(st,m,key,sign,7701)
        a=test_accuracy(m,key,sign)
        if remembered:archive.remember('A',m)
        m2=Search(n)
        t2=lesson(st,m2,other,osign,7702)
        b=test_accuracy(m2,other,osign)
        if remembered:archive.remember('B',m2)
        m3=Search(n)
        found=archive.restore('A',m3)
        # Both tests without any new examples. A changed rule with the same id is a stress test.
        old=test_accuracy(m3,key,sign);rev=test_accuracy(m3,key,-sign)
        t3=lesson(st,m3,key,sign,7703,rounds=8,all_speak=True)
        again=test_accuracy(m3,key,sign)
        records.append(dict(memory=int(remembered),n=n,a_tries=t1.mean(),b_tries=t2.mean(),a_first=a.mean(),
             b=b.mean(),restored=found.mean(),return_before=old.mean(),sign_reversed=rev.mean(),
             return_after8=again.mean(),forgetting=(a-old).mean()))
    save('retention',records)
    # Bounded proposal of child tasks. Activation depends only on actual commitment.
    # The environment owns the child targets and does not send their identity to Search.
    parent=Search(n,'pair')
    st=Student(warm,cfg,w,prior)
    lesson(st,parent,key,sign,7901)
    ok=parent.rule>=0
    child,csign=mutate(parent.rule[ok],parent.sign[ok],7902)
    # Run only eligible agents, preserving their real physiological stand-ins and history.
    sub=subset(st,ok)
    kid=Search(sub.n,'grow')
    tries=lesson(sub,kid,child,csign,7903)
    success=test_accuracy(kid,child,csign)==1
    save('curriculum',[dict(n=n,eligible=int(ok.sum()),unique_signed=len(set(zip(child,csign))),
       child_tries=tries.mean(),child_full=int(success.sum()),conditional=success.mean(),
       overall=success.sum()/n,depth=1)])
def subset(st,keep):
    if st.pending is not None or not np.any(keep):raise ValueError('empty or pending subset')
    sub=Student(np.tile([.5,0.],(int(keep.sum()),1)),st.cfg,st.world,st.prior,st.process.r)
    for a in ('need','v','e','tally','count','low','last','did'):
        setattr(sub,a,getattr(st,a)[keep].copy())
    for a in ('m','stock','habit'):setattr(sub.process,a,getattr(st.process,a)[keep].copy())
    return sub

if __name__=='__main__':
    run(World.load(DEST/'world.npz'),np.loadtxt(DEST/'prior.csv',delimiter=',',skiprows=1))
