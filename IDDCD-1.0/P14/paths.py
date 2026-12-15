"""P14, constructed decision tests, no human data. Outcome = first genuine, need-relevant recognition.
A student can submit a revision to their usual teacher, approach a second evaluator once,
or stop. If a request fails, the remaining opportunity may be used. A failed request
reveals no information about the OTHER source. No reward for visible praise per se.
"""
from p13 import Q,models,trial,base,S,COST,p12
from itertools import product
from functools import lru_cache
from collections import Counter
from audit import parallel
ROWS={'early':(40,42,6,12),'late':(40,6,42,12)}
def levels(key='C',rate=p12.a,fn=trial):
    e=base
    out=[]
    for _ in range(4):
        t=fn(models[key],e=e,s=S,yoked=True,sign=-1,alpha=rate)
        out.append(t.wanting)
        e=t.association_next
    return tuple(out)
def hazards(row):
    return tuple(Q(n,sum(row[i:])) for i,n in enumerate(row[:-1]))
@lru_cache(None)
def solve(row,m,limit,alt=None,cost=COST):
    h=hazards(row)
    # Before the decision, first submission has failed. m indexes additional failures to date.
    def rec(step,i,b):
        if step==limit:return (Q(0),'end',{})
        scores={'stop':Q(0)}
        if i<len(h):
            scores['revise']=h[i]*m[step]-cost+(1-h[i])*rec(step+1,i+1,b)[0]
        if b:
            scores['other']=alt*m[step]-cost+(1-alt)*rec(step+1,i,False)[0]
        v=max(scores.values())
        return v,tuple(a for a in scores if scores[a]==v),scores
    return rec(0,1,alt is not None)
def verify(row,m,limit,alt,cost):
    # Separate brute-force expectation over plans and possible hidden worlds.
    K=['revise']+(['other'] if alt is not None else [])
    opts={}
    for length in range(limit+1):
        for path in product(K,repeat=length):
            if path.count('other')>1 or path.count('revise')>2: continue
            v=0
            for first,w in enumerate(row[1:],start=1):
                for can_other,y in enumerate((1-(alt or 0),alt or 0)):
                    paid=0;nr=0
                    for step,a in enumerate(path):
                        paid-=cost
                        if a=='revise': nr+=1
                        if (a=='revise' and first==nr) or (a=='other' and can_other):
                            paid+=m[step]
                            break
                    v+=paid*Q(w,sum(row[1:]))*y
            opts[path]=v
    val,acts,details=solve(row,m,limit,alt,cost)
    assert max(opts.values())==val
    assert set(acts)==set(path[0] if path else 'stop' for path in opts if opts[path]==val)
    return opts
def report():
    m=levels()
    assert levels(fn=parallel)==m
    print('latent M:',[float(x) for x in m])
    for name,row in ROWS.items():
        h=hazards(row)
        print(name,'conditional hazards:',h,'WTP',[float(x*y) for x,y in zip(h,m)])
        for method,vals in [('fixed',(m[1],)*3),('dynamic',m[1:])]:
            for q in (None,Q(3,5),Q(0)):
                for H in (1,2):
                    verify(row,vals,H,q,COST)
                    value,act,scores=solve(row,vals,H,q,COST)
                    print(method,'q',q,'opportunities',H,act,{k:round(float(v),6) for k,v in scores.items()})
    print('additional chance requirements post',float(COST/m[1]), 'other q=.6',float(m[1]*Q(3,5)))
    print('late, price breakpoints',float((m[1]*Q(1,10)+m[2]*Q(7,10))/Q(19,10)),float(m[1]*Q(8,19)))
    for i in ['A','B','C','D0']:
        m=levels(i)
        print(i,[(name,H,solve(row,m[1:],H)[1],round(float(solve(row,m[1:],H)[2]['revise']),4)) for name,row in ROWS.items() for H in [1,2]])
    m=levels()
    for c in (Q(1,4),Q(29,100),COST,Q(31,100)):
        print('cost',float(c),'late 2',float(solve(ROWS['late'],m[1:],2,cost=c)[2]['revise']))
    for a in [Q(0),Q(1,20),Q(1,10),Q(3,20),Q(1,5)]:
        m=levels(rate=a)
        print('alpha',float(a),[float(x) for x in m],float(solve(ROWS['late'],m[1:],2)[2]['revise']))
if __name__=='__main__':report()
