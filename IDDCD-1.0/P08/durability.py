"""One fixed continuing need. Replenishment is anticipatory with no gap and exactly equal effectiveness."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import ceil
def num(n,k):return (max(n,0)+k-1)//k
def path(n,old,short,long,prior):
    # Independent check: exhaust all dates of first use of the uncertain method.
    no=num(n,old)
    opts=[(F(no),-no)]
    for k in range(no):
        r=n-k*old
        a=1+num(r-short,max(short,old))
        b=1+num(r-long,max(long,old))
        opts.append((k+(1-prior)*a+prior*b,-k))
    val,minus=min(opts)
    return val,-minus
def dynamic(n,old,short,long,q):
    # Agent learns the duration after the first actual use; either method is renewed in time.
    @lru_cache(None)
    def v(t,p):
        if t<=0:return F(0)
        stay=v(t-old,p)
        use=(1-p)*v(t-short, F(0))+p*v(t-long,F(1))
        return 1+min(stay,use)
    return v(n,q)
def decision(n=8,old=2,short=1,long=4,p=F(1,2),r=F(9,10),trial=2,effort=10):
    def inner(q):
        a,k=path(n,old,short,long,q)
        assert a==dynamic(n,old,short,long,q)
        return effort*a,k
    base,k=inner(p)
    sensed=F(trial)
    table=[]
    for mass,signal in [(p*r,(1-p)*(1-r)),(p*(1-r),(1-p)*r)]:
        if (tot:=mass+signal)>0:
            val,j=inner(mass/tot);sensed+=tot*val;table.append((val,j))
    return base,sensed,(sensed<base),k,table
def demo():
    for n in (0,1,2,3,4,5,6,7,8,9,10,11,12,16,20):
        print('periods',n,decision(n))
    print('if usefulness known',decision(p=F(0)),decision(p=F(1)))
    assert decision()[:4]==(35,F(67,2),True,0)
    assert decision(r=F(1,2))[:3]==(35,37,False)
    assert decision(n=8,effort=0)[:3]==(0,2,False)
    assert decision(n=8,old=2,short=2,long=2)[:3]==(40,42,False)
    assert decision(n=8,old=8,short=1,long=4)[:3]==(10,12,False)
    # same duration irrespective of method, same effort, target fixed
    active=total=0;blind=zero=covered=0
    for n,old,p,r,trial in product(range(1,13),(2,3,4),(F(1,4),F(1,2),F(3,4)),(F(3,5),F(7,10),F(4,5),F(9,10),F(1)),(1,2,4)):
        g=dict(n=n,old=old,short=1,long=2*old,p=p,r=r,trial=trial)
        total+=1
        active+=decision(**g)[2]
        blind+=decision(**dict(g,r=F(1,2)))[2]
        zero+=decision(**dict(g,short=old,long=old))[2]
        covered+=decision(**dict(g,old=n))[2]
    print('duration conditions, active / no diagnostic / same duration / can cover all with one old',total,active,blind,zero,covered)
    assert blind==zero==covered==0
if __name__=='__main__':demo()
