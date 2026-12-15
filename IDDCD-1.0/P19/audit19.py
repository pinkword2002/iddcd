from synthesis import *
from math import comb,exp
def arraycheck(dt):
    r=simulate(dt,Config(),times=(12,24),retain=True)
    z=r[24]
    print('counts', z['learn']*dt.n, z['relation']*dt.n, 'total decisions',z['show']*dt.n)
    assert all((dt.acqs[None,:]<=z['raw'][0]).ravel()==z['raw'][5].ravel())
    for reset in ['','e','v','ev']:
        x=simulate(dt,Config(reset=reset),times=(24,),retain=True)[24]
        print('reset',reset,'skill',x['learn'],'gap',x['gain'])
        if reset=='ev':assert all(np.allclose(u[0],u[1]) for u in x['raw'])
    print('same 12 private tasks',dt.cap[:,12].mean(),dt.val[:,12].mean())
    # constant probability baseline with two parameters; early count average and frozen rate
    # exact expectation under independent binomial sampling of opportunities + task-specific acquisition threshold
    def constant(probs,steps=24):
        return np.array([sum(dt.cap[:,j].mean()*comb(steps,j)*x**j*(1-x)**(steps-j) for j in range(steps+1)) for x in probs])
    for estim in [r[12]['show']/12, z['show']/24]:
        avg=constant(estim)
        print('constant propensity fit:',estim,'24-step expected skill',avg,'gap',avg[0]-avg[1])
    print('simple opportunity learner',np.max(np.abs(dt.cap[:,12].mean()-np.array([dt.cap[:,12].mean()]*2))))
def check(dt):
    n=0
    for access,release,w,coupling in product(['private','public'],[.0,.3,.5],[0.,.35,.7,1.],[.0,.35]):
        cfg=Config(access=access,release=release,wself=w,coupling=coupling)
        a=simulate(dt,cfg,times=(1,12,24,32),retain=True)
        b=simulate(dt,replace(cfg,method='history'),times=(1,12,24,32),retain=True)
        for t in a:
            for u,v in zip(a[t]['raw'],b[t]['raw']):assert np.allclose(u,v,atol=1e-12,rtol=1e-12)
            if access=='private':
                assert a[t]['gain']==0 and a[t]['learn'][0]==dt.cap[:,t].mean()
            n+=1
    print('decision replays',n)
def sensitivity():
    for noise in (0.,.05,.15):
        dt=Inputs(rep=24,seed=345890,noise=noise)
        rows=[]
        # sweep 81 decision settings (fixed warmup learning rates). Two alternate routes.
        for beta,cost,temp,w in product((.25,.5,.75),(.2,.3,.4),(.05,.1,.2),(.4,.7,1.)):
            c=Config(beta=beta,cost=cost,temp=temp,wself=w)
            a=simulate(dt,c,times=(24,))[24]
            b=simulate(dt,replace(c,access='private'),times=(24,))[24]
            rows.append([a['gain'],b['gain'],b['learn'][0],b['show'][0]-b['show'][1]])
        d=np.array(rows)
        print('noise',noise,'24 opportunities',len(rows),'public gap positive n',np.sum(d[:,0]>0),'gap [min,median,max]',np.quantile(d[:,0],[0,.5,1]),'private gap max',np.abs(d[:,1]).max(),'private pass',d[0,2],'speaking gap extremes',d[:,3].min(),d[:,3].max())
        for k in ('public','private'):
            b=simulate(dt,Config(access=k),times=(24,))[24]
            print('default',k,b['learn'],b['show'],b['acc'])
    check(Inputs(rep=4,seed=190075,noise=.05))
def scalar(dt):
    c=Config(coupling=.35,release=.3)
    z=simulate(dt,c,times=(24,),retain=True)[24]
    # fresh evaluation of a subset using P3 pressure and interval integration, and P4 live learning.
    for i in range(0,dt.n,13):
        for n in range(2):
            a=g.Learner(g.Policy(trigger='failures',budget=4))
            case=g.Case((i//64)//2,[-1,1][(i//64)%2],dt.seed+i%64)
            data=iter(case.history())
            N=[.8,.8];V=[dt.v0[n,i],.5];E=[dt.e0[n,i],.0];D=0;cnt=0;sr=0
            for j in range(24):
                m=[max(0,(v+e)/2) for v,e in zip(N,E)]
                u=.7*(m[0]+.35*D/100)*V[0]+.3*m[1]*V[1]-.3
                act=dt.go[j,i]<1/(1+exp(-10*u))
                feedback=[0,0]
                if act:
                    x,y=next(data)
                    v=a.act(x);a.observe(x,v,bool(v==y))
                    cnt+=1
                    feedback=[int(dt.answer[j,i]<.75),int(v==y)]
                    sr+=int(all(feedback))
                    for k in range(2):
                        V[k]=.7*V[k]+.3*feedback[k]
                        E[k]=.9*E[k]+.1*(2*feedback[k]-1)*(.5*N[k]+.5*m[k])
                R=[u*(1-h) for u,h in zip(N,feedback)]
                pc=p3.pressure([p3.Need(residual=f) for f in R],0,0)['pressure']
                D=p3.integrate(D,40*pc,p3.Config().rate if (j+1)%5==0 else 0,timing='end')['end']
                N=[min(1,r+.3) for r in R]
            xx=z['raw']
            assert cnt==xx[0][n,i] and sr==xx[4][n,i] and np.isclose(xx[6][n,i],D/100)
            assert bool(g.evaluate(a,case)==1)==xx[5][n,i]
            assert np.allclose([N,E,V],[xx[j][n,i] for j in (7,8,9)])
    print('Original P3, P4 scalar loop matches',len(range(0,dt.n,13))*2)
if __name__=='__main__':
    dt=Inputs()
    scalar(dt);arraycheck(dt);sensitivity()
