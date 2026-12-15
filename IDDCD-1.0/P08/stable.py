"""Same condition satisfied throughout, no exploratory reward. Use time to distinguish policies."""
from fractions import Fraction as Q
from collections import Counter
from functools import lru_cache
from itertools import product
from statistics import mean
from math import isclose
from dataclasses import dataclass,replace

@dataclass(frozen=True)
class C:
    usual:int=20
    low:int=5
    high:int=45
    prior:Q=Q(1,2)
    fidelity:Q=Q(4,5)
    price:int=5
def belief(g):
    p,r=g.prior,g.fidelity
    return ((p*r,(1-p)*(1-r)),(p*(1-r),(1-p)*r))
def min_time(g,n,mass):
    # Full enumeration of the first use of the alternative after j familiar uses.
    l,h=mass
    opts=[]
    for j in range(n+1):
        if j==n:
            cost=(l+h)*n*g.usual
        else:
            cost=(l+h)*j*g.usual + l*(g.low+(n-j-1)*min(g.low,g.usual)) + h*(g.high+(n-j-1)*min(g.high,g.usual))
        opts.append((cost,-j))
    c,j=min(opts);return c,-j
def evaluate(g,n):
    assert g.low<=g.usual<=g.high
    a=no=min_time(g,n,(g.prior,1-g.prior))
    b=[min_time(g,n,m) for m in belief(g)]
    cost=g.price+sum(c for c,_ in b)
    value=no[0]-cost
    return no[0],cost,value,a[1],b[0][1],b[1][1]
def bellman(g,n):
    @lru_cache(None)
    def rec(i,b):
        if i==0:return 0
        return min(g.usual+rec(i-1,b),
                   b*(g.low+rec(i-1,Q(1)))+(1-b)*(g.high+rec(i-1,Q(0))))
    b0=rec(n,g.prior)
    b1=g.price+sum((l+h)*rec(n,l/(l+h)) for l,h in belief(g) if l+h)
    return b0,b1
def fast(g,n,p=None,l=None,h=None):
    # analytic fully observed after first actual use. scale by 10^4 to retain integers.
    if p is None:p=round(100*g.prior)
    if l is None:l=g.low
    if h is None:h=g.high
    r=round(100*g.fidelity)
    def option(u,v):
        return max(0,u*n*(g.usual-l)-v*(h-g.usual))
    wait=option(p*100,(100-p)*100)
    tryit=option(p*r,(100-p)*(100-r))+option(p*(100-r),(100-p)*r)-10000*g.price
    return tryit-wait
def grid():
    # Vary duration at the same fixed combinations.
    gs=[C(20,l,h,p,r,c) for l,h,p,r,c in product((5,10,15),(25,35,45,60),
      (Q(1,4),Q(1,2),Q(3,4)),(Q(3,5),Q(7,10),Q(4,5),Q(9,10),Q(1)),(2,5,10))]
    nd=range(1,13); patterns=Counter()
    count=0
    for g in gs:
        path=[]
        for n in nd:
            a=fast(g,n)
            path.append(a>0)
            assert fast(replace(g,fidelity=Q(1,2)),n)==-10000*g.price
            assert fast(replace(g,low=20,high=20),n)==-10000*g.price
            if n in (1,2,3,8,12):
                one=evaluate(g,n);two=bellman(g,n)
                assert one[:2]==two and one[2]*10000==a
                count+=1
        patterns[tuple(path)]+=1
    def nonmon(p):
        return any(p[i] and not p[j] and any(p[:i])==False and i>=1 for i in range(len(p)) for j in range(i+1,len(p)))
    print('grid',len(gs),'N by horizon',[(j+1,sum(w for x,w in patterns.items() if x[j])) for j in range(12)])
    print('At least one advance test',sum(v for p,v in patterns.items() if any(p)),'interior yes with both no before and no after',sum(v for p,v in patterns.items() if nonmon(p)), 'exact checks',count)
    print('matched controls',len(gs)*len(nd))
def old_grid():
    from second import Instance,solve
    params=[Instance(o,h,l,p,r,1,c) for o,h,l,p,c,r in product((.65,.7,.75,.8,.85,.9),(.85,.9,.95),(.1,.2,.3,.4),(.25,.4,.5,.6),(.025,.05,.1),(.5,.75,1.)) if l+(h-l)*p<o-1.e-8 and o<h]
    raw=[solve(x,8)['rehearse'] for x in params]
    tests=[solve(replace(x,old=1.),8)['rehearse'] for x in params]
    assert len(params)==2070 and sum(raw)==1463 and sum(tests)==0
    print('P7 replicated',len(params),sum(raw),sum(tests))
def report():
    for n in range(13):
        row=evaluate(C(),n)
        print(n, *[float(v) for v in row[:3]],'first use after # familiar uses for no rehearsal and both posterior branches',row[3:])
        assert row[:2]==bellman(C(),n)
    print('vary fidelity',[(p,[n for n in range(1,13) if evaluate(replace(C(),fidelity=Q(p,100)),n)[2]>0]) for p in (50,60,70,75,80,85,90,95,100)])
    grid()
    old_grid()
if __name__=='__main__':report()
