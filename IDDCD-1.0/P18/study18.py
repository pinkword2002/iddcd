"""P18 paired synthetic agents. Initial states and policies are fixed; only history changes.
No participant data, no online personalization or externally trained parameters."""
import numpy as np
from dataclasses import dataclass,replace
from p13 import S,base,COST,p12,trial,models
import model as p1
from itertools import product
@dataclass(frozen=True)
class Model:
    N:float=float(S)
    eta:float=p1.Settings().eta
    alpha:float=float(p12.a)
    cost:float=float(COST)
    temp:float=.1
    idle:float=0.
    emotion:float=.5
    missing:float=0.
    negative:float=-1.
def drive(e,m):
    return np.maximum(0,(1-m.emotion)*m.N+m.emotion*e)
def policy(p,e,m):
    v=drive(e,m)*p-m.cost
    return 1/(1+np.exp(-v/m.temp))
def update(p,e,y,active,m):
    u=np.where(y,1.,m.negative)*(.5*m.N+.5*drive(e,m))
    return (np.where(active,p+m.eta*(y-p),p+m.idle*(.5-p)),
            np.where(active,e+m.alpha*(u-e),e*(1-m.idle)))
def history(n=4096,l=12,k=9,seed=18101,order='matched'):
    # Each synthetic pair has an identical start. Same 12 required responses, different teacher reactions.
    # Initial positive group has precisely k favorable responses. Complementary sequence for the other.
    rng=np.random.default_rng(seed)
    ids=rng.random((l,n)).argsort(axis=0)
    pos=(ids<k)
    neg=(~pos if order=='matched' else rng.random((l,n)).argsort(axis=0)<l-k)
    h=np.stack((pos,neg),axis=1)
    assert (h[:,0].sum(axis=0)==k).all() and (h[:,1].sum(axis=0)==l-k).all()
    return h
def train(h,m=Model()):
    p=np.full(h.shape[1:],.5);e=np.zeros(h.shape[1:])
    for y in h:p,e=update(p,e,y,True,m)
    return p,e
def after(h,m=Model(),kind='choice',rates=(.75,.75),seed=23001,H=192,times=(0,1,4,8,12,16,24,48,96,192),full=False):
    p,e=train(h,m)
    n=p.shape[1]
    rates=np.array(rates)[:,None]
    choices=np.zeros_like(p);counts=np.zeros_like(p)
    rng=np.random.default_rng(seed)
    crossover=None
    rows={}
    for t in range(H+1):
        q=policy(p,e,m)
        if crossover is None and q[1].mean()>=q[0].mean():crossover=t
        if t in times:
            row={k:v.mean(1) for k,v in dict(p=p,e=e,prob=q,vol=choices,count=counts,notyet=counts==0).items()}
            row.update(gap=(q[0]-q[1]).mean(),se=(q[0]-q[1]).std(ddof=1)/n**.5)
            if full:row['raw']=(p.copy(),e.copy(),q.copy(),choices.copy(),counts.copy())
            rows[t]=row
        if t==H: break
        outcome=rng.random(n)<rates
        would=rng.random(n)<q
        other=rng.random(n)
        choices+=would
        if kind=='choice':seen=would | (other<m.missing)
        elif kind=='everyone':seen=np.ones_like(would)
        elif kind=='nothing':seen=np.zeros_like(would)
        elif kind=='early':seen=would | (t<8)
        elif kind=='yokeA':seen=np.broadcast_to(would[:1],would.shape)
        elif kind=='yokeB':seen=np.broadcast_to(would[1:],would.shape)
        else:raise ValueError(kind)
        counts+=seen
        p,e=update(p,e,outcome,seen,m)
    return rows,crossover
def audit():
    # Verify against the original P13 trial response and P1/P12 rates for every 8-step path;
    # all intervals in this example have feedback, no decision threshold.
    from fractions import Fraction as F
    m=Model()
    for hist in product([0,1],repeat=8):
        p=.5;e=0.;pa=F(1,2);ea=F(0)
        for b in hist:
            pa=p12.learn(pa,b,F(3,10))
            if ea>=0:
                ea=trial(models['C'],s=S,e=ea,yoked=True,sign=2*b-1).association_next
            else:
                # P13 did not accept negative initial associations. This is a new signed extension.
                M=max(F(0),(S+ea)/2)
                ea=p12.learn(ea,(2*b-1)*(S+M)/2)
            p,e=update(p,e,b,True,m)
            assert abs(p-float(pa))<1e-12 and abs(e-float(ea))<1e-12
    print('P13/P1 verification',256)
def compact(row):
    return ' '.join('%s=(%.2f,%.2f)'%(k,*v) for k,v in row.items() if k in ('p','e','prob','count','vol','notyet'))+' gap=%.4f se=%.4f'%(row['gap'],row['se'])
if __name__=='__main__':
    audit()
    m=Model()
    h=history()
    print('initial',policy(.5,0.,m))
    for task,r in [('choice',(.75,.75)),('everyone',(.75,.75)),('choice',(.25,.75)),('everyone',(.25,.75)),('early',(.75,.75)),('yokeA',(.75,.75)),('yokeB',(.75,.75))]:
        z,t=after(h,kind=task,rates=r)
        print(task,r,'cross',t)
        for j in (0,4,12,24,48,96,192):print(j,compact(z[j]))
