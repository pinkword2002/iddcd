from extra import *
from fractions import Fraction
from itertools import islice
import copy
def verify(m,truth):
    assert m.n==minimal(truth)
    # Independently quotient the two terminal latch states if they are present.
    def canon(u):
        if u==truth.n-1 and all(z==u for z in truth.T[u]):
            assert all(z==u-1 for z in truth.T[u-1])
            assert truth.O[u]==truth.O[u-1]
            return u-1
        return u
    correspondence={r:canon(truth.state(w)) for r,w in enumerate(m.R)}
    assert len(set(correspondence.values()))==len(m.R)
    for i,s in correspondence.items():
        assert truth.O[s]==m.O[i]
        for a in range(3):
            assert correspondence[m.T[i][a]]==canon(truth.T[s][a])
def continue_it(learner,truth,stream,limit):
    learner.limit=limit
    events=0;beg=learner.trials;visits=0
    try:
        for v in stream:
            observed=learner.ask(v,0)
            visits+=1
            if learner.m.pred(v,0)!=observed:
                learner.fork(v,0,observed)
                events+=1
            if learner.trials>=limit:break
    except End:pass
    ok=exact(learner.m,truth)
    if ok:verify(learner.m,truth)
    return ok,learner.trials-beg,visits,events
def baseline_seq(s):
    rng=Random(s)
    while True:
        yield tuple(rng.choices([0,1,2],k=rng.randint(1,21)))
def compare(t,j):
    env,a,w,n=case(t,j)
    a1=copy.deepcopy(a)
    v1=continue_it(a1,env,alterations(w),n+3600)
    other=continue_it(a,env,baseline_seq(100003*t+j),n+3600)
    return (v1[0],other[0],a1.trials-n,a.trials-n,v1[2],other[2])
if __name__=='__main__':
    rows=[]
    for t in range(49,97):
        for j in first_surprise(t):
            rows.append(compare(t,j))
        if (t-48)%16==0:print(len(rows),list(map(sum,zip(*rows))))
    assert len(rows)==324
    for col in range(6):print(col,'n sum min median max',len(rows),sum(v[col] for v in rows),min(v[col] for v in rows),median(v[col] for v in rows),max(v[col] for v in rows))
