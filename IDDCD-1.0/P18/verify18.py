from general import *
from itertools import product
def basic():
    h=history()
    for kind,rate in [('choice',(.75,.75)),('everyone',(.75,.75)),('choice',(.25,.75)),('everyone',(.25,.75)),('yokeA',(.75,.75)),('yokeB',(.75,.75)),('nothing',(.75,.75))]:
        x,c=after(h,kind=kind,rates=rate,times=(0,4,11,12,24,48,96,192),full=True)
        print(kind,rate,'cross',c)
        for t in x:
            p=x[t];q=p['raw'][2]
            print(t,'p%% %.3f %.3f diff %.3f, SE %.3f, counts %.2f/%.2f, no feedback %.2f/%.2f'%( *(100*p['prob']),100*p['gap'],100*p['se'],*p['count'],*(100*p['notyet'])))
            if kind in ('yokeA','yokeB'):assert (p['raw'][4][0]==p['raw'][4][1]).all()
            if kind=='everyone' and rate[0]==rate[1]:
                # exact convergence of expectations, optional voluntary choice assessed on clones
                assert np.max(abs((p['raw'][0][0]-p['raw'][0][1])-(x[0]['raw'][0][0]-x[0]['raw'][0][1])*.7**t))<1e-12
            if kind=='nothing':assert np.array_equal(q,x[0]['raw'][2])
def validate():
    print('ablation')
    h=history()
    for m in [Model(),Model(alpha=0),Model(eta=0),Model(eta=0,alpha=0),Model(negative=0),Model(missing=.2),Model(idle=.05)]:
        z,_=after(h,m=m,kind='choice')
        e,_=after(h,m=m,kind='everyone')
        print((m.alpha,m.eta,m.negative,m.missing,m.idle), 'prob gaps', [round(z[j]['gap'],4) for j in (0,12,24,48,192)],'both see',round(e[24]['gap'],5))
    shifts=[];swap=[]
    for sd in (0,1):
        h=history(1024,seed=34020+sd,order='independent')
        for eta,alpha,temp,cost in product((.15,.3,.45),(.05,.1,.2),(.05,.1,.2),(.2,.3,.4)):
            m=Model(eta=eta,alpha=alpha,temp=temp,cost=cost)
            opt=dict(h=h,m=m,H=48,times=(24,48),seed=18041+sd)
            c,_=after(**opt,kind='choice')
            f,_=after(**opt,kind='everyone')
            s,t=after(**opt,kind='choice',rates=(.25,.75))
            u,v=after(**opt,kind='everyone',rates=(.25,.75))
            shifts.append((c[24]['gap'],f[24]['gap'],c[48]['gap'],f[48]['gap']))
            swap.append((t,v))
    a=np.array(shifts)
    print('n',len(a),'choice>everyone',sum(a[:,0]>a[:,1]),sum(a[:,2]>a[:,3]),a.min(0),a.max(0))
    print('swap times, none if later than 48',Counter(z[0] for z in swap),Counter(z[1] for z in swap))
    print('free slower n',sum(t==None or t>v for t,v in swap))
def transfers():
    rs=[getprob(getseries(x))[1] for x in ([9]*4,[3]*4,[9,1,1,1])]
    z=Counter()
    for a,n,c,temp in product((.05,.1,.2,.4),(.4,.6,.8,1.),(.2,.3,.4),(.05,.1,.2)):
        m=Model(N=n,alpha=a,cost=c,temp=temp)
        z[tuple(probe(r,1,m)>probe(r,0,m) for r in rs)]+=1
    print('pos>neg count',z)
if __name__=='__main__':basic();validate();transfers()
