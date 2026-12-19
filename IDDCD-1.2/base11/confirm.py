"""Fresh sequence audit of candidates picked after viewing the original experiment.
No re-training, tuning or selection on the new cohorts."""
import numpy as np
from iddcd.engine import prime
from learner import Policy, Student
from study import DEST, BONUS, course, save, simulate
from world import World
from structures import Catalog, Search, lesson, challenge, subset, test_accuracy
from recall import Guard

def paired(seed,n):
    d=course(seed,n,assessment=True)
    rng=np.random.default_rng(seed+3000)
    seq=np.argsort(rng.random((n,12)),axis=1)<9
    d['warm']=np.array([prime(s) for row in seq for s in (row,~row)])
    for k in ('rate','reply','draw'):d[k]=np.repeat(d[k],2,axis=1)
    d['case']=np.repeat(d['case'],2)
    return d

def run(w,prior):
    controls={}
    d=course(720,480)
    target=simulate(d,Policy('direct',BONUS),w,prior)['attempts'].mean()
    for how in ('flat','count'):
        lo,hi=0.,BONUS
        for _ in range(14):
            mid=(lo+hi)/2
            val=simulate(d,Policy('direct',mid,incentive=how),w,prior)['attempts'].mean()
            if val<target:lo=mid
            else:hi=mid
        controls[how]=(lo+hi)/2
    models={'base':Policy(),'explore':Policy('delta',BONUS),'direct':Policy('direct'),
         'direct_plus':Policy('direct',BONUS),'latent_plus':Policy('latent',BONUS),
         'combined':Policy('meta',BONUS),'uniform_plus':Policy('uniform',BONUS),
         'beta_plus':Policy('beta',BONUS),**{k:Policy('direct',v,incentive=k) for k,v in controls.items()}}
    rows=[]
    for seed in range(910,922):
        d=paired(seed,256)
        for setting in ('stable','mixed','no_z'):
            data={**d,'rate':d['rate'] if setting=='mixed' else np.full_like(d['rate'],.75)}
            for name,policy in models.items():
                res=simulate(data,policy,w,prior,designated=setting!='no_z')
                rows.append(dict(seed=seed,setting=setting,name=name,bonus=policy.bonus,rate=res['passed'].mean(),
                        a=res['passed'][::2].mean(),b=res['passed'][1::2].mean(),
                        tries=res['attempts'].mean(),n=len(res['attempts'])))
    save('fresh_batches',rows)
    blocks=np.random.default_rng(882377).integers(0,12,(5000,12))
    out=[]
    for setting in ('stable','mixed','no_z'):
        def vec(key,field='rate'):
            return np.array([r[field] for r in rows if r['setting']==setting and r['name']==key])
        for name in models:
            v=vec(name);delta=v-vec('base')
            low,high=np.quantile(delta[blocks].mean(1),[.025,.975])
            out.append(dict(setting=setting,name=name,rate=v.mean(),tries=vec(name,'tries').mean(),
                     diff_vs_base=delta.mean(),low=low,high=high,win_batches=int((delta>0).sum()),
                     a=vec(name,'a').mean(),b=vec(name,'b').mean()))
    save('fresh_summary',out)

def joint(w,prior,n=768):
    # All four mechanisms participate in real decisions, with the same initial conditions.
    rng=np.random.default_rng(815310)
    key,sign=challenge(rng,n,2)
    b,bs=challenge(rng,n,3)
    records=[]
    for method,policy in [('base',Policy()),('direct_plus',Policy('direct',BONUS)),('combined',Policy('meta',BONUS))]:
        st=Student(np.tile([.5,0.],(n,1)),policy,w,prior)
        m=Search(n);bank=Catalog()
        ta=lesson(st,m,key,sign,8902)
        bank.remember('A',m)
        m2=Search(n)
        tb=lesson(st,m2,b,bs,8903)
        for how in ('reset','rigid','guard'):
            for condition,polarity in [('same',sign),('reversed',-sign)]:
                cp=subset(st,np.ones(n,bool))
                model=Search(n)
                if how=='rigid':bank.restore('A',model)
                if how=='guard':model=Guard(n,bank,'A')
                start=test_accuracy(model,key,polarity)
                attempts=lesson(cp,model,key,polarity,8904,rounds=8)
                end=test_accuracy(model,key,polarity)
                records.append(dict(decision=method,memory=how,condition=condition,n=n,first=ta.mean(),second=tb.mean(),
                     b_accuracy=test_accuracy(m2,b,bs).mean(),before=start.mean(),return_attempts=attempts.mean(),
                     after=end.mean(),no_attempt=int((attempts==0).sum())))
    save('joint',records)

if __name__=='__main__':
    w=World.load(DEST/'world.npz')
    prior=np.loadtxt(DEST/'prior.csv',delimiter=',',skiprows=1)
    joint(w,prior)
    run(w,prior)
