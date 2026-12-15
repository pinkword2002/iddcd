"""P10. Exact counterfactuals in illustrative models. No participant data."""
import itertools as it
from fractions import Fraction as F
from collections import Counter
from math import exp, isclose
import growth as g, study, model as m, stable, second,p6
ZERO=(0.,0.)
FULL=(1.,1.)
z=m.Response(0,0,0,ZERO,ZERO,FULL,FULL)
D=F(3,10)
memory_rate=F(str(m.Settings().eta))
assert memory_rate==D
def audit():
    print('P1 strict cost checks',study.zero())
    for n,c in it.product((1,4,8,16),(.01,.05,.30)):
        s=second.solve(second.Instance(old=1.,cost=c),n)
        assert not s['rehearse'] and isclose(s['delta'],-c)
        assert stable.evaluate(stable.C(low=20,high=20,price=F(str(c))),n)[2]==-F(str(c))
    for p,c in it.product(range(101),range(101)):
        s=m.State(ZERO,((p/100,0.),ZERO),0.)
        w=m.Scene(ZERO,ZERO,(z,z),costs=(c/100,0.))
        t,l,e=m.turn(s,w)
        assert l['scores']==(-c/100,0.)
        assert (l['action']=='propose')==(c==0)
    print('P7/P8 no future gain, P1 zero cost tie and positive cost strict passed')
def train(hist,rate=memory_rate,verify=True):
    # Old useful activity, one unit of the first need at each exposure. No legacy stock in this test.
    h=F(0)
    s=m.State((1.,0.),(ZERO,ZERO),0.)
    for y in hist:
        h=(1-rate)*h+rate*y
        if verify:
            rsp=m.Response(y,y,y,(y,0.),ZERO,FULL,FULL)
            w=m.Scene(ZERO,(y,0.),(rsp,z),attention=(1.,0.),costs=ZERO)
            s,l,_=m.turn(s,w,m.Settings(gamma=0.,eta=float(rate)))
            assert l['action']=='propose' and s.needs==(1.,0.) and s.stock==0.
            assert isclose(float(h),s.expected[0][0],abs_tol=1e-12)
    return h
# binary feasibility is deterministic, training outputs are observational cues, not contingent rewards.
# The two learners have the SAME observations. Predictors estimate mean label + correlations.
# Before insight only singleton associations available. After, include cue combinations.
def predict(training,joined):
    def features(x):
        a=(1,)+x
        return a+tuple(x[i]*x[j] for i,j in it.combinations(range(len(x)),2)) if joined else a
    ys=tuple(y for x,y in training)
    design=tuple(features(x) for x,y in training)
    coef=tuple(F(sum(u*y for u,y in zip(col,ys)),len(ys)) for col in zip(*design))
    return lambda x:(1+sum(a*b for a,b in zip(features(x),coef)))/2
def tasks():
    assert not set(g.TRAIN)&set(g.TEST)
    for k,s in it.product(range(len(g.PAIRS)),(-1,1)):
        data=g.Case(k,s).history()
        f=predict(data,False)
        q=predict(data,True)
        for x in g.TEST:
            pre,post=f(x),q(x)
            truth=int(g.label(x,k,s)>0)
            assert pre==F(1,2) and post==truth
            yield (k,s,x,pre,post,truth)
def propensity(p,h):
    # Additional rules, not P1: noise-only, preference for information measured
    # by subjective uncertainty resolved, and two mechanisms for personally making a result.
    return {'closed':F(0),'learned':p*h,'constant':p*B,'info':B*F(p6.h2(float(p)))}
def sequence(value,c,eta=memory_rate,n=8):
    # fresh feasible projects in the same class. No old payoff follows taking the option.
    choices=[]
    for _ in range(n):
        take=value>c
        choices.append(int(take))
        if take:value*=1-eta
    return ''.join(map(str,choices))
def run():
    audit()
    cases=list(tasks())
    print('P4-derived paired choices',len(cases),Counter(t[-3:] for t in cases))
    histories=[u for u in it.product([0,1],repeat=8) if sum(u)==4]
    assert len(histories)==70
    vals={h:train(h) for h in histories}
    early=train([1]*4+[0]*4)
    assert early*1<D<B<2*D
    print('early, late',float(early),float(B))
    for h in (early,B):
        for price in (F(1,10),F(2,10),D,F(4,10),F(5,10),F(6,10)):
            freq=Counter()
            for *_,pre,post,feasible in cases:
                for stage,p in enumerate((pre,post)):
                    for policy,val in propensity(p,h).items():
                        freq[policy,stage]+=int(val>price)
            print(float(h),float(price),[(k,*(freq[k,j] for j in (0,1))) for k in propensity(pre,h)])
            if h==B:
                assert all(freq['learned',t]==freq['constant',t] for t in (0,1))
    for p in (F(0),F(1,2),F(1)):
        for price in [F(i,100) for i in range(101)]:
            q=propensity(p,B)
            assert (q['learned']>price)==(q['constant']>price)
    for eta in [F(i,10) for i in (1,2,3,4,5,7,9)]:
        V=[train(u,eta,False) for u in histories]
        print('rate',float(eta), 'histories with paid choice before/after at .3',sum(h>2*D for h in V),sum(h>D for h in V),'newly active',sum(D<h<=2*D for h in V))
    for price in (F(1,10),F(2,10),D,F(4,10),F(5,10),F(6,10)):
        print('matched start, only updating differs',float(price),sequence(B,price),sequence(B,price,F(0)))
    print('learned single opportunity pre/feasible pairs for all orderings',Counter((a>2*D,a>D) for a in vals.values()))
    print('Equal freq',Counter((F(sum(h),len(h))>2*D,F(sum(h),len(h))>D) for h in histories))
    for t in (.075,.15,.3):
        print('softmax temperature',t,[(n,n*exp(-float(D)/t)/(1+n*exp(-float(D)/t))) for n in (1,4,8)])
    assert D < B and B*(1-memory_rate)>D and B*(1-memory_rate)**2<D
    assert sequence(B,D)=='11000000' and sequence(B,D,F(0))=='11111111'
    print('done')
B=train([0,0,0,1,1,1,1,0])  # match direct personal realization value to the carryover for identifiability.
if __name__=='__main__':run()
