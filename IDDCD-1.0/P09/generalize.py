from core import suite,fit,exact,natural,acc,ALPHA,indistinguishable,minimal,TEST,TRAIN,Agent,feedback_for
from random import Random
from statistics import mean
from collections import Counter,defaultdict
from itertools import product
from verify5 import proof

def examiner(seed,offset,items):
    r=Random(seed+offset)
    cards=r.sample(range(32),items) if items<=32 else r.choices(range(32),k=items)
    return [(tuple(r.choices(ALPHA,k=r.randrange(18,25))),x) for x in cards]
def point(env,m,x):return int(m.pred(*x)==env.pred(*x))
def run(offset=7119101,items=20,check=False):
    res=defaultdict(list)
    for j,(env,seed) in enumerate(suite()):
        a=fit(env,seed,256)
        # Stopping only uses 20 aggregate assessment outcomes; the environment never discloses its state table.
        # Each candidate is frozen. Later models are generated for sensitivity analysis only.
        pool=examiner(seed,offset,items)
        assert len({w for w,x in pool})==items
        assert all(len(w)<18 and x<32 for w,x in a.memory)
        assert a.m.n==env.n and exact(env,a.m)
        init=a.published[0][1]
        assert init.n==1 and not exact(env,init)
        unseen=natural(env,seed)
        assert all(len(w)>=32 for w,z in unseen)
        trials=[]
        for t,m in a.published:
            assert m.O[0]==env.O[0] and all(m.pred((),x)==env.pred((),x) for x in range(32))
            correct=[point(env,m,item) for item in pool]
            ok=exact(env,m)
            if ok:proof(env,m)
            trials.append((t,m,correct,ok,acc(m,unseen)))
        for ncontext,q in product((0,items//2,items), (75,95)):
            need=items*q//100
            assert 100*need==items*q
            for i,(t,m,s,ok,val) in enumerate(trials):
                if sum(s[:ncontext])+items-ncontext>=need:break
            before=trials[0][-1]
            if ncontext==0:assert i==0
            if check and j%31==0:
                replay=fit(env,seed,t)
                assert replay.m==m and replay.trials==t
            res[(ncontext,q)].append((int(i>0),int(ok),val,before,t-a.published[0][0],t,env.n))
    return res
def readout(res):
    for condition,rows in sorted(res.items()):
        print(condition,len(rows),'advance',sum(r[0] for r in rows),'exact',sum(r[1] for r in rows),'new scores %.5f old %.5f additional trials %.2f'%(mean(r[2] for r in rows),mean(r[3] for r in rows),mean(r[4] for r in rows)))
        assert len(rows)==400
if __name__=='__main__':
    z=run(check=True);readout(z)
    for o in [719221,3344401]:
        print('Other list',o)
        readout(run(o))
