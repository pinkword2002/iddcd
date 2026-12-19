"""Exploratory robustness only. Reuses all 400 people including the initial holdout."""
from pathlib import Path
import numpy as np
import csv,json
from .empirical import prepare,features,MODELS,fit_predict,evaluate
from .switch import two_stage
from .state import interval

def evaluate_folds(archive,out):
    out=Path(out)
    g,c,b,_,_=prepare(archive)
    X,names=features(g,c,b)
    y=c[:,60:]
    rng=np.random.default_rng(128751)
    fold=np.empty(len(g),int)
    for k in range(2):
        ix=rng.permutation(np.nonzero(g==k)[0])
        fold[ix]=np.arange(len(ix))%5
    variants=['progress','dynamic','dual','dual_history','dual_dynamic','dual_no_trace','dual_no_gap',
              'dual_no_affect','dual_no_novelty','dual_placebo']
    scores={name:np.zeros((len(g),3)) for name in variants}
    rows=[]
    # Only for a negative control. A donor supplies a simultaneous, lag-only
    # dynamic feature series. No donor crosses a fit/evaluation boundary.
    donor=np.arange(len(g))
    for k in range(5):
        for j in range(2):
            ix=rng.permutation(np.flatnonzero((fold==k)&(g==j)))
            donor[ix]=np.roll(ix,1)
    assert np.all(fold[donor]==fold) and not any(donor==np.arange(len(g)))
    for k in range(5):
        te=fold==k
        for name in variants:
            if name in MODELS:
                cols=[i for i,n in enumerate(names) if n.split('/')[0] in MODELS[name]]
                lp,_,_=fit_predict(X[:,:,:,cols],y,~te,te)
            else:
                extra=False if name=='dual' else ('history' if name=='dual_history' else 'dynamic')
                remove={'dual_no_trace':['trace','redirect'],'dual_no_gap':['gap'],
                        'dual_no_affect':['affect','disagree'],'dual_no_novelty':['uncertainty']}
                cols=[i for i,v in enumerate(names) if v.startswith('dynamic/') and
                      (name=='dual_placebo' or v.split('/')[1].split('_')[0] in remove.get(name,()))]
                backup=X[:,:,:,cols].copy()
                if cols:X[:,:,:,cols]=backup[donor] if name=='dual_placebo' else 0
                lp,_,_=two_stage(X,names,y,g,~te,te,extra=extra)
                if cols:X[:,:,:,cols]=backup
            a,aux=evaluate(lp,y[te])
            scores[name][te]=a
            rows.append(dict(fold=k,model=name,n=int(te.sum()),nll=a[:,0].mean(),**aux))
        print('fold',k,'done',flush=True)
    summ={}
    for name in variants:
        bname='progress' if name in ('progress','dynamic') else 'dual'
        v=scores[name][:,0];d=v-scores[bname][:,0]
        summ[name]=dict(nll=float(v.mean()),relative_to=bname,delta=interval(d,g),
                         delta_by_fold=[float(d[fold==k].mean()) for k in range(5)],
                         accuracy=float(scores[name][:,1].mean()),brier=float(scores[name][:,2].mean()))
        if name.startswith('dual'):
            summ[name]['minus_dual_dynamic']=interval(v-scores['dual_dynamic'][:,0],g)
    (out/'folds.json').write_text(json.dumps(summ,indent=2)+'\n')
    with (out/'folds.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys());writer.writeheader();writer.writerows(rows)
    return summ
