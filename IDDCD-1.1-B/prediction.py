"""Simulated choice forecasting. Replay only known inputs. Never fit internal truth."""
from dataclasses import replace
import numpy as np
from dynamics import Rules, Process, sigmoid

BASE=Rules()
LABELS=('off','trace','stock','replay','lags')


def schedule(seed,n,t,shift=False):
    rng=np.random.default_rng(seed)
    shape=t,n,2
    uniform=lambda: rng.random(shape)
    # Test shift: longer dormant runs, sparse goal-specific success in first half,
    # clustered successes later. No parameter tuning on either test set.
    cue=uniform()*(uniform()>(.68 if shift else .36))
    cue[0]=.8
    if shift:
        cue[8:14]=0.
    zrate=np.full((t,1),.26)
    if shift:
        zrate[:t//2]=.04
        zrate[t//2:]=.65
    return dict(cue=cue,sus=.3+.7*uniform(),reg=uniform(),
                supply=(uniform()<.55)*(1+.5*uniform()),
                ac=uniform(),ae=uniform(),aa=uniform(),
                b=uniform(),v=uniform(),z=(rng.random((t,n))<zrate).astype(float),
                cost=rng.random((t,n)),draw=rng.random((t,n)))


def features(data,rule,lag=False):
    t,n,_=data['cue'].shape
    p=Process(n,rule)
    affect=np.zeros((n,2))
    belief=np.full((n,2),.5)
    out=[]
    past=[]
    for j in range(t):
        a={k:v[j] for k,v in data.items()}
        state=p.start(a['cue'],susceptibility=a['sus'],regulation=a['reg'])
        # Same features and decision family. Only the time-course of effort changes.
        f=[np.ones(n),a['cost'],*state['effort'].T,*affect.T,*belief.T]
        if lag:
            # At equal observation access use additional causal pressure / success traces.
            for rate in (.45,.85,.98):
                h=sum((rate**k)*v for k,v in enumerate(reversed(past))) if past else np.zeros((n,3))
                f.extend(h.T)
                proxy=h[:,:2].sum(axis=1)
                f.extend(((proxy/(1+proxy))[:,None]*a['sus']*(1-a['cue'])*(1-.65*a['reg'])).T)
        out.append(np.column_stack(f))
        # Outcomes enter AFTER the prediction. Exogenous stimuli independent of response.
        record=p.finish(a['supply'],accept_cog=a['ac'],accept_em=a['ae'],
                        accept_act=a['aa'],restraint=a['b'],denial=a['v'],attained=a['z'])
        hit=(a['supply']>=1.).astype(float)
        affect=.88*affect+.12*(2*hit-1)
        belief=.7*belief+.3*hit
        past.append(np.column_stack([record['pressure'],a['z']]))
    return np.array(out)


def matrices(data,rules=BASE):
    return {m:features(data,replace(rules,mode='off' if m=='lags' else m),m=='lags')
            for m in LABELS}


def truth(x):
    return sigmoid(x@np.array([-1.65,-2.2,3.8,2.4,.95,.6,.85,.55]))


def fit(x,y):
    # Logistic ridge with exact Newton updates and backtracking. Fixed penalty.
    x=x.reshape(-1,x.shape[-1])
    y=y.reshape(-1)
    w=np.zeros(x.shape[1])
    pen=np.ones_like(w)*.5
    pen[0]=0
    def objective(b):
        z=x@b
        return np.sum(np.logaddexp(0.,z)-y*z)+.5*np.sum(pen*b*b)
    for _ in range(50):
        p=sigmoid(x@w)
        h=x.T@((p*(1-p))[:,None]*x)+np.diag(pen)
        step=np.linalg.solve(h,x.T@(p-y)+pen*w)
        if np.max(np.abs(step))<1e-8:
            return w
        rate=1.
        old=objective(w)
        while objective(w-rate*step)>old+1e-10:
            rate/=2
            if rate<1e-9:
                return w
        w-=rate*step
    raise RuntimeError('optimizer did not converge')


def loss(y,p):
    p=np.clip(p,1e-12,1-1e-12)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))


def evaluate(n=512,t=32):
    train=schedule(171201,n,t)
    xt=matrices(train)
    rows,contrasts,weights,checks=[],[],[],[]
    models={}
    for world in ('stock','off','trace'):
        y=(train['draw']<truth(xt[world])).astype(float)
        models[world]={m:fit(xt[m],y) for m in xt}
        for m,w in models[world].items():
            weights.append(dict(world=world,model=m,parameters=len(w),coefficients=' '.join('%.10g'%a for a in w)))
    for split,seed,shift in [('fresh',171202,False),('shift',171203,True)]:
        data=schedule(seed,n,t,shift)
        xx=matrices(data)
        for world in models:
            q=truth(xx[world])
            y=(data['draw']<q).astype(float)
            pred={m:sigmoid(x@models[world][m]) for m,x in xx.items()}
            ll={m:loss(y,p).mean(axis=0) for m,p in pred.items()}
            for m,p in pred.items():
                rows.append(dict(split=split,world=world,model=m,episodes=n,rounds=t,
                                logloss=ll[m].mean(),brier=np.mean((y-p)**2),
                                prob_rmse=np.sqrt(np.mean((p-q)**2)),
                                excess_expected_nll=(loss(q,p)-loss(q,q)).mean()))
            # Resample entire independent episodes. Same bootstrap indices for each pair.
            idx=np.random.default_rng(seed+50).integers(n,size=(2000,n))
            for m in ('off','trace','lags','replay'):
                gap=ll[m]-ll['stock']
                low,high=np.quantile(gap[idx].mean(axis=1),[.025,.975])
                contrasts.append(dict(split=split,world=world,comparison=m,
                    other_minus_stock=gap.mean(),lo=low,hi=high))
            diff=np.max(np.abs(pred['replay']-pred['stock']))
            if diff>1e-8:
                raise RuntimeError('history prediction mismatch')
            checks.append(dict(split=split,world=world,decisions=n*t,
                max_feature_gap=np.max(abs(xx['stock']-xx['replay'])),max_fitted_gap=diff))
    return rows,contrasts,weights,checks


def sensitivity():
    # Separate schedule, no fitting. Error if the candidate is used with wrong parameters.
    dat=schedule(171204,256,32,True)
    p0=truth(features(dat,replace(BASE,mode='off')))
    ps=truth(features(dat,BASE))
    pt=truth(features(dat,replace(BASE,mode='trace')))
    rows=[]
    for gain in (.0,.2,.5,.85,1.):
        for release in (.0,.2,.65,1.):
            p=truth(features(dat,replace(BASE,gain=gain,release=release)))
            scores={m:float((loss(p,q)-loss(p,p)).mean()) for m,q in zip(('stock','trace','off'),(ps,pt,p0))}
            rows.append(dict(gain=gain,release=release,**scores,best=min(scores,key=scores.get)))
    return rows


def noisy_attainment(n=512,t=32):
    """What information must an observer actually have? Refit at each error level.
    z is a synthetic label. Flip flags with a common paired uniform draw.
    """
    data=[schedule(171201,n,t),schedule(171202,n,t),schedule(171203,n,t,True)]
    labels=[(a['draw']<truth(features(a,BASE))).astype(float) for a in data]
    errors=[np.random.default_rng(9700+i).random((t,n)) for i in range(3)]
    rows=[]
    for flip in (0.,.05,.10,.20,.30,.50):
        xs=[matrices(dict(d,z=np.where(e<flip,1-d['z'],d['z']))) for d,e in zip(data,errors)]
        scores={}
        for m in ['stock','trace','off','lags']:
            w=fit(xs[0][m],labels[0])
            scores[m]=[loss(y,sigmoid(x[m]@w)).mean(axis=0) for x,y in zip(xs[1:],labels[1:])]
        for j,split in enumerate(['fresh','shift']):
            gap=scores['trace'][j]-scores['stock'][j]
            idx=np.random.default_rng(171252+j).integers(n,size=(2000,n))
            low,high=np.quantile(gap[idx].mean(axis=1),[.025,.975])
            rows.append(dict(split=split,flip=flip,**{m:v[j].mean() for m,v in scores.items()},
                             trace_minus_stock=gap.mean(),lo=low,hi=high))
    return rows
