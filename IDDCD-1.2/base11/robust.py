"""Follow-up using fresh schedules after observing sensitivity to z.
Both predictors use the same calibration set. Only the inputs differ."""
import numpy as np
from confirm import paired
from study import DEST, BONUS, course, save, simulate
from learner import Policy
from world import World

def run(w,prior):
    d=course(720,480)
    target=simulate(d,Policy('history',BONUS),w,prior)['attempts'].mean()
    lo,hi=0.,BONUS
    for _ in range(14):
        mid=(lo+hi)/2
        if simulate(d,Policy('history',mid,incentive='count'),w,prior)['attempts'].mean()<target:lo=mid
        else:hi=mid
    simple=(lo+hi)/2
    configs={'base':Policy(),'direct_plus':Policy('direct',BONUS),'latent_plus':Policy('latent',BONUS),
      'combined':Policy('meta',BONUS),'beta_plus':Policy('beta',BONUS),'explore':Policy('delta',BONUS),
      'history':Policy('history'),'history_plus':Policy('history',BONUS),
      'history_count':Policy('history',simple,incentive='count')}
    rows=[]
    for seed in range(970,982):
        d=paired(seed,256)
        for setting in ('stable','mixed','no_z'):
            data={**d,'rate':d['rate'] if setting=='mixed' else np.full_like(d['rate'],.75)}
            for name,policy in configs.items():
                res=simulate(data,policy,w,prior,designated=setting!='no_z')
                rows.append(dict(seed=seed,setting=setting,name=name,bonus=policy.bonus,rate=res['passed'].mean(),
                        a=res['passed'][::2].mean(),b=res['passed'][1::2].mean(),
                        tries=res['attempts'].mean(),n=len(res['attempts'])))
    save('robust_batches',rows)
    blocks=np.random.default_rng(9986).integers(0,12,(5000,12))
    out=[]
    for setting in ('stable','mixed','no_z'):
        def vec(key,field='rate'):
            return np.array([r[field] for r in rows if r['setting']==setting and r['name']==key])
        for name in configs:
            v=vec(name);delta=v-vec('base')
            low,high=np.quantile(delta[blocks].mean(1),[.025,.975])
            out.append(dict(setting=setting,name=name,rate=v.mean(),tries=vec(name,'tries').mean(),
                     diff_vs_base=delta.mean(),low=low,high=high,win_batches=int((delta>0).sum()),
                     a=vec(name,'a').mean(),b=vec(name,'b').mean()))
    save('robust_summary',out)

if __name__=='__main__':run(World.load(DEST/'world.npz'),np.loadtxt(DEST/'prior.csv',delimiter=',',skiprows=1))
