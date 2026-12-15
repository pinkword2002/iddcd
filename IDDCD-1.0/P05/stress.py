from core import *
from run import show
def confirm(qs,m,seed,p,select=True):
    # New probes are longer than ordinary training. Classification never uses odd parity labels.
    rng=Random(seed+5146367)
    receive=feedback_for(m,p,seed+45601)
    v=[]
    while len(v)<64:
        w=tuple(rng.choices(ALPHA,k=rng.randint(18,24)))
        x=rng.randrange(32)
        if (w,x) not in qs.memory:
            y=1 if receive(w,x,1) else -1
            v.append((w,x,y))
    return min([z[1] for z in qs.published], key=lambda g:(sum(g.pred(w,x)!=y for w,x,y in v),g.n))
def one(m,s,p,rep):
    a=fit(m,s,448,rep,p)
    x=a.m
    sel=confirm(a,m,s,p)
    tests=natural(m,s,32)
    return dict(n=m.n,k=rep,p=p,built=x.n>1,first=a.mark is not None,unstable=a.fail=='inconsistent',t=a.trials,
        exact=exact(m,x),acc=acc(x,tests),passed=sel.n>1,check=exact(m,sel),val=acc(sel,tests),# ground truth used only for scoring
        maxw=a.maxlen)
def noise():
    fixed=[(static(14+i%30),1001400+i) for i in range(300)]
    ma=suite()
    for group,cases in [('fixed',fixed),('dynamic',ma)]:
        for p in (0.,.01,.05):
            for rep in (1,3,5):
                rows=[one(m,s,p,rep) for m,s in cases]
                show(group,rows)
                print('counts',[(k,sum(r[k] for r in rows)) for k in ['built','passed','exact','check']])
if __name__=='__main__':noise()
