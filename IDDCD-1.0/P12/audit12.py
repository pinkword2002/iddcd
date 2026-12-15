from p12 import *
import math

def check():
    traincases=list(make())
    opposite=list(make(True))
    n=0
    for (i,y,v,h,_),(i2,y2,v2,h2,_) in zip(traincases,opposite):
        assert i==i2 and y==y2 and h==h2
        assert pick(v)!=pick(v2)
        n+=1
    print('recognition held fixed, reverse affect',n)
    print('recognition without approval value zero',all(pick(u[-1])=='rest' for u in traincases))
    # Compare an independent weighted history readout without retained state
    seen=0
    for eta in (F(5,100),F(10,100),F(20,100),F(30,100)):
        for post in it.product((-1,0,1,None),repeat=5):
            x=initial
            ys=[]
            for z in post:
                if z!=None:ys.append(z)
                x=learn(x,z,eta)
                q=1-eta
                z2=initial*q**len(ys)+eta*sum(y*q**i for i,y in enumerate(ys[::-1]))
                assert x==z2
                seen+=1
    print('equivalent timepoints to reconstruction',seen)
    tab=Counter()
    for ai,ci in it.product(range(5,31),range(10,51)):
        rate=F(ai,100)
        c=F(ci,100)
        count,end=free(initial,-1,100,rate,c)
        r=after(initial,-1,10,rate)
        if rate<=2*c/(1+c):assert end>=-c
        tab[yes(end,c),yes(r,c)]+=1
    print('rate 5-30%, cost 10-50%, free end vs 10 negative experiences',tab)
    # allow different external input while the person does not work.
    for alpha in [F(x,100) for x in (5,10,20,30,70)]:
        n,end=free(initial,-1,20,alpha)
        rest=next((j for j in range(100) if yes(after(end,-1,j,alpha))==-1),None)
        print('rate,at stop, extra, state',float(alpha),n,rest,float(end))
    # Behavior only under alternative rates, emotional valence cannot be inferred from past endorsement.
    assert learn(F(0),None)==0 and after(initial,None,100)==initial
    print('stable vs decaying affect when no new info: first passive elapsed steps to neutral',
          [(i,next((t for t in range(201) if initial*(1-F(i,100))**t<=cost),None)) for i in (0,1,5,10)])
if __name__=='__main__':check()
