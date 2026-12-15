from test10 import *
def replay(byworld,initial,eta,price=D,horizon=8):
    # fixed teacher need absent, no new utility/no feedback on prior need.
    # Each future item is distinct. Refusal causes no update, no feedback; reoffer another task.
    out=Counter()
    for idx,X in byworld.items():
        assert len(X)==len(set(X))==16
        x=initial;code=''
        for p in list(X.values())[:horizon]:
            take=p*x>price
            if take:
                x=(1-eta)*x
            code+=str(int(take))
        out[code]+=1
    return out
def main():
    worlds={}
    for key,sign,x,pre,post,truth in tasks():
        if post:
            assert truth
            worlds.setdefault((key,sign),{})[x]=post
    assert len(worlds)==30
    for a in (0,1,3,5,7,10,15,20,30,50,80,100):
        eta=F(a,100)
        paths=replay(worlds,B,eta)
        assert paths=={sequence(B,D,eta):30}
        print('decay',float(eta),'8 real choices',paths)
    for hist in [[1,1,1,1,0,0,0,0],[0,0,0,1,1,1,1,0]]:
        h=train(hist)
        print('history',hist,'learned vs constant', replay(worlds,h,memory_rate), replay(worlds,B,0))
    hist=[u for u in it.product([0,1],repeat=8) if sum(u)==4]
    cnt=Counter()
    # Unmatched preference weights. Evaluate how many paired models coincide initially at p=.5 and 1.
    for h,b in it.product(map(train,hist),[F(i,100) for i in range(101)]):
        x=(h>2*D,h>D)
        y=(b>2*D,b>D)
        if x!=y:cnt['different_start']+=1;continue
        if x[1]==False:cnt['both_never']+=1;continue
        assert sequence(h,D,memory_rate)!=sequence(b,D,0)
        cnt['indistinguishable_then_diverge']+=1
    print('control',cnt)
    print('eta cutoff for 8/8',1-float(D/B)**(1/7))
    # Cost alone cannot distinguish mechanisms if first-round latent values are matched.
    # Varying method only: p=.5 vs p in [.5,1]; stable preference vs uncertainty preference.
    for p in [F(i,10) for i in range(5,11)]:
        print('subjective p',float(p),'continuation',round(float(B*p-D),4),'reveal',round(float(B)*p6.h2(float(p))-float(D),4))
    for noise in [F(0),F(1,20),F(1,10),F(1,4),F(2,5)]:
        initial=0;after=0
        for k,s in it.product(range(len(g.PAIRS)),(-1,1)):
            data=g.Case(k,s).history()
            pre=predict(data,False);post=predict(data,True)
            for i,x in enumerate(g.TEST):
                # symmetric uncertainty about fidelity of the inferred relationship
                p=post(x)*(1-noise)+(1-post(x))*noise
                assert pre(x)==F(1,2)
                initial+=int(pre(x)*B>D)
                after+=int(p*B>D)
        print('anticipated flip probability',float(noise),initial,after)
if __name__=='__main__':main()
