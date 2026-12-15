from p13 import *
def parallel(model,*,s=S,e=base,willingness=None,cost=COST,sign=-1,yoked=False,alpha=p12.a):
    """Same prior E influences both wanting and susceptibility; no wanting -> emotion."""
    b,h=model
    w=(1-b)*s+b*e if willingness is None else willingness
    take=w>cost
    y=sign if yoked or take else None
    sensitivity=(1-h*b)*s+h*b*e
    f=y*sensitivity if y is not None else None
    return Trace(e,w,take,y,f,p12.learn(e,f,alpha))
def compare():
    count=0
    branches=Counter()
    # 3 different rates of attitude mediation and feedback, positive and negative signals,
    # 4 costs, different old feelings and current drives. Entirely passive and voluntary feedback.
    for b,h,e,s,c,sgn,yo in product([Q(1,4),Q(1,2),Q(3,4)], [Q(1,4),Q(1,2),Q(3,4)],
                            [Q(i,10) for i in range(11)],[Q(i,10) for i in range(11)],
                            [Q(i,10) for i in (1,3,6,9)],[-1,1],[True,False]):
        C=Model(b,h)
        args=dict(e=e,s=s,cost=c,sign=sgn,yoked=yo)
        y=trial(C,**args)
        z=parallel(C,**args)
        assert y==z
        count+=1
        branches[y.take,yo]+=1
    print('separate parallel model vs mediated model without do(M)',count,branches)
    for fn in trial,parallel:
        print(fn.__name__, 'change pre E with yoked adverse feedback')
        for e in LOW,HIGH:
            r=fn(models['C'],e=e,yoked=True)
            print('E change',float(e),*[float(x) for x in [r.wanting,r.feeling_after,r.association_next]])
        print(fn.__name__, 'direct do(M) with yoked adverse feedback')
        for m in LOW,HIGH:
            r=fn(models['C'],e=S,willingness=m,yoked=True)
            print('M change',float(m),*[float(x) for x in [r.wanting,r.feeling_after,r.association_next]])
def check():
    totals=Counter()
    for s,a,c in product([Q(i,10) for i in range(1,11)],[Q(i,100) for i in (2,5,10,20,30)], [Q(i,100) for i in (20,30,40,50,60,70,79)]):
        diffs=[]
        for name,model in models.items():
            l1,h1=(trial(model,s=s,willingness=m,alpha=a,cost=c) for m in (LOW,HIGH))
            l2,h2=(trial(model,s=s,willingness=m,alpha=a,cost=c,yoked=True) for m in (LOW,HIGH))
            assert not l1.take and h1.take
            assert l1.association_next>h1.association_next
            assert (l2.association_next>h2.association_next)==(name in ('B','C'))
            diffs.append(h1.association_next-l1.association_next)
        totals['all']=totals['all']+1
        if len(set(diffs))==1:totals['identical']+=1
    print('free-will exposure divergence always, equality subset',totals)
    for sign in (1,-1):
        for name,m in models.items():
            l,h=(trial(m,willingness=x,sign=sign,yoked=True) for x in (LOW,HIGH))
            print(sign,name,float(h.feeling_after-l.feeling_after),float(h.association_next-l.association_next))
    for c in (COST,Q(3,5)):
        print('pre change, cost',float(c),[(nm,[trial(m,e=i,cost=c).take for i in (LOW,HIGH)]) for nm,m in models.items()])
if __name__=='__main__':compare();check()
