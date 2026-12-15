from study import *
from second import *
from itertools import combinations
from math import isclose
def decision(r,transfer=1):
    return solve(Instance(rate=float(r),informative=float(transfer)),8)
def indifferent(keys,r0=.5):
    return decision(keys.count('s')/8.)
def test():
    hist=[''.join('s' if i in active else '.' for i in range(8)) for active in combinations(range(8),4)]
    assert len(set(hist))==70
    print('Unordered averaging',indifferent(hist[0]))
    for rate in (.05,.1,.2,.25,.3,.35,.4,.6):
        z=[]
        for history in hist:
            p=ema(history,eta=rate)[0]
            assert isclose(p,sum(rate*(1-rate)**(7-i) for i,k in enumerate(history) if k=='s'))
            o=decision(p)
            z.append((p,int(o['rehearse']),int(o['use_new_when_active']),int(p>.2+1e-9)))
            assert not decision(p,0)['rehearse']
        print('gain',rate,'min/max:',z[0][0],z[-1][0],'#rehearse, #try in use, #seek 2 cues =',[sum(r[k] for r in z) for k in [1,2,3]])
    for hist in ('ssss....','....ssss'):
        p=ema(hist)[0]
        print('compare primary',hist,p,decision(p))
        print('informed',decision(0)['rehearse'],'certain',solve(Instance(rate=p,old=1.),8)['rehearse'])
    for which in ('rehearse','use_new_when_active'):
        low=0.;high=1.
        for _ in range(45):
            rate=(low+high)/2
            if decision(rate)[which]:high=rate
            else:low=rate
        print('threshold',which,low,high)
if __name__=='__main__':test()
