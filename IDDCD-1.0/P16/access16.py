"""Same 30 P11 relation types, disjoint train/test, independent new parent options.
Pre-compilation vs raw cues vs purely internal association; accessibility is
a computational constraint. No report is used to infer the actual process."""
from stage16 import *
from functools import lru_cache
from collections import defaultdict
def cases():
    assert not set(g.TRAIN)&set(g.TEST)
    for k,sgn in product(range(15),(-1,1)):
        data=prev.traces(k,sgn)
        coef=[sum(t*g.features(u)[i] for u,t in data) for i in range(len(g.PAIRS))]
        ix=max(range(15),key=lambda i:abs(coef[i]))
        assert sum(map(abs,coef))==abs(coef[ix])==32
        i,j=g.PAIRS[ix]
        direction=1 if coef[ix]>0 else -1
        byone={bit:Q(sum(1 for u,t in data if u[i]==bit and t==1),sum(1 for u,t in data if u[i]==bit)) for bit in (-1,1)}
        assert all(prob==Q(1,2) for prob in byone.values())
        for u in g.TEST:
            yield (i,j,u[i],u[j],direction,byone[u[i]]),int(g.label(u,k,sgn)>0)
def latent(a,b,d):return int(d*a*b>0)
@lru_cache(None)
def pipeline(x,mode,include=True,report=True,q=Q(2,5),cost=Q(0),s_ben=Q(3,4),o_ben=Q(4,5)):
    # possible automatic encoding ('auto'), object compiled at screening ('compiled'),
    # raw one/two inputs admitted ('one','two'). Weighting after admission is separate.
    i,j,a,b,d,marginal=x
    if mode=='auto':
        c=()
        h=latent(a,b,d)
    elif mode=='compiled':
        c=(latent(a,b,d),)
        h=None
    elif mode=='one':
        c=(a,)
        h=None
    elif mode=='two':
        c=(a,b)
        h=None
    else:raise ValueError
    if h is not None: p=h
    elif mode=='compiled': p=c[0]
    elif mode=='two':p=latent(c[0],c[1],d)
    elif mode=='one':p=marginal
    verbal=c if report else ()
    w=gate(1,int(include),q)
    opts={'S':S,'O':O,'J':(s_ben,o_ben*p)}
    v=scores(w,opts)
    v['J']-=cost
    action=max(v,key=v.get)
    return action,verbal,p,state(w)
def run():
    data=list(cases())
    assert len(data)==960 and sum(y for x,y in data)==480
    rows=[]
    for name,mode,inc,rpt,ratio in [
        ('available,ignored','two',False,True,Q(2,5)),
        ('single','one',True,True,Q(2,5)),
        ('single increased other weight','one',True,True,Q(1,10)),
        ('pair','two',True,True,Q(2,5)),
        ('pair no report','two',True,False,Q(2,5)),
        ('compiled','compiled',True,True,Q(2,5)),
        ('automatically active','auto',True,True,Q(2,5)),
    ]:
        result=Counter()
        sequence=[]
        for x,y in data:
            act,r,p,s=pipeline(x,mode,inc,rpt,ratio)
            result[act,y]+=1
            sequence.append((act,r))
        print(name,s,result,'reports',sum(bool(r) for a,r in sequence))
        rows.append(sequence)
    assert rows[-1]==rows[-3]
    assert [a for a,r in rows[0]]==[a for a,r in rows[1]]
    assert [a for a,r in rows[-1]]==[a for a,r in rows[-2]]
    assert [r for a,r in rows[0]]==[r for a,r in rows[3]]
    # How often does the 1 vs 2 cue difference survive changes to terms?
    count=Counter()
    for s,o in product((Q(i,100) for i in range(60,91,5)),(Q(i,100) for i in range(60,96,5))):
        preds=[]
        for raw in ('one','two'):
            subset=[pipeline(x,raw,s_ben=s,o_ben=o)[0] for x,y in data]
            preds.append(subset.count('J'))
        count[tuple(preds)]+=1
    print('sensitivity 56 options',count)
    # after learning the child cues, their relevance to the parent depends on
    # the size and certainty of the joint offer, and the parent's concern, multiplicatively.
    s=Q(3,4);o=Q(4,5)
    for q in [Q(2,5),Q(1,10)]:
        w=gate(1,1,q)
        print('threshold',w,float((w[0]*(1-s))/(w[1]*o)))
if __name__=='__main__':run()
