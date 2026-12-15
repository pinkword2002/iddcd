"""P19. Temporary integration test; toy hypotheses, no human records.
Two paired agents differ only in the responses during the separate warmup.
A teacher intends to see a correct independent example. The learner seeks
a genuine response to the contribution and also considers the teacher goal.
These are task-specific; capacities are tested privately on new items.
"""
from study18 import Model,history,train,policy
from stage16 import gate,state,g,p1
import p3
import numpy as np
from dataclasses import dataclass,replace
from itertools import product
from collections import Counter

@dataclass(frozen=True)
class Config:
    beta:float=.5
    eta:float=.3
    alpha:float=.1
    theta:float=.6
    replenish:float=.3
    cost:float=.30
    temp:float=.10
    wself:float=.7
    coupling:float=0.
    release:float=0.
    reset:str=''
    access:str='public'
    method:str='stock'
    response:float=.75
    replace_feedback:bool=False

class Inputs:
    def __init__(self,rep=64,seed=190071,noise=0):
        self.seed=seed
        self.n=n=30*rep
        self.h=history(n,seed=seed)
        self.v0,self.e0=train(self.h)
        assert ((self.h.sum(axis=0)[0]==9)&(self.h.sum(axis=0)[1]==3)).all()
        self.rows=np.zeros((n,32),float)
        self.cap=np.zeros((n,33),bool)
        self.val=np.full((n,33),.5)
        self.acqs=np.full(n,33)
        self.nuisance=np.zeros(n,int)
        # Teacher-independent answer key and self-check curriculum indexed by ATTEMPTS.
        # Precompute all possible ordered attempts. At time t policy only gets the consequences
        # of exercises actually completed, never the future or the hidden tests.
        for j,(key,s,run) in enumerate(product(range(15),[-1,1],range(rep))):
            case=g.Case(key,s,seed+run,noise)
            learner=g.Learner(g.Policy(trigger='failures',budget=4))
            assert g.evaluate(learner,case)==.5
            prev=0
            for i,(x,y) in enumerate(case.history(),1):
                act=learner.act(x)
                self.rows[j,i-1]=act==y
                learner.observe(x,act,bool(act==y))
                if len(learner.promotions)>prev:
                    self.val[j,i]=g.evaluate(learner,case)
                    self.cap[j,i]=self.val[j,i]==1.
                    if self.cap[j,i]: self.acqs[j]=min(self.acqs[j],i)
                    prev+=1
                else:
                    self.val[j,i]=self.val[j,i-1]
                    self.cap[j,i]=self.cap[j,i-1]
            assert self.val[j,32]==g.evaluate(learner,case)
            assert self.cap[j,32]==(learner.rule==(key,s))
        rng=np.random.default_rng(seed+752)
        self.go=rng.random((32,n))
        self.answer=rng.random((32,n))
        self.ids=np.arange(n)[None,:]

def simulate(inp,c=Config(),times=(8,16,24,32),retain=False):
    n=inp.n
    w=np.asarray(gate(int(c.wself>0),int(c.wself<1),2*c.wself-1 if 0<c.wself<1 else 0))
    assert abs(w[0]-c.wself)<1e-9
    # dimensions: two paired histories x new students x [own, other]
    N=np.full((2,n,2),.8)
    e=np.zeros_like(N);v=np.full_like(N,.5)
    if 'e' not in c.reset:e[:,:,0]=inp.e0
    if 'v' not in c.reset:v[:,:,0]=inp.v0
    d=np.zeros((2,n));cnt=np.zeros_like(d,dtype=int);sent=cnt.copy()
    episodes=cnt.copy(); own=cnt.copy();other=cnt.copy()
    G=[];survival=[];outputs={}
    for j in range(1,max(times)+1):
        # time t inputs are before choice. No release can affect an earlier decision.
        M=np.maximum(0,(1-c.beta)*N+c.beta*e)
        Q=M.copy()
        Q[:,:,0]+=c.coupling*d*(N[:,:,0]>0)
        value=(w*Q*v).sum(-1)-c.cost
        prob=1/(1+np.exp(-value/c.temp)) if c.temp>0 else (value>0).astype(float)
        if j==1: first=prob.mean(1)
        a=inp.go[j-1]<prob
        # Private practice, when available, always gives the same ordered next problem and correction.
        practice=(np.ones_like(a) if c.access=='private' else a)
        correct=inp.rows[inp.ids,cnt].astype(bool)
        response=inp.answer[j-1]<c.response
        visible=np.stack([a&response,a&correct],axis=-1)
        H=visible.astype(float)
        # Neither hidden correctness nor a response is attributed to a non-public trial.
        sent+=a;cnt+=practice;own+=visible[:,:,0];other+=visible[:,:,1]
        episodes+=visible.all(-1)
        assert ((episodes<=other)&(episodes<=own)&(sent<=cnt)).all()
        F=(2*H-1)*(.5*N+.5*M)
        obs=a[...,None]
        e=np.where(obs,e+c.alpha*(F-e),e)
        v=np.where(obs,v+c.eta*(H-v),v)
        # Same timing as P1 with optional P3 stock, divided by 100. No gap or restriction term.
        z=N*(1-H)
        G.append(.4*np.maximum(0,z-c.theta).sum(-1))
        # Arbitrary separate, pre-specified attained control experiences at fixed intervals in the stress arm.
        # In core arm release and added effect are both off. Production booked at end.
        q=(1.-c.release if j%5==0 else 1.)
        survival.append(q)
        if c.method=='stock':
            d=d*q+G[-1]
        elif c.method=='history':
            # reconstruct from ordered prior experiences; no d(t-1) operand
            weights=np.cumprod([1.]+survival[:0:-1])[::-1]
            d=sum(a*b for a,b in zip(weights,G))
        else:raise ValueError
        N=np.minimum(1,z+c.replenish)
        if j in times:
            cap=inp.cap[inp.ids,cnt]
            val=inp.val[inp.ids,cnt]
            seen=episodes>0
            output=dict(first=first,show=sent.mean(1),practice=cnt.mean(1),acc=val.mean(1),learn=cap.mean(1),
                    relation=seen.mean(1),episodes=episodes.mean(1),joint=Counter(zip(seen.ravel(),cap.ravel())),
                    both=(seen&cap).mean(1),d=d.mean(1),pair=Counter(zip(*cap)),gain=(cap[0].astype(int)-cap[1].astype(int)).mean())
            if retain: output['raw']=tuple(x.copy() for x in (cnt,sent,own,other,episodes,cap,d,N,e,v,prob))
            outputs[j]=output
    return outputs
def show(out):
    for t,p in out.items():
        print(t,' '.join(k+'='+str(p[k].round(4)) for k in ('first','show','practice','learn','acc','episodes','relation','both','d')),'gap',round(p['gain'],4))
def main():
    data=Inputs()
    print(data.n,'can acquire by n=32',data.cap[:,-1].sum(), 'first acquisition',Counter(data.acqs))
    for c in [Config(),Config(access='private'),Config(reset='e'),Config(reset='v'),Config(reset='ev'),Config(coupling=.35,release=.30),Config(wself=1.),Config(wself=0.)]:
        print(c)
        outs=simulate(data,c)
        show(outs)
        if c==Config():print(outs[24]['joint'],outs[24]['pair'])
if __name__=='__main__':main()
