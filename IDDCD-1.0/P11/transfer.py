"""P11. Cross old historical assignments and novel projects. Synthetic counterfactuals."""
import test10 as p
from test10 import g,F,it,m,Counter
from collections import defaultdict
from statistics import mean
from functools import lru_cache
hist=tuple([1,0]*16)
base=p.train(hist)
@lru_cache(None)
def dist(x):
    m=[u for u in g.TRAIN if sum(a!=b for a,b in zip(x,u))==1]
    assert len(m)==6
    return tuple(m)
def traces(k,s):
    # Counterbalance the features attached to the SAME outcome at every time point.
    buckets=[[x for x in g.TRAIN if g.label(x,k,s)==y] for y in (-1,1)]
    assert len(buckets[0])==len(buckets[1])==16
    return [(buckets[y].pop(),2*y-1) for y in hist]
def scores(data):
    f,g2=p.predict(data,False),p.predict(data,True)
    amp={x:F(y+1,2) for x,y in data}
    views=dict(need={},flat={},near={},joint={})
    for x in g.TEST:
        views['need'][x]=F(0)
        views['flat'][x]=f(x)
        views['near'][x]=mean(amp[v] for v in dist(x))
        views['joint'][x]=g2(x)
    return views
def full():
    print('P10 order check',float(base))
    values=defaultdict(list)
    flips=Counter()
    for k in range(15):
        a,b=[traces(k,s) for s in (-1,1)]
        assert [y for x,y in a]==[y for x,y in b]
        assert set(x for x,y in a)==set(x for x,y in b)==set(g.TRAIN)
        assert all(dict(b)[x]==-y for x,y in a)
        A,B=scores(a),scores(b)
        for method in A:
            for view in (A,B):values[method].extend(view[method].values())
            if method!='need':
                assert mean(A[method].values())==mean(B[method].values())==F(1,2)
            assert all(A['joint'][x]==int(g.label(x,k,-1)>0) for x in g.TEST)
            flips[method]+=sum((A[method][x]>F(3,4))!=(B[method][x]>F(3,4)) for x in g.TEST)
    for name,row in values.items():
        assert len(row)==960
        print(name,'distrib',Counter(row),'mean',float(mean(row)),'flips',flips[name],
         'at prices 0.30,0.45,0.5,0.55,0.65,0.75,0.95,1.00:',
         [sum(v>F(i,100) for v in row) for i in (30,45,50,55,65,75,95,100)])
    assert flips['joint']==480
    return values
if __name__=='__main__':full()
