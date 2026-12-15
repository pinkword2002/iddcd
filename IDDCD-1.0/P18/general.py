"""P18 transfer. Competing hypotheses across teachers, only learning commonality
from outcome strings. Test is predictive, not evidence of a human unconscious route."""
from study18 import *
from math import comb,prod
from itertools import combinations
from fractions import Fraction as F
from collections import Counter

def admissible():
    seq=[]
    for a in combinations(range(12),6):
        y=tuple(int(i in a) for i in range(12))
        seq.append((sum(u==v for u,v in zip(y,y[1:])),y[0],y[-1],y))
    return seq
AD=admissible()
def getseries(R):
    # Match starts and ends across conditions. Each has six of each response.
    rows=[]
    for j,r in enumerate(R):
        s=j%2
        opts=[seq for k,b,l,seq in AD if (k,b,l)==(r,s,s)]
        rows.append(opts[(j//2)%len(opts)])
    return rows

def marginal(r,n):
    # beta integral for ordered observations under uniform single parameter
    return F(1,(n+1)*comb(n,r))
def getprob(history,prior=F(1,2),extend=None):
    # two hypotheses: one shared transition rate, or one per source. Ignore initial sign (cancels).
    stats=[(sum(u==v for u,v in zip(y,y[1:])),len(y)-1) for y in history]
    t,n=extend or (0,0)
    H=sum(r for r,_ in stats)+t
    k=sum(b for _,b in stats)+n
    common=prior*marginal(H,k)
    private=(1-prior)*prod(marginal(r,b) for r,b in stats)*marginal(t,n)
    post=common/(common+private)
    return post,post*F(H+1,k+2)+(1-post)*F(t+1,n+2)
def probe(r,signal,m=Model(),bernoulli=False):
    # Strict reset of e and personal expectation when the speaker switches. One supplied response.
    # After that response, compare common learned transition prediction with a forced teacher reset.
    if signal is None:return float(policy(.5,0,m))
    _,e=update(np.array(.5),np.array(bool(0),dtype=float),np.array(signal),True,m)
    p=float(r if signal==1 else 1-r)
    return float(policy(p,e,m))

def report():
    print('sequence counts',Counter((r,s) for r,s,e,y in AD if r in (3,9,1)))
    for R in [[9]*4,[3]*4,[9]+[1]*3]:
        h=getseries(R)
        print(R,'old data', [''.join(map(str,y)) for y in h])
        assert [sum(y) for y in h]==[6]*4 and [y[-1] for y in h]==[0,1]*2
        for p in (F(0),F(1,10),F(1,2),F(9,10),F(1)):
            wh,r=getprob(h,p)
            print('prior',float(p),'post',round(float(wh),6),'same',round(float(r),6),'action [none,pos,neg]',[round(probe(r,u),6) for u in (None,1,0)])
        # After observing common evidence at new teacher (half repeat, half reverse)
        for n in [0,4,12,24,48,96,192]:
            wh,r=getprob(h,extend=(n//2,n))
            print('new transitions',n,'same est',float(r),'common posterior',float(wh))
    # One alternative explanation: transfer could simply be a memory-based predictor.
    for r in [3,9]:
        for k in [0,1]:
            l=[y for same,s,e,y in AD if same==r and s==k]
            assert all(sum(seq)==6 and seq[-1]==k for seq in l)
if __name__=='__main__':report()
