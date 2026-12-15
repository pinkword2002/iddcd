"""P12 hypothetical mechanisms only; fixed pairing and crossed motor/goal identity."""
import transfer as t
from transfer import F, p, it, g, Counter
from collections import defaultdict
a=F(str(g.Adapt().emotional))
cost=F(3,10)
def learn(v,u,a=a):
    return v if u is None else v+a*(u-v)
def after(v,u,n,rate=a):
    for j in range(n):v=learn(v,u,rate)
    return v
def yes(v,c=cost):
    return int(v>c)-int(v<-c)
def make(affect_reversed=False):
    # sign counterbalancing ensures that button 0 is not always the endorsed class.
    for k,s in it.product(range(15),(-1,1)):
        data=t.traces(k,s)
        relation=p.predict(data,True)
        # estimate latent feature from past observations alone, no true index at test
        coeff=[sum(b*g.features(x)[r] for x,b in data) for r in range(len(g.PAIRS))]
        found=max(range(len(coeff)),key=lambda i:abs(coeff[i]))
        assert abs(coeff[found])==len(data) and sum(map(abs,coeff))==len(data)
        h=[F(0),F(0)];e=[F(0),F(0)];neutral=[F(0),F(0)]
        # Association to the product, and reward tied to the old action.
        for x,b in data:
            cid=int(g.features(x)[k]>0)
            button=cid
            y=(b+1)//2
            neutral[cid]=learn(neutral[cid],0)
            e[cid]=learn(e[cid],1-y if affect_reversed else y)
            h[button]=learn(h[button],y)
        assert h==(e[::-1] if affect_reversed else e) and min(e)==0 and max(e)==1-(1-a)**16
        # pair targets differing in one relevant cue and one irrelevant cue; both unseen.
        i,j=g.PAIRS[k]
        ell=min(f for f in range(6) if f not in (i,j))
        for x in g.TEST:
            if g.features(x)[k]>0: continue
            y=tuple(-v if r in (i,ell) else v for r,v in enumerate(x))
            assert y in g.TEST and g.features(y)[k]>0
            old=[int(relation(x)),int(relation(y))]
            assert set(old)=={0,1}
            # Agent consults learned relation, no truth provided at choice time
            val=[e[int(g.features(w)[found]>0)] for w in (x,y)]
            assert val==[max(e)*(1-z if affect_reversed else z) for z in old]
            yield (k,s,x),old,val,h,neutral
def pick(v,c=cost):
    if max(v)<=c:return 'rest'
    if v[0]==v[1]: return 'tie'
    return v.index(max(v))
def test():
    cases=list(make())
    assert len(cases)==len(set(k for k,*_ in cases))==480
    # The explicit prediction of new recognition and unmet need are both fixed at 0.
    for swap in (False,True):
        for u,n in [(None,0),(0,10),(-1,10)]:
            out=defaultdict(Counter)
            for idx,old,e,h,neutral in cases:
                E=[after(x,u,n) if b else x for b,x in zip(old,e)]
                W=list(reversed(h)) if swap else h
                for mode,v in dict(recognition=[0,0],motor=W,affect=E,record=e,neutral=neutral).items():
                    j=pick(v)
                    out[mode][('old' if old[j] else 'other') if type(j)==int else j]+=1
            print('switch',swap,'experience',u,n,dict(out))
            assert out['recognition']==out['neutral']=={'rest':480}
            assert out['record']=={'old':480}
            assert out['motor']=={('other' if swap else 'old'):480}
            assert out['affect']=={('rest' if n else 'old'):480}
def free(v,u,n,rate=a,c=cost):
    actions=[]
    for i in range(n):
        active=v>c
        actions.append(int(active))
        if active: v=learn(v,u,rate)
    return sum(actions),v
initial=after(0,1,16)
def feedback():
    for u in (None, F(3,5),0,-1):
        z=[after(initial,u,m) for m in range(21)]
        print('affective input',u,[(i,round(float(z[i]),4)) for i in [0,1,3,4,5,8,9,10,15,20]],
              'first no approach',next((i for i,x in enumerate(z) if x<=cost),None),'first avoid',next((i for i,x in enumerate(z) if x<-cost),None))
        for n in (10,20):
            cnt,end=free(initial,u,n)
            print('free',n,cnt,float(end),yes(end))
    print('sensitivity from same initial')
    for r in [F(j,100) for j in (2,5,10,15,20,30,40,50,60,70,90)]:
        count,end=free(initial,-1,100,rate=r)
        print(float(r),count,float(end),yes(end),yes(after(initial,-1,10,r)))
    print('cost sensitivity')
    for c in (F(1,10),F(2,10),cost,F(4,10),F(5,10),F(3,4)):
        print(float(c),free(initial,-1,100,c=c),yes(after(initial,-1,10),c))
    assert free(initial,-1,20)[0]==4 and yes(free(initial,-1,20)[1])==0
    assert yes(after(initial,-1,10))==-1 and yes(after(initial,0,10))==0
if __name__=='__main__':test();feedback()
