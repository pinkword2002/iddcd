from study import *
from second import Instance,solve
from fractions import Fraction as Fq
from functools import lru_cache

def test1():
    assert zero()==2187
    assert W==840 and len({tuple(z) for z in worlds})==840
    assert set(map(tuple,train)).isdisjoint(set(map(tuple,test)))
    h=learn(old_examples)
    assert np.all(h[:,:13]==.5)
    # Independently enumerate possible unordered tested pairs. Compare oracle value with recursive agent.
    for p in [(.6,.2),(.2,.6),(.0,0.),(.2,.1),(.31,.34),(.4,.4),(1.,0.),(0.,1.)]:
        for cost in [0.,.05,.1,.125,.15,.2,.5]:
            pol=plan(h,p,cost=cost)
            baseline=.5*sum(p)
            firstgain=.5*max(p)-2*cost
            expected=baseline+max(0,firstgain)
            assert np.allclose(pol.value[:,0],expected,atol=1e-10)
            assert np.all((pol.next[:,0]!=-1)==bool(firstgain>1e-10))
            assert abs(evaluate(pol,new_outcomes,p,cost=cost)['net']-expected)<1e-6
            assert (plan(h,p,cost,1).next[:,0]==-1).all()
            assert (plan(h,p,cost,free_later=True).next[:,0]==-1).all()
    for p,ix in [((.6,.2),0),((.2,.6),1)]:
        pol=plan(h,p)
        out,trace=rollout(pol)
        for n,row in enumerate(worlds):
            for j,card in enumerate(test):
                see=pairs[row[ix*2]]
                assert tuple(sorted(trace[n,j]))==see
                for i in (0,1):
                    a,b=pairs[row[2*i]]
                    good=(out[n,i,j]==int(row[2*i+1]*card[a]*card[b]<0))
                    if i==ix:assert good
        assert evaluate(pol,new_outcomes,p)['conditional']==.875
    assert all(abs(evaluate(fixed(pa),new_outcomes)['conditional']-8/15)<1e-6 for pa in pairs)
    assert all(np.isclose(ema('s'*4+'.'*n)[0],(1-.7**4)*.7**n) for n in range(6))
    assert ema('ssss....')[0]<.2<ema('....ssss')[0]
    print('OK, P1 2187 controls, W=840, 56 weight and cost settings, observed pairs and outcomes across all held-out cases for two need directions.')

def rational_H(h,rate=Fq(1),old=Fq(3,4)):
    # Alternative unnormalized mass recursion. Exact arithmetic, no posterior rounding.
    high,low=Fq(9,10),Fq(3,10)
    @lru_cache(None)
    def rec(k,s,f):
        if k==0:return Fq(0),Fq(0),Fq(0)
        good=high**s*(1-high)**f/2
        bad=low**s*(1-low)**f/2
        base=rec(k-1,s,f)[0]
        familiar=(good+bad)*old+base
        novel=good*high+bad*low+rec(k-1,s+1,f)[0]+rec(k-1,s,f+1)[0]
        return rate*max(familiar,novel)+(1-rate)*base,familiar,novel
    base,usual,novel=rec(h,0,0)
    test=rec(h,1,0)[0]+rec(h,0,1)[0]-Fq(1,20)
    return base,test,usual,novel

def test2():
    count=0
    for rate in [Fq(0),Fq(1,5),Fq(1,2),Fq(3,4),Fq(1)]:
        for prior in [Fq(3,4),Fq(1)]:
            for k in range(12):
                v,tr,w,u=rational_H(k,rate,prior)
                o=solve(Instance(old=float(prior),rate=float(rate)),k)
                assert abs(o['wait']-float(v))<1e-10
                assert abs(o['trained']-float(tr))<1e-10
                assert o['rehearse']==(tr>v)
                assert o['use_new_when_active']==(u>w)
                count+=1
    print('OK, rational checks:',count)
def robustness():
    templates=list(it.product((.65,.7,.75,.8,.85,.9),(.85,.9,.95),(.1,.2,.3,.4),(.25,.4,.5,.6),(.025,.05,.1),(.5,.75,1.)))
    setups=[Instance(o,h,l,p,r,1,c) for o,h,l,p,c,r in templates if l+(h-l)*p<o-1e-8 and o<h]
    print('grid size',len(setups))
    for horizon in [1,2,3,6,8,12]:
        res=[solve(p,horizon) for p in setups]
        print(horizon,sum(r['rehearse'] for r in res),sum(r['use_new_when_active'] for r in res))
    for s in setups[::11]:
        assert not solve(Instance(s.old,s.high,s.low,s.prior,s.rate,0.,s.cost),8)['rehearse']
        assert not solve(Instance(s.old,s.high,s.low,s.prior,s.rate,1.,s.cost,False),8)['rehearse']
    print('OK no free informative outcomes when rehearsal detached or independent')
if __name__=='__main__':
    test1()
    test2()
    robustness()
