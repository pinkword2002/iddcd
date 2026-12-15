"""IDDCD P13. Finite hypothetical intervention contrasts in one creative opportunity.
P12 supplies a previous association and its exponential update, not data from people.
No conversion of a willingness report into an actual manipulation is assumed here.
"""
from fractions import Fraction as Q
from itertools import product
from collections import Counter
from typing import NamedTuple
import p12

class Model(NamedTuple):
    pre_to_m:Q
    m_to_post:Q
models=dict(A=Model(Q(1),Q(0)), B=Model(Q(0),Q(1)), C=Model(Q(1,2),Q(1,2)), D0=Model(Q(0),Q(0)))
S=Q(4,5)
LOW=Q(1,5)
HIGH=Q(4,5)
COST=p12.cost
base=p12.initial
class Trace(NamedTuple):
    pre:Q
    wanting:Q
    take:bool
    signal:object
    feeling_after:object
    association_next:Q
def trial(model, *, s=S, e=base, willingness=None, cost=COST, sign=-1, yoked=False, alpha=p12.a):
    # S: propensity from current need. e: previous association evoked by the project.
    # M: instrumental willingness before subtracting execution cost.
    # Event y is exogenous if yoked. Evolving association differs from the immediate response.
    b,h=model
    assert all(0<=v<=1 for v in (s,e,b,h,cost,alpha)) and sign in (-1,0,1)
    m=(1-b)*s+b*e if willingness is None else willingness
    assert 0<=m<=1
    take=m>cost
    outcome=sign if yoked or take else None
    f=outcome*((1-h)*s+h*m) if outcome is not None else None
    return Trace(e,m,take,outcome,f,p12.learn(e,f,alpha))
def printcheck():
    examples=list(p12.make())
    assert len(examples)==480
    assert all(max(r[2])==base for r in examples)
    print('P12',base,float(base), 'chosen, fixed',p12.free(base,-1,10)[0],float(p12.free(base,-1,10)[1]),float(p12.after(base,-1,10)))
    for name,model in models.items():
        prelo,prehi=(trial(model,e=q) for q in (LOW,HIGH))
        free=[trial(model,willingness=q) for q in (LOW,HIGH)]
        forced=[trial(model,willingness=q,yoked=True) for q in (LOW,HIGH)]
        assert free[0].feeling_after==None and free[1].take
        assert all(z.signal==-1 for z in forced)
        print(name,'low/high E -> M',[float(z.wanting) for z in (prelo,prehi)],'take',[z.take for z in (prelo,prehi)])
        for r,seq in [('free',free),('same outcome',forced)]:
            print(r,'F, E(next), high-minus-low ΔE',[(None if x.feeling_after is None else float(x.feeling_after),float(x.association_next)) for x in seq],float(seq[1].association_next-seq[0].association_next))
        print('P12 no active recognition need',float(trial(model,s=Q(0)).wanting), [trial(model,s=Q(0),cost=c).take for c in [COST,Q(3,5)]])
        assert prehi.wanting-prelo.wanting==(HIGH-LOW)*model.pre_to_m
        assert free[1].association_next-free[0].association_next==-p12.a*(S+base)
        assert forced[1].association_next-forced[0].association_next==-p12.a*(HIGH-LOW)*model.m_to_post
def closed(model, e, s, outcomes,cost=COST, yoke=False, rate=p12.a):
    for y in outcomes:
        out=trial(model,e=e,s=s,sign=y,cost=cost,yoked=yoke,alpha=rate)
        yield out
        e=out.association_next
        if e<0: break # positive branch only
if __name__=='__main__':printcheck()
