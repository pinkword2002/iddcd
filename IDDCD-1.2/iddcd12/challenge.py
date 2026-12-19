"""Post-hoc check: is the proposed effect distinguishable from practice count?"""
import csv,json
from pathlib import Path
import numpy as np
from .empirical import prepare,features,evaluate
from .switch import two_stage
from .state import interval

def restricted(X,names,y,kind):
    # All versions slot two optional columns into the frozen design prior to fitting.
    # No extra parameters in count vs uncertainty comparisons.
    a=np.eye(4)[y]
    exposure=15+np.cumsum(a,axis=1)-a
    val=X[:,:,:,names.index('feedback/value')]
    uncertainty=X[:,:,:,names.index('dynamic/uncertainty')].copy()
    count=3/(exposure+3)
    conf=2*np.sqrt(val*(1-val))
    np.testing.assert_allclose(uncertainty,count*conf,rtol=1.e-9,atol=1.e-11)
    vals={'count':(count,),'confidence':(conf,),'uncertainty':(uncertainty,),
          'both':(count,conf),'joint':(count,conf,uncertainty),
          'flex_count':(count,count**2,np.log(exposure)),
          'flex_count_plus':(count,count**2,np.log(exposure),uncertainty)}
    group=X[:,:,:,names.index('base/A1_group')][:,:,0,None].copy()
    for j,key in enumerate(('trace','affect','gap','redirect','disagree','uncertainty')):
        v=vals[kind][j] if j<len(vals[kind]) else 0
        X[:,:,:,names.index('dynamic/'+key)]=v
        X[:,:,:,names.index('dynamic/'+key+'_group')]=v*group


def run_challenge(raw,out):
    dst=Path(out)
    g,c,b,_,_=prepare(raw)
    x,names=features(g,c,b)
    y=c[:,60:]
    rng=np.random.default_rng(128751)
    fold=np.empty(len(g),int)
    for k in range(2):
        ix=rng.permutation(np.nonzero(g==k)[0])
        fold[ix]=np.arange(len(ix))%5
    results={}
    cols=[i for i,v in enumerate(names) if v.startswith('dynamic/')]
    original=x[:,:,:,cols].copy()
    for kind in ['count','confidence','uncertainty','both','joint','flex_count','flex_count_plus','dynamic','dual']:
        x[:,:,:,cols]=original
        if kind not in ('dynamic','dual'):restricted(x,names,y,kind)
        allmetrics=np.zeros((len(g),3))
        for k in range(5):
            te=fold==k
            lp,coef,_=two_stage(x,names,y,g,~te,te,extra=False if kind=='dual' else 'dynamic')
            allmetrics[te]=evaluate(lp,y[te])[0]
        results[kind]=allmetrics
        print(kind,allmetrics.mean(0),flush=True)
    summ={}
    for key,v in results.items():
        tab={b:interval(v[:,0]-results[b][:,0],g) for b in ('dual','count','dynamic','flex_count')}
        summ[key]=dict(nll=float(v[:,0].mean()),by_fold=[float(v[fold==k,0].mean()) for k in range(5)],versus=tab)
    (dst/'challenge.json').write_text(json.dumps(summ,indent=2)+'\n')
    return summ
