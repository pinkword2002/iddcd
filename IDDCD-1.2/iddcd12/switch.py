"""Two decisions: leave current activity, then select among the others."""
from __future__ import annotations
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp,expit


def hazard_features(X,names,y,g,extra):
    prev=y[:,:-1]
    ge=g[:,None]*2-1
    n,t=prev.shape
    time=np.broadcast_to((np.arange(t)+1)/t,(n,t))
    subgroup=np.broadcast_to(ge,(n,t))
    mats={'intercept':np.ones_like(time),'group':subgroup,'time':time,'time2':time*time}
    changes=np.column_stack([np.zeros(n),np.cumsum(np.diff(prev,axis=1)!=0,axis=1)])
    mats['switch']=np.log((changes+.5)/(time*t+10))
    mats['never_changed']=(changes==0).astype(float)
    def get(key):
        return np.take_along_axis(X[:,1:,:,names.index(key)],prev[:,:,None],axis=-1)[:,:,0]
    for key in ['base/length','base/A1','base/A2','base/A3','feedback/recent_win',
                'feedback/value','degree/competence','degree/progress','degree/variation']:
        mats[key]=get(key)
    mats['length2']=mats['base/length']**2
    mats['round10']=((np.rint(np.expm1(mats['base/length']))%10)==0).astype(float)
    if extra=='history':
        for key in ['history/lag_win','history/fast','history/slow','history/trend',
                    'history/short','history/win_frac']:
            mats[key]=get(key)
    elif extra:
        for key in ['dynamic/trace','dynamic/affect','dynamic/gap','dynamic/redirect',
                    'dynamic/disagree','dynamic/uncertainty']:
            mats[key]=get(key)
    return np.stack(list(mats.values()),axis=-1),list(mats)


def fit(x,y,train,test,reg,mask):
    """Integer y. mask marks unavailable actions. L2 on scaled features."""
    z=x[train]
    sc=np.maximum(np.sqrt((z*z).mean(axis=(0,1))),.02)
    width=len(sc)
    z=np.ascontiguousarray(z/sc).reshape(-1,width)
    labels=y[train]
    ar=np.arange(len(labels))
    def fun(w):
        logits=(z@w).reshape(-1,4)
        logits[mask[train]]=-np.inf
        lse=logsumexp(logits,axis=1)
        nll=(lse-logits[ar,labels]).mean()+.5*reg*(w@w)
        err=np.exp(logits-lse[:,None])
        err[ar,labels]-=1
        return nll,z.T@err.ravel()/len(labels)+reg*w
    opt=minimize(fun,np.zeros(width),jac=True,method='L-BFGS-B',
                 options={'gtol':3e-7,'ftol':1e-11,'maxiter':600})
    if not opt.success:
        raise RuntimeError(opt.message)
    w=opt.x/sc
    return w,opt.nit


def two_stage(X,names,y,g,train,test,extra=False):
    a,keys=hazard_features(X,names,y,g,extra)
    switch=np.diff(y,axis=1)!=0
    z=a[train].reshape(-1,len(keys))
    target=switch[train].ravel()
    sc=np.maximum(np.sqrt((z*z).mean(0)),.02)
    z=np.ascontiguousarray(z/sc)
    def fun(w):
        logits=z@w
        penalty=w.copy()
        penalty[0]=0
        return (np.logaddexp(logits,0)-target*logits).mean()+5e-5*(penalty@w), (np.asarray(z.T@(expit(logits)-target)/len(target))+1e-4*penalty)
    opt=minimize(fun,np.zeros(len(keys)),jac=True,method='L-BFGS-B',
                 options={'gtol':3e-7,'ftol':1e-11,'maxiter':600})
    if not opt.success:
        raise RuntimeError(opt.message)
    wh=opt.x/sc
    decision=np.column_stack([np.ones(len(y),bool),switch])
    prev=np.concatenate([np.zeros((len(y),1,4),bool),np.eye(4,dtype=bool)[y[:,:-1]]],1)
    cols=[i for i,v in enumerate(names) if v.split('/')[0] in
          ('base','feedback','degree')+ ((extra,) if extra else ())]
    row,step=np.nonzero(decision)
    trainrows=train[row]
    w,nit=fit(X[row,step][:,:,cols],y[row,step],trainrows,~trainrows,.003,prev[row,step])
    dest=X[test][:,:,:,cols]@w
    dest[prev[test]]=-np.inf
    lp=dest-logsumexp(dest,axis=2,keepdims=True)
    l=a[test]@wh
    lp[:,1:,:]=np.where(prev[test,1:],-np.logaddexp(0,l[:,:,None]),
                       lp[:,1:,:]-np.logaddexp(0,-l[:,:,None]))
    coef={'leave':dict(zip(keys,map(float,wh))),'select':{names[i]:float(v) for i,v in zip(cols,w)}}
    return lp,coef,int(opt.nit+nit)
