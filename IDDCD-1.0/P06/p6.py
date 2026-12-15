"""Temporary P6 tests. P5's old routines are called only to prepare/verify the initial observations.
The free choice stage gets no instruction, grade, answer key or future test."""
from math import log2, comb, fsum
from statistics import mean,median
from itertools import product, combinations, groupby
from collections import Counter,defaultdict
from functools import lru_cache
from random import Random
from core import fit,static,exact,FSM,TRAIN,TEST,Y
from verify5 import threshold
from p3 import pressure,Need,integrate
from typing import NamedTuple

def zero_check():
    p=pressure((Need(0,.6,0.,1.,1.),),0,0)['pressure']
    d=integrate(0,40*p,0)['end']
    assert p==d==0.0
    return p,d
# 1 static, 48 nontrivial. A terminal bit indicates whether the old two-way assignment reverses.
TRUE=(None,)+tuple(product(range(3),range(13,21),(0,1)))
def envso(h,j=14):
    if h is None:return static(j)
    letter,k,latch=h
    m=threshold(k,j,letter)
    if latch:m=FSM(m.T[:-1]+((k,k,k),),m.O)
    return m
E=tuple(envso(h) for h in TRUE)
def initial():
    c=Counter()
    for j in range(14,44):
        for limit in (16,128,512):
            g=fit(static(j),j,limit)
            assert g.miss==0 and g.trials==limit and g.maxlen<=12
            assert exact(g.m,static(j))
            c[limit]+=1
            if limit==512:
                assert all(y==Y[j][x] for (w,x),y in g.memory.items())
                assert all(envso(h,j).terminal(w)==j for h in TRUE for w in {w for w,x in g.memory})
    return c
class Act(NamedTuple):
    letter:int
    length:int
    extra:int
    def word(self):return (self.letter,)*self.length+((self.letter+1)%3,)*self.extra
    def nm(self):return 'ABC'[self.letter]+str(self.length)+('ABC'[(self.letter+1)%3] if self.extra else '')
# Same movement price per trial, a trial starts at rest and is observed once, at the end only.
A=tuple(Act(a,k,b) for a,k,b in product(range(3),range(13,21),(0,1)))
def bits(w):
    return tuple(m.terminal(w)-14 for m in E)
TARGET=tuple(bits(a.word()) for a in A)
def sig(h,w): # alternative predictor for observed event
    if h is None:return 0
    let,k,l=h
    if l:return int(any(sum(1 for _ in z)>=k for key,z in groupby(w) if key==let))
    return int(w[-k:]==(let,)*k)
assert all(TARGET[i][j]==sig(h,a.word()) for i,a in enumerate(A) for j,h in enumerate(TRUE))
MASK=tuple(sum(v<<j for j,v in enumerate(arr)) for arr in TARGET)
ALL=(1<<49)-1
# Offline probe uses a different first 24 steps and different final training card. 
SUFFIX=tuple(((a.letter+1)%3,(a.letter+2)%3)*12+a.word() for a in A)
assert all(len(w)>21 for w in SUFFIX)
HOLD=tuple(bits(w) for w in SUFFIX)
assert all(len(set((tuple(z[k] for z in HOLD)) for k in range(len(TRUE))))==len(TRUE) for _ in [0])
assert HOLD==TARGET
def h2(p):
    return -p*log2(p)-(1-p)*log2(1-p) if 0<p<1 else 0.
def pp(mask,ones,q):
    # prior weight q that some change occurs. The rest belongs to the static hypothesis.
    K=mask.bit_count();sta=mask&1
    if q is None:return (mask&ones).bit_count()/K
    mass=(K-sta)*q/48+sta*(1-q)
    if mass<=0:raise ValueError('no plausible explanation')
    return (mask&ones).bit_count()*q/48/mass
def info(mask,i,q=None):
    if i<0:return 0. # independent fair output
    return h2(pp(mask,MASK[i],q))
def remaining(mask,i,y):
    if i<0:return mask
    return mask&(MASK[i] if y else ~MASK[i])
def discrepancy(mask,i):
    if i<0:return 0.
    n=mask.bit_count()
    return log2(n)-sum(m/n*log2(m) if m else 0 for m in (remaining(mask,i,1).bit_count(),remaining(mask,i,0).bit_count()))
def value(mask,i,strategy,q):
    if strategy=='gain':return info(mask,i,q)
    if strategy=='deficit':return discrepancy(mask,i)
    if strategy=='surprise':return 1. if i<0 else info(mask,i,q)
    if strategy=='need':return 0.
    if strategy=='habit':return 1.
    raise KeyError
def choose(mask,available,strategy,q,cost,scale,perunit):
    # prefer rest at a tie. For ties within a strategy, follow action order.
    pick=None;best=0.
    for i in available:
        unit=len(A[i].word()) if i>=0 else 18
        u=scale*value(mask,i,strategy,q)-cost-(unit*perunit)
        if u>best+1e-12:pick=i;best=u
    return pick
def lamp(t,i,rng):
    if i<0:return rng.randint(0,1)
    return E[t].terminal(A[i].word())-14
# The selection function sees a prior, action set and price only. It does not see t.
def run(t,strategy='gain',q=None,cost=.1,scale=1.,limit=8,available=None,perunit=0.,seed=6):
    available=list(range(len(A))) if available is None else list(available)
    mask=ALL if q!=0 else 1
    if q==1:mask^=1
    trace=[];rng=Random(seed)
    zero_check()
    for _ in range(limit):
        i=choose(mask,available,strategy,q,cost,scale,perunit)
        if i is None:break
        y=lamp(t,i,rng)
        nm=remaining(mask,i,y)
        if not nm:raise AssertionError('unmodelled response')
        trace.append((i,y,mask,nm));mask=nm;available.remove(i)
    return mask,trace
def describe(t,**kw):
    mask,tr=run(t,**kw)
    matched=int(mask==(1<<t))
    if mask==(1<<t) and tr:assert all(HOLD[a][t]==sig(TRUE[t],SUFFIX[a]) for a in range(48))
    return dict(matched=matched,n=mask.bit_count(),start=int(bool(tr)),steps=len(tr),
    lights=sum(i<0 for i,y,m,m1 in tr),first=(A[tr[0][0]].nm() if tr and tr[0][0]>=0 else 'lamp' if tr else 'rest'),
    trace=tr)
def stat(**kw):
    rows=[describe(t,**kw) for t in range(49)]
    return [sum(r['start'] for r in rows),sum(r['matched'] for r in rows),round(mean(r['steps'] for r in rows),4),round(mean(r['lights'] for r in rows),4),Counter(r['steps'] for r in rows),Counter(r['first'] for r in rows),round(mean(r['n'] for r in rows),4)]
def nmtr(t,**kw):
    m,tr=run(t,**kw)
    return [(A[i].nm() if i>=0 else 'z',y,mm.bit_count()) for i,y,_,mm in tr]
def do():
    print('continued old schedule',initial(),zero_check())
    for n in (1,2,3,4,5,6,7,8,16):
        print('gain',n,stat(limit=n))
    for k in (0,1,2,12,47,48):print('example',k,TRUE[k],nmtr(k))
    print('priors')
    for q in [0.,.001,.01,.03,.04,.05,.1,.5,48/49]:
        print(q,h2(q/3),stat(q=q))
    print('choice against flicker')
    for s in ('gain','deficit','surprise','need'):
        print(s,stat(strategy=s,available=tuple(range(48))+tuple(range(-1,-9,-1))))
    print('all flicker',stat(available=range(-1,-9,-1)))
    print('cost sweep')
    for c in (0.,.02,.1,.3,.5,.7,.8,.9,.92,1):
        print(c,stat(cost=c))
    print('price per step')
    for p in (0.,.01,.02,.03,.04,.05):
        print(p,stat(perunit=p))
if __name__=='__main__':do()
