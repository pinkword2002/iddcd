"""P16 model comparisons. Constructed only. Old M1 orientation, P1 attention,
P11 inference and P15 histories are used on their respective scales."""
from math import tanh,isclose
from fractions import Fraction as Q
from itertools import product
from collections import Counter
import importlib.util, sys
from pathlib import Path
import stage15 as prior, model as p1
import transfer as prev
from transfer import g
sp=importlib.util.spec_from_file_location('prior_m1',Path(__file__).resolve().parents[1] / 'M1' / 'model.py')
m1=importlib.util.module_from_spec(sp)
sys.modules[sp.name]=m1
sp.loader.exec_module(m1)

def bound():
    # m' and then z' are convex combinations, |n_s-n_o + .3c|<=1.30.
    a=m1.Agent((1.,0.))
    for i in range(200):
        a.c=1
        a.orient()
        assert abs(a.z)<=1.30+1e-12
    print('M1 orientation max',tanh(a.z),'minor weight',.5*(1-tanh(a.z)))
    assert abs(tanh(a.z)-tanh(1.3))<1e-12
def gate(g_s,g_o,q=0):
    assert g_s in (0,1) and g_o in (0,1)
    if g_s+g_o==0:return None # no usable evidence, not a 4th orientation
    assert -1<q<1
    s,o=(1+q)*g_s,(1-q)*g_o
    return s/(s+o),o/(s+o)
def state(w):return p1.orient(tuple(float(x) for x in w)) if w is not None else 'unknown'
# Rest, child activity, partly accommodate both depending on where the child can actually benefit.
S=(1,0);O=(0,1)
def J(p=1):return (Q(3,4),Q(4,5)*p)
def scores(w,opts):return {k:w[0]*x+w[1]*y for k,(x,y) in opts.items()}
def select(w,opts):
    z=scores(w,opts)
    return max(z,key=z.get)
def check_basic():
    a,b,c=gate(1,0),gate(0,1),gate(1,1,Q(2,5))
    assert [state(x) for x in [a,b,c]]==['全我','无我','超我']
    for w in (a,b,c,gate(1,1,Q(-2,5)),gate(1,1,Q(0))):
        v0=dict(S=S,O=O);v=dict(S=S,O=O,J=J())
        print(w,state(w),select(w,v0),select(w,v),{k:float(x) for k,x in scores(w,v).items()})
    for j in (False,True):
        pool=[{'S':S,'O':O},{'O':O,'S':S}]*50
        if j:
            for v in pool:v['J']=J()
        joint=[select(gate(1,1),v) for v in pool]
        switch=[select(w,v) for w,v in zip([a,a,b,b]*25,pool)]
        print('J offered?',j,'joint',Counter(joint),'switch',Counter(switch))
        assert (Counter(joint)==Counter(switch))!=j
    # exact observational equivalence of an integral score to accumulating the two
    # components in separate substeps before acting
    cnt=0
    for weight,d,e,f,h in product(range(1,10),range(11),range(11),range(11),range(11)):
        A=weight*d+(10-weight)*e
        B=weight*f+(10-weight)*h
        mixdiff=(A-B)
        trace=weight*(d-f)
        trace+=(10-weight)*(e-h)
        assert trace==mixdiff
        cnt+=1
    print('accumulated vs integrated equality',cnt)
    # finite cost resolution: one percentage point elsewhere cannot be inferred from coarse behavior
    for smallest in (Q(1,10),Q(1,20),Q(1,100),Q(1,1000)):
        opt={'self':S,'give':(1-smallest,1)}
        print('smallest loss',float(smallest), 'upper bound on other',float(smallest/(1+smallest)),[select(w,opt) for w in [a,(Q(96,100),Q(4,100))]])

def check_history():
    z=(0.,0.);one=(1.,1.)
    y=p1.Response(0,0,0,z,z,one,one)
    for D in (prior.history(1,'OO'),prior.history(5,'OO'),prior.history(5,'CO')):
        # Same attention and need strengths; P1 D is P3 units divided by 100.
        x=p1.State((.48,.6),(S,O),D/100)
        scene=p1.Scene(z,z,(y,y),attention=(.5,.5),costs=z)
        _,log,_=p1.turn(x,scene)
        print('P15 -> P1',D,log['orientation'],log['priority'],log['action'])
        assert log['orientation']=='超我'
        assert (log['action']=='propose')==(D>100*(.6-.48)/.35)
def impulse():
    # Controlled carry-over probe: c set externally, all else equal, no further feedback.
    for c in (-1,0,1):
        a=m1.Agent((.5,.5),c=c)
        for t in range(1,10):
            a.orient()
            q=tanh(a.z)
            p=m1.distribution(a)
            assert p[3]==[0,1]
            if t in (1,2,3,6,9):print('pulse',c,t,'q=',round(q,6),'p_s conditional=',round(p[2][0],6),'start',round(p[1],6))
            assert a.c==0
def markov():
    # Same current needs, q, stored rules, action propensity and gate, different histories.
    # 0.65^2+0.65*0.70+0.70^2 = 1.3675. Choose second input so z3=0.
    first=.9;second=-first*(.65**2+.65*.7+.7**2)/(.65+.7)
    for sign in (1,-1):
        a=m1.Agent((0.,0.))
        for i,d in enumerate((first,second,0,0),1):
            a.needs=(.5+sign*d/2,.5-sign*d/2)
            a.orient()
            if i==3:assert abs(a.z)<1e-12
            print('history',sign,i,a.needs,'m,q,p',a.m,tanh(a.z),m1.distribution(a)[2][0])
if __name__=='__main__':bound();check_basic();check_history();impulse();markov()
