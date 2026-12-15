from stage15 import *
import math
def old_memory(rows):
    # P3 continuous source × survival integral, no latent state or stock fields used for calculation
    g=[40*p3.pressure(x.needs,0,0)['pressure'] for x in rows]
    assert all(x.gap==0 and x.duration==1 and x.kind in ('quiet','goal') and x.loss==0 for x in rows)
    r=[-math.log(.7)*max(x.channels) if x.psychological else 0. for x in rows]
    return fsum(g_i*((1-exp(-ri))/ri if ri else 1)*exp(-fsum(r[i+1:])) for i,(ri,g_i) in enumerate(zip(r,g)))
def verify():
    n=0
    for a in (0.,.1,.25,.5,.75,1.):
        for text in product('PCXUOM',repeat=4):
            row=[]
            for j,x in enumerate(text):
                if x=='P':f=setup(1)[4]
                elif x=='M':
                    f=replace(ending('C',a)[0],event=str(j),needs=setup(1)[4].needs)
                else:
                    f=ending(x,a)[0]
                    if x!='O':f=replace(f,event=str(j))
                row.append(f)
            d=p3.run(row,initial=p3.State(stock=0.))[-1]['end']
            assert eq(old_memory(row),d)
            n+=1
    print('history checks',n)
    pairs=0
    for a,x,y in product([.1,.5,.95,1.],range(6),range(6)):
        if x>=y:continue
        for events in ('C','X','CC','CX','CU','UX','U','O','XX'):
            q=.7**(a*sum(t in 'CX' for t in events))
            hi,lo=bid(history(y,events,a)),bid(history(x,events,a))
            first,second=bid(history(y,'O')),bid(history(x,'O'))
            assert all(eq((hi[j]-lo[j])/(first[j]-second[j]),q) for j in (0,1))
            pairs+=1
    print('proportionality checks',pairs)
    for model in ('fixed','shared','local','reinforce','replay'):
        def tests(t):
            c,x=probe(5,t,model)
            return tuple(int(a>b) for a,b in [(c,.54),(c,.66),(x,.27)])
        print(model,tests('OO'),tests('CO'))
    for alpha in [.1,.3,.5,.7,.9]:
        H,L=.6,.28
        post=lambda x:x+alpha*(1-x)
        print('reward-alpha',alpha,'high, low, gap',post(H),post(L),post(H)-post(L))
    # crossing rank tests under task-specific vs shared forgetting after C or X;
    # any two nondecreasing fixed bid functions of one common variable preserve order.
    for mode in ('shared','local','reinforce','fixed'):
        s,u=probe(5,'CO',mode),probe(5,'XO',mode)
        print('direction',mode,s,u,'crossing?',(s[0]-u[0])*(s[1]-u[1])<0)
    # Also test a positive early stock shift and all degrees of E: a benefit of avoiding
    # adverse feedback has no marginal utility once free system-led stopping is guaranteed.
    for rate in (.02,.05,.1,.2,.3,.5):
        v=p12.initial
        for t in range(1,500):
            v=p12.learn(v,-1,R(str(rate)))
            if -v>p12.cost:break
        print('update rate',rate,'first action',t)
if __name__=='__main__':verify()
