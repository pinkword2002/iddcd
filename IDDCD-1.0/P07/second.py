"""Exact recurrence for familiar vs unknown method. Pay only the previously fixed need's actual attainment."""
from functools import lru_cache
from dataclasses import dataclass
from fractions import Fraction as R
from collections import Counter
@dataclass(frozen=True)
class Instance:
    old:float=.75
    high:float=.90
    low:float=.30
    prior:float=.50
    rate:float=1.
    informative:float=1.    # transfer between rehearsal and use. 0 = independent, 1 = same latent tendency
    cost:float=.05
    persistent:bool=True
    gamma:float=1.
    def cond(self,b):
        return self.low+(self.high-self.low)*b
    def practice(self):
        # A low stakes sensory outcome with no current need satisfaction or external reward.
        # joint distribution interpolates stable and independent draws. Same marginal for every transfer setting.
        b=self.prior;p=self.cond(b)
        link=self.informative if self.persistent else 0.
        plus=link*(b*self.high/p)+(1-link)*b
        neg=link*(b*(1-self.high)/(1-p))+(1-link)*b
        return p,plus,neg

def solve(g,H):
    @lru_cache(None)
    def V(k,base,s,f):
        if k==0:return 0.
        back=g.gamma*V(k-1,base,s,f)
        familiar=g.old+back
        if not g.persistent:
            unknown=g.cond(base)+back
        else:
            a=base*g.high**s*(1-g.high)**f
            b=(1-base)*g.low**s*(1-g.low)**f
            p=g.cond(a/(a+b))
            unknown=p+g.gamma*(p*V(k-1,base,s+1,f)+(1-p)*V(k-1,base,s,f+1))
        return (1-g.rate)*back+g.rate*max(familiar,unknown,0.)
    def first(k,base,s=0,f=0):
        assert k
        a=base*g.high**s*(1-g.high)**f;b=(1-base)*g.low**s*(1-g.low)**f
        p=g.cond((a/(a+b)) if g.persistent else base)
        familiar=g.old+g.gamma*V(k-1,base,s,f)
        new=p+g.gamma*(p*V(k-1,base,s+1,f)+(1-p)*V(k-1,base,s,f+1))
        return new>familiar+1e-12,new-familiar
    p,yes,no=g.practice()
    wait=V(H,g.prior,0,0)
    train=p*V(H,yes,0,0)+(1-p)*V(H,no,0,0)-g.cost
    b=first(H,g.prior) if H>0 else (False,0.)
    y=first(H,yes) if H>0 else (False,0.)
    n=first(H,no) if H>0 else (False,0.)
    return dict(rehearse=bool(train>wait+1e-12),wait=wait,trained=train,delta=train-wait,
               use_new_when_active=b[0],adv_over_wait_one=b[1],use_new_after_success=y[0],use_new_after_failure=n[0])
def report():
    print('H, rehearsal at rest?, if now needed unknown?, wait-val net-trained gain, unknown advantage vs first use familiar, unknown after practice + / -')
    for h in range(0,17):
        r=solve(Instance(),h)
        print(h,'yes' if r['rehearse'] else '-','yes' if r['use_new_when_active'] else '-',*[round(r[k],6) for k in ('wait','trained','delta','adv_over_wait_one')],r['use_new_after_success'],r['use_new_after_failure'])
    for g in [Instance(old=1.),Instance(persistent=False),Instance(informative=0.),Instance(rate=0.),Instance(rate=.2),Instance(rate=.5),Instance(rate=.75),Instance(informative=.5)]:
        print(g,'H=8',solve(g,8))
if __name__=='__main__':report()
