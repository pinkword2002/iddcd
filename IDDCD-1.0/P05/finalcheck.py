from revisit import *
from adaptive import Early
from stress import confirm
class ReviewEarly(CheckOld,Early):
    pass
def test(a_type,p,repeat,cases):
    hits=selhits=accu=raw=0
    for m,s in cases:
        a=a_type(feedback_for(m,p,s+10000000),448,s,repeat);a.learn()
        post=confirm(a,m,s,p)
        ts=natural(m,s,32)
        hits+=exact(m,a.m);selhits+=exact(m,post)
        raw+=acc(a.m,ts);accu+=acc(post,ts)
        assert max(len(w) for w,x in a.memory)<32
        assert a.trials<=448 and len(a.memory)<=a.trials
        if p==0 and repeat==1:proof(m,post)
    print(a_type.__name__,p,repeat,'tested',len(cases),'raw',hits,raw/len(cases),'val',selhits,accu/len(cases))
cases=suite()
for p,k in [(0.,1),(.05,1),(.05,3)]:
    for cls in [Agent,CheckOld]:test(cls,p,k,cases)
for cls in [Early,ReviewEarly]:
    test(cls,.05,3,cases)
