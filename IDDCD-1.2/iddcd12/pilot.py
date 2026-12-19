"""Offline voluntarily initiated card task. No remote collection."""
from pathlib import Path
import math,json
from collections import Counter
import numpy as np
from scipy.optimize import minimize
from .state import interval

TAG='IDDCD-START-01'
DECISIONS=('skip','reveal','cancel','stop_after_start')
STOPS=('stop_before_offer','stop_at_offer','stop_after_start')
INFO={50:0.,75:1+.75*math.log2(.75)+.25*math.log2(.25),100:1.}

def deck(seed):
    if type(seed)!=int or not 0<=seed<2**32:raise ValueError('seed')
    def draw():
        nonlocal seed
        seed=(1664525*seed+1013904223)%2**32
        return seed/2**32
    result=[]
    for _ in range(3):
        block=[(p,c) for p in (50,75,100) for c in (1,2,4)]
        for i in range(8,0,-1):
            j=int(draw()*(i+1))
            block[i],block[j]=block[j],block[i]
        for p,c in block:
            hidden=int(draw()<.5)
            cue=hidden if draw()<p/100 else 1-hidden
            result.append(dict(prob=p,cost=c,cue=cue,side=int(draw()<.5)))
    return result

def validate(session):
    def insist(ok):
        if not ok:raise ValueError('inconsistent card session')
    insist(isinstance(session,dict) and set(session)=={'protocol','seed','ending','records'})
    insist(session['protocol']==TAG and session['ending'] in ('complete','early'))
    cards=deck(session['seed'])
    seq=session['records']
    insist(isinstance(seq,list) and 1<=len(seq)<=27)
    for i,r in enumerate(seq):
        insist(isinstance(r,dict) and set(r)=={'round','prob','cost','side','rating','taps','action'})
        insist(all(type(r[k])==int for k in ('round','prob','cost','side','taps')))
        insist(r['round']==i+1 and all(r[k]==cards[i][k] for k in ('prob','cost','side')))
        a=r['action']
        insist(a in DECISIONS+STOPS)
        insist((a=='stop_before_offer' and r['rating'] is None) or
                (type(r['rating'])==int and 0<=r['rating']<=10))
        if a in STOPS:insist(i==len(seq)-1)
        if a=='reveal':insist(r['taps']==r['cost'])
        elif a in ('cancel','stop_after_start'):insist(0<r['taps']<r['cost'])
        else:insist(r['taps']==0)
    insist((session['ending']=='complete')==(len(seq)==27 and seq[-1]['action'] not in STOPS))
    return session

def simulate(size=180,seed=122019):
    """Software check with a known mixed rule, missingness and interrupted attempts."""
    rng=np.random.default_rng(seed)
    sessions=[]
    for i in range(size):
        s=int(rng.integers(2**32))
        rows=[]
        for t,card in enumerate(deck(s),1):
            p,c=card['prob'],card['cost']
            rating=int(rng.integers(11))
            n=rating/10
            v=.04+.32*n+.40*INFO[p]*(.5+.5*n)
            taps=0
            if rng.random()<.006:
                action='stop_at_offer'
            elif rng.random()>=.03+.97*v/(v+.15*c):action='skip'
            elif c>1 and rng.random()<.10:
                action='stop_after_start' if rng.random()<.1 else 'cancel'
                taps=int(rng.integers(1,c))
            else:
                action='reveal'
                taps=c
            rows.append(dict(round=t,prob=p,cost=c,side=card['side'],rating=rating,taps=taps,action=action))
            if action in STOPS:break
        sessions.append(dict(protocol=TAG,seed=s,ending='early' if action in STOPS else 'complete',records=rows))
    return sessions


def design(n,u,kind):
    columns=[np.ones_like(n),n]
    if kind=='via':columns.append(n*u)
    elif kind=='mixed':columns.append((.5+.5*n)*u)
    elif kind=='hidden_via':columns.append(((1+n)/2)*u)
    elif kind=='direct':columns.append(u)
    elif kind!='base':raise ValueError('unknown model')
    return np.stack(columns,axis=1)


def fit(x,cost,y,sid,train,lapse):
    counts=np.bincount(sid)
    w=train[sid].astype(float)/counts[sid]/train.sum()
    def loss(b):
        v=x@b
        p=lapse+(1-lapse)*v/(v+cost)
        gradient=(p-y)/(p*(1-p))*(1-lapse)*cost/(v+cost)**2
        l=-y*np.log(p)-(1-y)*np.log1p(-p)
        return l,gradient
    def objective(b):
        l,g=loss(b)
        return w@l,x.T@(w*g)
    best=None
    for start in (.05,.40):
        res=minimize(objective,np.full(x.shape[1],start),jac=True,
                   bounds=[(1e-6,2.)]+[(0.,2.)]*(x.shape[1]-1),method='L-BFGS-B')
        if res.success and (best is None or res.fun<best.fun):best=res
    if best is None:raise RuntimeError('failed fit')
    l,_=loss(best.x)
    return best.x,(np.bincount(sid,weights=l)/counts)[~train]


def analyze(sessions):
    if not sessions:raise ValueError('no session data')
    for s in sessions:validate(s)
    if len(set(s['seed'] for s in sessions))!=len(sessions):raise ValueError('duplicate seeds')
    sessions=sorted(sessions,key=lambda s:s['seed'])
    actions=Counter(r['action'] for s in sessions for r in s['records'])
    groups=[[r for r in s['records'] if r['action'] in DECISIONS] for s in sessions]
    groups=[g for g in groups if g]
    seq=[r for g in groups for r in g]
    def group(rows):
        return dict(decisions=len(rows),initiated=sum(r['taps']>0 for r in rows),
                    revealed=sum(r['action']=='reveal' for r in rows))
    summary=dict(protocol=TAG,sessions=len(sessions),usable=len(groups),
            early=sum(s['ending']=='early' for s in sessions),actions=dict(actions),
            total=group(seq),cells=[dict(prob=p,cost=c,**group([r for r in seq if r['prob']==p and r['cost']==c]))
            for p in INFO for c in (1,2,4)],
            order=[dict(block=j+1,**group([r for r in seq if (r['round']-1)//9==j])) for j in range(3)],
            side=[dict(side=j,**group([r for r in seq if r['side']==j])) for j in range(2)])
    if len(groups)<12:
        summary['status']='descriptive only, too few sessions for software split'
        return summary
    train=np.zeros(len(groups),bool)
    train[np.random.default_rng(20261219).permutation(len(groups))[:round(len(groups)*2/3)]]=True
    summary.update(training=int(train.sum()),testing=int((~train).sum()))
    sid=np.repeat(np.arange(len(groups)),list(map(len,groups)))
    y=np.array([r['taps']>0 for r in seq],float)
    n=np.array([r['rating']/10 for r in seq])
    u=np.array([INFO[r['prob']] for r in seq])
    cost=np.array([r['cost']*.15 for r in seq])
    x=np.stack([np.ones_like(n),n,u,u*n],axis=1)
    if any(np.linalg.matrix_rank(x[m])<4 or len(set(y[m]))<2 for m in [train[sid],~train[sid]]):
        summary['status']='descriptive only, no response variation or deficient design rank'
        return summary
    summary.update(status='exploratory prediction only',models={})
    for lapse in (0.,.03,.10):
        losses={};scores={}
        for kind in ('base','via','mixed','direct','hidden_via'):
            b,ls=fit(design(n,u,kind),cost,y,sid,train,lapse)
            scores[kind]=dict(coef=list(map(float,b)),nll=float(ls.mean()))
            losses[kind]=ls
        np.testing.assert_array_equal(losses['mixed'],losses['hidden_via'])
        summary['models'][str(lapse)]=dict(scores=scores,
            contrasts={a+'-'+b:interval(losses[a]-losses[b])
                       for a,b in [('mixed','via'),('direct','via'),('via','base'),('mixed','hidden_via')]})
    return summary


def run(source,out):
    if source is None:
        sessions=simulate()
    else:
        paths=sorted(source.glob('iddcd-start-*.json')) if source.is_dir() else [source]
        sessions=[]
        for p in paths:
            if p.stat().st_size>100000:raise ValueError('unexpected file size')
            sessions.append(json.loads(p.read_text(encoding='utf-8')))
    data=analyze(sessions)
    data['source']='SYNTHETIC SOFTWARE TEST' if source is None else 'local trial session(s), provenance unverified'
    with (Path(out)/'summary.json').open('x',encoding='utf-8') as f:
        json.dump(data,f,indent=2,allow_nan=False)
        f.write('\n')
    print(data['source'],data['status'],data['total'])
