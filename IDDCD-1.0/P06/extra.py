from variants import *
from itertools import permutations
def alterations(w):
    # generic transformation not limited to alternating words,
    # arbitrary renaming of tokens, all prefixes and suffixes.
    been=set()
    for n in range(len(w),0,-1):
        for v in (w[:n],w[-n:]):
            for perm in permutations(range(3)):
                x=tuple(perm[j] for j in v)
                if x not in been:
                    been.add(x);yield x
def trial2(t,j):
    target,m,w,st=case(t,j)
    initially=exact(target,m.m);m0=m.m.n;k0=m.trials-st
    events=0
    for x in alterations(w):
        y=m.ask(x,0)
        if m.m.pred(x,0)!=y:
            m.fork(x,0,y)
            events+=1
    return (t,j,k0,m0,initially,exact(m.m,target),m.trials-st,m.m.n,minimal(target),events)
def summarize(res):
    print('pairs',len(res),'worlds',len(set(z[0] for z in res)),'before',sum(z[4] for z in res),'after',sum(z[5] for z in res),'min/median/max',min(z[6] for z in res),median(z[6] for z in res),max(z[6] for z in res),'max followups',max(z[-1] for z in res),'failed',str([z for z in res if not z[5]][:4]))
if __name__=='__main__':
    out=[]
    for t in range(49,97):
        out.extend(trial2(t,j) for j in first_surprise(t))
        if (t-48)%8==0:summarize(out)
    assert len(out)==324
