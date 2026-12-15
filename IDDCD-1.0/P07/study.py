"""Working P7 simulations. Only end-of-episode satisfaction has value. Sensing has positive cost."""
import itertools as it, numpy as np
import model as old
import growth as g
from p3 import Need,integrate,pressure
from statistics import mean
from collections import Counter
from dataclasses import dataclass

def zero():
    # P1 test: action 0 costs 0.05, action 1 free. Retains P1 proposal/delegation labels.
    z=old.Response(0,0,0,(0.,0.),(0.,0.),(1.,1.),(1.,1.))
    n=0;zero_cache=[]
    for v in it.product((0.,.5,1.),repeat=4):
        for d,b,a in it.product((0.,1.,50.),((0.,0.),(1.,2.),(2.,1.)),((0.,1.),(1.,0.),(1.,1.))):
            x=old.State((0.,0.),(v[:2],v[2:]),d)
            w=old.Scene(b,(0.,0.),(z,z),attention=a,costs=(.05,0.))
            t,log,e=old.turn(x,w)
            assert log['priority']==(0.,0.) and log['scores']==(-.05,0.)
            assert log['action']=='defer' and log['pressure']==(0.,0.) and t.needs==(0.,0.)
            n+=1
    p=pressure([Need(0.),Need(0.)],0.,0.)['pressure']
    assert p==0 and integrate(0,40*p,0)['end']==0
    return n
# P4 has disjoint even/odd input sets, each balanced through order five.
train=np.array(g.TRAIN,dtype=np.int8)
test=np.array(g.TEST,dtype=np.int8)
F=range(6); pairs=list(g.PAIRS)
worlds=np.array([(a,sa,b,sb) for a,b in it.permutations(range(15),2)
              for sa,sb in it.product((-1,1),repeat=2)])
W=len(worlds)
def make_payoff(cards,worlds=worlds):
    # For each need type, success depends on a distinct pair of cues. Its identity and sign are hidden.
    Y=np.array([g.features(tuple(int(i) for i in x)) for x in cards],int)
    correct=Y.T[worlds[:,[0,2]]]*worlds[:,[1,3],None]
    return np.stack((correct==1,correct==-1),-1).astype(float)
old_examples=make_payoff(train)
new_outcomes=make_payoff(test)
# States key exactly the visited cues. No true task key or held-out outcome in the planner.
leaves=[tuple(zip(sub,bits)) for d in range(3) for sub in it.combinations(F,d) for bits in it.product((-1,1),repeat=d)]
index={c:j for j,c in enumerate(leaves)}
def add(c,f,v):return index[tuple(sorted(c+((f,v),)))]
def growtable():
    links=np.zeros((len(leaves),6,2),int)
    ok=np.ones((len(leaves),6),bool)
    for i,c in enumerate(leaves):
        for f in F:
            if f in dict(c) or len(c)==2:ok[i,f]=False
            else:links[i,f]=[add(c,f,-1),add(c,f,1)]
    return links,ok
links,ok=growtable()
def filter_matrix(cards):
    m=np.ones((len(leaves),len(cards)),bool)
    for l,c in enumerate(leaves):
        for f,v in c:m[l]&=(cards[:,f]==v)
    return m.astype(float)
A=filter_matrix(train);A/=A.sum(-1)[:,None]
B=filter_matrix(test)
assert len(leaves)==73 and (A.sum(1)==1).all()
assert all(np.allclose(A[z],(A[x]+A[y])/2) for z in range(13) for f,(x,y) in enumerate(links[z]) if ok[z,f])
def learn(examples):
    # From past fully disclosed, balanced experiences only, no previous voluntary sensing.
    # Layout batch, visited-subset+values, need, terminal action.
    n=examples.shape[0]
    return (A@examples.transpose(2,0,1,3).reshape(32,-1)).reshape(len(A),n,2,2).transpose(1,0,2,3)
@dataclass
class Policy:
    next:np.ndarray
    final:np.ndarray
    gross:np.ndarray
    value:np.ndarray
    base:np.ndarray
def plan(h,weights,cost=.05,depth=2,free_later=False):
    # Can stop at any step. Payoff of terminal choice i is the old need satisfaction h.
    # Absent future activation has zero utility. Only the future need is revealed before final action.
    w=np.broadcast_to(np.array(weights,dtype=float),(len(h),2))
    assert np.min(w)>=0 and np.max(w.sum(-1))<=1+1e-8
    c=np.broadcast_to(np.array(cost),(len(h),6))
    assert c.min()>=0 and depth in [0,1,2]
    final=h.argmax(-1)
    gross=(w[:,None,:]*h.max(-1)).sum(-1)
    if free_later:
        # exact same cues will be revealed for free before the final decision.
        # For each original need that identifies a perfect action, contingent gross reward 1.
        gross=np.broadcast_to(w.sum(-1)[:,None],gross.shape).copy()
    values=gross.copy()
    nxt=np.full(gross.shape,-1,dtype=int)
    for d in reversed(range(depth)):
        for i in ([0] if d==0 else range(1,13)):
            benefit=values[:,links[i]].mean(-1)-c
            benefit[:,~ok[i]]=-1.e6
            f=benefit.argmax(-1)
            payoff=benefit.max(-1)
            do=payoff>gross[:,i]+1e-12
            values[do,i]=payoff[do]
            nxt[do,i]=f[do]
    return Policy(nxt,final,gross,values,values[:,0]-gross[:,0])
def rollout(pol,cards=test):
    # Blind execution; after each choice, only that bit of the new input is seen.
    n=len(pol.next);rows=np.arange(n)[:,None]
    step=np.zeros((n,len(cards)),int)
    trace=[]
    for i in range(2):
        choice=pol.next[rows,step]
        doing=choice>=0
        z,r=np.where(doing)
        f=choice[z,r]; observed=(cards[r,f]>0).astype(int)
        step[z,r]=links[step[z,r],f,observed]
        trace.append(choice.copy())
    return pol.final[rows,step].transpose(0,2,1),np.stack(trace,axis=-1)
def evaluate(pol,true,p=(.6,.2),cards=test,cost=.05):
    terminal,tr=rollout(pol,cards)
    earned=np.take_along_axis(true,terminal[:,:,:,None],-1)[...,0]
    paid=(tr>=0).sum(-1).mean(-1)
    demand=np.broadcast_to(np.asarray(p),(len(pol.next),2))
    v=(earned.mean(-1)*demand).sum(-1)
    cond=float(v.sum()/demand.sum()) if demand.sum()>0 else None
    out=dict(started=int(np.sum(pol.next[:,0]!=-1)),two=round(float(np.mean(tr[:,:,1]>=0)),6),
      checks=round(float(paid.mean()),5),conditional=round(cond,7) if cond is not None else None,
      pertype=np.round(earned.mean((0,2)),5).tolist(),net=round(float(np.mean(v-cost*paid)),7))
    if len(tr)==W:
        sortedbits=np.sort(tr,axis=-1)
        by=np.asarray(pairs)[worlds[:,[0,2]]]
        for ix,k in enumerate(('targets_self','targets_other')):
            out[k]=round(float((sortedbits==by[:,ix,None,:]).all(-1).mean()),6)
    return out
def ema(sequence,eta=.3):
    x=np.zeros(2)
    for v in sequence:
        x=(1-eta)*x+eta*np.array([v=='s',v=='o'])
    return x
def fixed(pair):
    a,b=pair;h=learn(old_examples)
    x=plan(h,(.6,.2),depth=0)
    x.next[:,0]=a
    x.next[:,links[0,a]]=b
    return x
def report():
    print('P1 neutral',zero(), 'P7 worlds',W)
    h=learn(old_examples)
    assert (h[:,:13]==.5).all()
    pol=plan(h,(.6,.2))
    print('example',worlds[0],pairs[0],pairs[1],pol.next[0,:13])
    for name,q,k,actual in [('none',(0,0),2,(0,0)),('blind but will need',(0,0),2,(.6,.2)),
      ('just now',(.6,.2),0,(.6,.2)),('myopic',(.6,.2),1,(.6,.2)),('anticipate',(.6,.2),2,(.6,.2)),
      ('switch content',(.2,.6),2,(.2,.6)),('no relevance',(.6,.2),2,(0.,0.)),('low expected',(.1,.1),2,(.1,.1)),
      ('priority stale',(.6,.2),2,(.2,.6)),('active current',(1.,0.),2,(1.,0.))]:
        po=plan(h,q,depth=k)
        print(name,'net estimated gain',float(po.base.mean()),evaluate(po,new_outcomes,actual))
    print('fixed',evaluate(fixed((1,2)),new_outcomes))
    print('shift sign',evaluate(pol,1-new_outcomes))
    print('switched factors',evaluate(pol,new_outcomes[:,::-1]))
    print('in advance free', (plan(h,(.6,.2),free_later=True).next[:,0]>=0).sum())
    for history in ('ssss....','....ssss','ssssoooo','oooossss','ssss','ssss.','ssss..','ssss...','ssss....','ssss.....'):
        q=ema(history);p=plan(h[:1],q)
        print('history',history,q,'first',p.next[0,0],'expected incremental',p.base[0])
    print('all zeroed forecast',(plan(h,(0.,0.)).next[:,0]>=0).sum())
    print('empty',evaluate(plan(.5*np.ones_like(h),(.6,.2)),new_outcomes))
if __name__=='__main__':report()
