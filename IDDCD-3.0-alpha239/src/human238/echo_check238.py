"""Independent array-based reconstruction for the public Feng supplement."""
from argparse import ArgumentParser
from hashlib import sha256
import gzip
import json
from pathlib import Path

import numpy as np
from scipy.special import expit
from scipy.stats import binom


BASE=Path(__file__).resolve().parent


def require(ok,what):
    if not ok:
        raise ValueError(what)


def close(a,b,label,tol=1e-10):
    require(np.max(np.abs(np.asarray(a)-np.asarray(b)))<tol,label)


def features(obs):
    forced=obs[:,:,7:11]==1
    scores=obs[:,:,3:7]
    freq=forced.sum(axis=2)
    left=(scores*forced).sum(axis=2)/freq
    right=(scores*~forced).sum(axis=2)/(4-freq)
    u=2-freq
    v=np.tanh((left-right)/20)
    a=np.where(forced[:,:,-1],1.,-1.)
    h=np.where(obs[:,:,2]==10,1.,-1.)
    x=np.stack([np.ones_like(v),v,u,a,v*u*u,v**3,v*u,u**2],axis=2)
    return np.concatenate([x,x*h[:,:,None]],axis=2),freq,left-right


def learner(x,hist,y,params):
    scalar=x@params[1]
    x0=x[:,:8]@params[0]
    first=np.array([key not in hist[:i] for i,key in enumerate(hist)])
    keys=np.flatnonzero(first)
    rep=np.flatnonzero(~first)
    require(len(keys)==len(rep)==160,"paired histories")
    old=np.array([hist.index(hist[r]) for r in rep])
    require(set(old)==set(keys),"all keys repeat exactly twice")
    # Reconstruct the online offset algebraically from past innovations.
    innovations=[]
    phat=[]
    nearest=[]
    for t in range(len(hist)):
        if innovations:
            decay=np.power(.995,np.arange(len(innovations)-1,-1,-1))
            shift=.03*((np.array(innovations)*decay)@(x[keys[:len(decay)]]@x[t]))
        else:
            shift=0.
        pred=expit(scalar[t]+shift)
        phat.append(pred)
        if first[t]:
            innovations.append(y[t]-pred)
            continue
        dist=np.round(np.abs(x[t,1]-x[:,1]),12)
        use=keys[(keys<t)&(x[keys,8]==x[t,8])&(x[keys,2]==x[t,2])]
        candidates=[j for j in use if hist[j]!=hist[t]]
        nearest.append(y[min(candidates,key=lambda j:(dist[j],-j))] if candidates else pred)
    p=np.array(phat)[rep]
    exact=y[old]
    w=np.array([0.,.05,.2,.5])
    loss={}
    for label,prior in zip(("old","near"),(exact,np.array(nearest))):
        probs=p[:,None]*(1-w)+prior[:,None]*w
        ell=-np.log(np.where(y[rep,None]>0,probs,1-probs))
        cumulative=ell.cumsum(axis=0)
        shift=cumulative.min(axis=1)
        total=shift-np.log(np.exp(-cumulative+shift[:,None]).mean(axis=1))
        loss[label+"_mix"]=(rep,np.diff(np.r_[0.,total]))
        loss[label+"20"]=(rep,ell[:,2])
        loss["personal"]=(rep,ell[:,0])
    for tag,prob in (("ignore",expit(x0)),("use",expit(scalar)),("personal_first",np.array(phat))):
        loss[tag]=(keys,-np.log(np.where(y[keys]>0,prob[keys],1-prob[keys])))
    return first,loss


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("projection",type=Path)
    a=p.parse_args()
    lock=json.loads((BASE/"echo_lock238.json").read_bytes())
    require(sha256(a.projection.read_bytes()).hexdigest()==lock["projected_sha256"],"input")
    for name,value in lock["files"].items():
        require(sha256((BASE/name).read_bytes()).hexdigest()==value,"protocol")
    report=json.loads((BASE/"echo238.json").read_bytes())
    data=json.loads(gzip.decompress((BASE/"echo_data238.json.gz").read_bytes()))
    raw=np.loadtxt(a.projection,delimiter=",",dtype=int).reshape(60,320,13)
    require(np.all(raw[:31,:,0]==0) and np.all(raw[31:,:,0]==1),"cohort")
    require(np.all(raw[:,:,1]==np.arange(1,321)),"order")
    X,n1,advantage=features(raw)
    Y=(raw[:,:,11]==1).astype(int)
    require(raw[:,:,12].sum()==report["valid_rt"],"filter")
    for b in report["params"]:
        design=X[:31,:,:len(b)].reshape(-1,len(b))
        gradient=design.T@(expit(design@b)-Y[:31].reshape(-1))
        gradient[1:]+=b[1:]
        close(gradient,0.,"fit optimum",1.01e-7)
    tests=report["comparisons"]
    pairs=dict(duration=("ignore","use"),fixed=("personal","old20"),
               fixed_neighbor=("near20","old20"),adjust=("old20","old_mix"),
               benefit=("personal","old_mix"),specific=("near_mix","old_mix"))
    samples={scope:{t:[] for t in tests} for scope in ("deltas","sensitivity")}
    for k in range(60):
        obs=raw[k]
        label="_pilot" if k<31 else "_first"
        histories=[tuple(row) for row in obs[:,2:11]]
        if k<31:
            require(len(set(histories))==320,"pilot")
            unique=np.ones(320,dtype=bool)
        else:
            unique,scores=learner(X[k],histories,Y[k],report["params"])
        positive=Y[k]>0
        for scope,values in samples.items():
            valid=np.ones(320,dtype=bool) if scope=="deltas" else obs[:,12]==1
            for event,keep,selected in (
                ("info",n1[k]!=2,(n1[k]<2)==positive),
                ("lower",(n1[k]==2)&(advantage[k]!=0.),(advantage[k]<0.)==positive)):
                ids=unique&keep&valid
                rows=[selected[ids&(obs[:,2]==d)] for d in (10,5)]
                if all(len(r) for r in rows):
                    values[event+label].append((rows[0].mean()-rows[1].mean())*1e9)
            if k<31:
                continue
            means={tag:v[valid[idx]].mean() for tag,(idx,v) in scores.items() if valid[idx].any()}
            for case,(l,r) in pairs.items():
                if l in means and r in means:
                    values[case].append((means[l]-means[r])*1e9)
    for scope,values in samples.items():
        for name,v in values.items():
            ordered=sorted(v)
            close(ordered,data[scope][name],"person scores "+name,.5002)
            if scope!="deltas":
                continue
            n=len(ordered)
            i=int(binom.ppf(.0025,n,.5))
            require(i==tests[name]["rank"],"rank")
            close(tests[name]["interval"],[(data[scope][name][i-1]-.5)/1e9,
                                           (data[scope][name][-i]+.5)/1e9],"endpoints")
            if min(np.mean(v),ordered[i-1])>.5:
                verdict="support"
            elif max(np.mean(v),ordered[-i])<-.5:
                verdict="opposite"
            else:
                verdict="uncertain"
            require(tests[name]["verdict"]==verdict,"decision")
    print("Feng cross-check passed",len(tests),"comparisons")


if __name__=="__main__":
    main()
