"""Held-participant evaluation of the four-way choice projection. No private data outputs."""
from __future__ import annotations
import csv, io, json, zipfile, hashlib
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from .state import Feedback, interval
from .switch import two_stage

REV = '6be80b8dc06041c6c064c60f9e159d44caa883c6'
URL = f'https://raw.githubusercontent.com/flowersteam/Humans-monitor-LP/{REV}/data/raw/raw_data.zip'
SHA = 'ad104eabb98831ba695434a97b72fd4b300c928dbeb289641c9b8a2af01cb163'
REG = .00010


def prepare(path):
    binary = Path(path).read_bytes()
    if hashlib.sha256(binary).hexdigest()!=SHA:
        raise ValueError('source checksum mismatch')
    seq, group, bias, tails = [], [], [], []
    ids=set()
    with zipfile.ZipFile(io.BytesIO(binary)) as archive:
        for i,prefix in enumerate(['ig','eg']):
            rec=defaultdict(list)
            with archive.open(prefix+'_main.csv') as stream:
                for r in csv.DictReader(io.TextIOWrapper(stream)):
                    # Do not read the extra files. sid serves only to group observations.
                    if r['stage'] in ('train','free'):
                        rec[r['sid']].append((int(r['trial']),int(r['activity'][1])-1,
                                             int(r['correct']=='True'),r['response'],r['stage']))
            assert not ids.intersection(rec)
            ids.update(rec)
            for series in rec.values():
                series.sort()
                assert [v[0] for v in series]==list(range(1,len(series)+1))
                assert len(series)>=310 and all(v[4]=='train' for v in series[:60])
                assert all(v[4]=='free' for v in series[60:])
                assert sorted(Counter(v[1] for v in series[:60]).values())==[15]*4
                fractions=[]
                for a in range(4):
                    c=Counter(v[3] for v in series if v[1]==a)
                    fractions.append(max(c.values())/sum(c.values()))
                bias.append(np.mean(fractions))
                tails.append(len(series)-310)
                seq.append([row[1:3] for row in series[:310]])
                group.append(i)
    arr=np.array(seq,int)
    g=np.array(group)
    assert arr.shape==(400,310,2) and g.sum()==201
    bias=np.array(bias)
    keep=bias<=bias.mean()+2*bias.std(ddof=1)
    return g,arr[:,:,0],arr[:,:,1],keep,np.array(tails)


def split(g):
    rng=np.random.default_rng(121919)
    part=np.full(len(g),-1)
    for v in (0,1):
        ids=rng.permutation(np.flatnonzero(g==v))
        a,b=round(len(ids)*.6),round(len(ids)*.8)
        part[ids[:a]]=0
        part[ids[a:b]]=1
        part[ids[b:]]=2
    assert (part>=0).all()
    return part


def features(g,choice,right):
    """Causal features. At t, only group and trials through t-1 are known."""
    n,t=choice.shape
    fb=Feedback(n,4)
    for j in range(60):
        fb.update(choice[:,j],right[:,j])
    eye=np.eye(4)
    tile=np.broadcast_to
    last=np.zeros((n,4))
    run=last.copy()
    age=last.copy()
    count=last.copy()
    recent=last.copy()
    prev2=last.copy()
    switch=np.zeros((n,1))
    v=g[:,None]*2-1
    rows=[]
    for j in range(60,t):
        i=j-60
        s=fb.signals()
        stayrate=(i-switch+1)/(i+3)
        base={'A'+str(k+1):tile(eye[k],(n,4)) for k in range(3)}
        base.update(stay=last, length=last*np.log1p(run), recency=recent,
                    count=np.log(count+1), age=np.log1p(age),lag2=prev2,
                    persistence=last*stayrate)
        feed=dict(recent_win=last*(fb.latest-.5), value=fb.value)
        pc={k:s[k] for k in ('competence','progress','variation')}
        dev={k:s[k] for k in ('trace','affect','gap','redirect','disagree','uncertainty')}
        memory=dict(lag_win=fb.latest-.5,fast=fb.fast,slow=fb.slow,trend=abs(fb.fast-fb.slow),
                    short=fb.last[:,:,-4:].mean(2),win_frac=(fb.last[:,:,-3:].min(2)))
        pools={'base':base,'feedback':feed,'degree':pc,'dynamic':dev,'history':memory}
        columns={}
        for prefix,fields in pools.items():
            for key,values in fields.items():
                columns[prefix+'/'+key]=values
                columns[prefix+'/'+key+'_group']=values*v
        rows.append(np.stack(list(columns.values()),axis=2))
        a=eye[choice[:,j]]
        if i: switch+=1-(a*last).sum(1,keepdims=True)
        age=(age+1)*(1-a)
        count+=a
        recent=.80*recent+.2*a
        run=(run+1)*a
        prev2,last=last,a
        fb.update(choice[:,j],right[:,j])
    return np.stack(rows,axis=1), list(columns)


MODELS={'habit':['base'],'reward':['base','feedback'],
        'progress':['base','feedback','degree'],
        'dynamic':['base','feedback','degree','dynamic'],
        'history':['base','feedback','degree','history'],
        'combined':['base','feedback','degree','history','dynamic']}


def fit_predict(x,y,train,test,reg=REG):
    # Center across actions to remove terms common to all alternatives.
    x=x-x.mean(2,keepdims=True)
    tr=x[train].reshape(-1,4,x.shape[-1])
    te=x[test].reshape(-1,4,x.shape[-1])
    scale=np.maximum(np.sqrt((tr*tr).mean(axis=(0,1))),.02)
    tr=np.ascontiguousarray(tr/scale).reshape(-1,len(scale))
    labels=y[train].ravel()
    cursor=np.arange(len(labels))
    def fun(w):
        logits=(tr@w).reshape(-1,4)
        lse=logsumexp(logits,axis=1)
        nll=(lse-logits[cursor,labels]).mean()+.5*reg*(w@w)
        err=np.exp(logits-lse[:,None])
        err[cursor,labels]-=1
        return nll,tr.T@err.ravel()/len(labels)+reg*w
    opt=minimize(fun,np.zeros(len(scale)),jac=True,method='L-BFGS-B',
                 options={'gtol':3e-7,'ftol':1e-11,'maxiter':600})
    if not opt.success:
        raise RuntimeError(opt.message)
    w=opt.x/scale
    logit=te@w
    lp=logit-logsumexp(logit,axis=-1,keepdims=True)
    return lp.reshape(int(test.sum()),-1,4),w,opt.nit


def evaluate(lp,y):
    p=np.exp(lp)
    loss=-np.take_along_axis(lp,y[:,:,None],axis=-1)[:,:,0]
    brier=((np.eye(4)[y]-p)**2).sum(2)
    hit=(p.argmax(2)==y).astype(float)
    tie=p==p.max(2,keepdims=True)
    hit=(tie*np.eye(4)[y]).sum(2)/tie.sum(2)
    switch=y[:,1:]!=y[:,:-1]
    p_leave=1-np.take_along_axis(p[:,1:,:],y[:,:-1,None],axis=-1)[:,:,0]
    dest_nll=loss[:,1:][switch]+np.log(p_leave[switch])
    change_nll=np.where(switch,-np.log(p_leave),-np.log1p(-p_leave))
    return np.stack((loss.mean(1),hit.mean(1),brier.mean(1)),1),dict(
         change_nll=float(change_nll.mean()),dest_nll=float(dest_nll.mean()),switch_nll=float(loss[:,1:][switch].mean()),switch_rows=int(switch.sum()),
         repeat_nll=float(loss[:,1:][~switch].mean()))


def analyze(path,out,dev=False):
    g,c,b,keep,tails=prepare(path)
    part=split(g)
    y=c[:,60:]
    x,names=features(g,c,b)
    out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    rep={'hash':SHA,'source':URL,'extra_rows':int(tails.sum()),'extra_people':int((tails>0).sum()),
         'groups':[int(sum(g==k)) for k in (0,1)],'bias_keep':[int(sum(keep&(g==k))) for k in (0,1)],
         'splits':[[int(sum((g==k)&(part==p))) for k in (0,1)] for p in (0,1,2)],
         'conditions':{}}
    stages=[('validation',part==0,part==1)]
    if not dev:
        stages+=[('test',part<2,part==2),('sensitivity',(part<2)&keep,(part==2)&keep)]
    for kind,train,test in stages:
        metrics,stats,coef={},{},{}
        labels=y[test]
        for name in ['uniform','repeat']+list(MODELS)+['dual','dual_dynamic','dual_history']:
            if name=='uniform':
                lp=np.full((*labels.shape,4),-np.log(4.))
                nit=0
            elif name=='repeat':
                a=np.mean(np.diff(y[train],axis=1)!=0)
                lp=np.full((*labels.shape,4),-np.log(4.))
                lp[:,1:]=np.where(np.eye(4)[labels[:,:-1]],np.log1p(-a),np.log(a/3))
                nit=0
                coef[name]={'p_switch':float(a)}
            elif name in ('dual','dual_dynamic','dual_history'):
                lp,coef[name],nit=two_stage(x,names,y,g,train,test,extra=name.split('_')[-1] if '_' in name else False)
            else:
                index=[i for i,n in enumerate(names) if n.split('/')[0] in MODELS[name]]
                lp,w,nit=fit_predict(x[:,:,:,index],y,train,test)
                coef[name]={names[i]:float(v) for i,v in zip(index,w)}
            np.testing.assert_allclose(np.exp(lp).sum(-1),1.,atol=1.e-10)
            metric,aux=evaluate(lp,labels)
            metrics[name]=metric
            stats[name]={**dict(zip(('nll','accuracy','brier'),map(float,metric.mean(0)))),
                         **aux,'iterations':int(nit)}
        comparisons={}
        for name,base in [('dynamic','progress'),('progress','reward'),('reward','habit'),
                          ('history','progress'),('combined','history'),('dynamic','habit'),
                          ('dynamic','history'),('combined','progress'),('dual','progress'),('dual_dynamic','dual'),('habit','repeat'),('dual','repeat'),('dual_dynamic','progress'),('dual_dynamic','repeat'),('dual_dynamic','dual_history'),('dual_history','dual')]:
            diff=metrics[name][:,0]-metrics[base][:,0]
            comparisons[name+'-'+base]={**interval(diff,g[test]),'wins':int((diff<0).sum()),
                'IG':float(diff[g[test]==0].mean()),'EG':float(diff[g[test]==1].mean())}
        rep['conditions'][kind]=dict(ntrain=int(train.sum()),ntest=int(test.sum()),
                                      scores=stats,contrasts=comparisons)
        print(kind,train.sum(),test.sum(),[(k,round(v['nll'],6)) for k,v in stats.items()],flush=True)
        print('primary',comparisons['dynamic-progress'],flush=True)
        if kind=='test':
            (out/'choice_weights.json').write_text(json.dumps(coef,indent=2)+'\n')
            with (out/'paired_losses.csv').open('w',newline='') as f:
                wr=csv.writer(f)
                wr.writerow(['stratum',*metrics])
                # Unlink files from the original ordering. Never output identifiers.
                for i in np.random.default_rng(514).permutation(test.sum()):
                    wr.writerow([('IG','EG')[g[test][i]],*[float(m[i,0]) for m in metrics.values()]])
    path=out/('development.json' if dev else 'human.json')
    path.write_text(json.dumps(rep,indent=2,allow_nan=False)+'\n')
    return rep
