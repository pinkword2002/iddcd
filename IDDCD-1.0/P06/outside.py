from p6 import *
from fractions import Fraction
from core import indistinguishable,minimal
from math import comb
# 48 additional hypothesis formulations, same pre-phase history.
# A change can depend on a consecutive alternation of the two letters in an unordered pair.
def alt(a,k,latch,j=14):
    pair=(a,(a+1)%3)
    def state(ch,n):return 1+2*(n-1)+pair.index(ch)
    def step(st,ch):
        if st and latch and (st-1)//2+1==k:return st
        if ch not in pair:return 0
        if not st:return state(ch,1)
        last=pair[(st-1)%2];n=(st-1)//2+1
        return state(ch,1 if ch==last else min(k,n+1))
    T=tuple(tuple(step(st,ch) for ch in range(3)) for st in range(2*k+1))
    O=(j,)*(2*k-1)+(j^1,j^1)
    return FSM(T,O)
def altname(a,k,latch):
    return tuple((a+i%2)%3 for i in range(k))+((a+2)%3,)*latch
def ordinary(h):
    a,k,l=h
    return (a,)*k+((a+1)%3,)*l
def independent(h,w):
    a,k,l=h
    left=0
    for i,ch in enumerate(w):
        if ch==(a+2)%3:left=0
        elif i and ch==w[i-1]:left=1
        else:left+=1
        if l and left>=k:return 1
    return int(left>=k)
ACTS=tuple(a.word() for a in A)+tuple(altname(*h) for h in TRUE[1:])
ENVS=E+tuple(alt(*h) for h in TRUE[1:])
M=tuple(sum(1<<i for i,e in enumerate(ENVS) if e.terminal(w)!=14) for w in ACTS)
assert len(set(ACTS))==96 and len(set(ENVS))==97
assert M[:48]==MASK and all(x>>48==y for x,y in zip(M[48:],MASK))
FULL=(1<<97)-1
def score_index(mask,i,weight=1,price=.1):
    gain=h2((M[i]&mask).bit_count()/mask.bit_count())
    return weight*gain-price
@lru_cache(None)
def best(mask,weight=1,price=.1):
    # No repeats are possible at a positive cost since all outcomes here are deterministic.
    vals=[score_index(mask,i,weight,price) for i in range(96)]
    k=max(range(len(vals)),key=vals.__getitem__)
    return k if vals[k]>1e-12 else None
def trial(t,mask=ALL,weight=1,price=.1,budget=16):
    history=[]
    for _ in range(budget):
        a=best(mask,weight,price)
        if a is None:break
        x=ENVS[t].terminal(ACTS[a])-14
        history.append((a,x))
        mask=mask & (M[a] if x else ~M[a])
        assert mask!=0
    return history,mask
def random_extra(t,k):
    tr,mask=trial(t)
    assert mask==1 and len(tr)==6 and not any(z for x,z in tr)
    remaining=96-len(tr)
    positive=sum(int((v>>t)&1) for v in M)
    assert positive==sum(ENVS[t].terminal(w)==15 for w in ACTS)
    return 1-Fraction(comb(remaining-positive,k),comb(remaining,k))
def main():
    # crosscheck using direct history implementation rather than generated machines.
    rng=Random(1762)
    for j,h in enumerate(TRUE[1:],49):
        e=ENVS[j]
        for w in list(ACTS)+[tuple(rng.choices(range(3),k=12)) for _ in range(30)]+[altname(*h)+(0,1,1,1,0,1),altname(*h)[:-1]]:
            assert independent(h,w)==e.terminal(w)-14
        assert all(e.terminal(w)==14 for w in ACTS[:48])
        assert all(e.terminal(w)==14 for w in [tuple(rng.choices(range(3),k=12)) for _ in range(12)])
    for scale in (1.,10.,100.,1000.):
        for m in (ALL,FULL):
            results=[trial(j,m,scale) for j in range(49,97)]
            print('weight',scale,'# prior',m.bit_count(),'exact',sum(bool(mask==1<<j) for j,(r,mask) in enumerate(results,49)),'lengths',Counter(len(r) for r,_ in results),'concluded static',sum(mask==1 for r,mask in results),'ever alt',sum(any(a>=48 for a,y in r) for r,mask in results))
    print('random additions, hit a contradiction only')
    for k in (1,2,4,6,8,10,12,16):
        print(k,float(mean(random_extra(j,k) for j in range(49,97))))
    for m in [ALL,FULL]:
        print('ex',trial(49,m))
    assert all(trial(j,FULL)[1]==1<<j for j in range(97))
    assert all(trial(j,ALL)[1]==1 for j in range(49,97))
    print('true but unmodelled static?',sum(exact(ENVS[j],static(14)) for j in range(49,97)))
if __name__=='__main__':main()
