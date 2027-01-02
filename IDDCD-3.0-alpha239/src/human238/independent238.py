"""Second implementation, no imports from the main pipeline.

Uses scipy.io.loadmat, vectorized arrays, row likelihoods and exact binomial
quantiles. Requires the pinned study files. No person-level output is written.
"""
import argparse
import hashlib
import json
from pathlib import Path
from itertools import product
from collections import Counter, defaultdict
from io import BytesIO
import gzip

import numpy as np
from scipy.io import loadmat
from scipy.special import expit, logsumexp, ndtr
from scipy.stats import binom


BASE=Path(__file__).resolve().parent
SHAPES=((49,180,6),(143,60,7),(131,60,7),(16,180,6),(108,60,6))
LABELS=("horizon","refresh","static","habit","no_bonus","no_record","weak","latent")
F=list(range(13))
H=list(range(19))
B=[19,20]
Z=[21,22]
W=[23,24]
MODELS={"constant":[0],"now":[0,1],"number":[0,1,2],"proportion":[0,1,3],
        "bellman":[0,25],"separate":[0,1,19],"flex":F,"static":F+B[:1],
        "habit":H,"no_bonus":H+Z,"no_record":H+B,"weak":H+B+W,"candidate":H+B+Z}
GRID=tuple(product((1.,1.25,1.5,2.,3.),(0.,.5,1.,2.,3.,4.,6.)))
WTS=np.array([1.,4.,6.,4.,1.])/16.
VALUES=np.arange(10,51)/10.
PROB=np.diff(ndtr(np.r_[-np.inf,(VALUES[:-1]+.05-3.)/.6,np.inf]))
SUPPORT=np.arange(41)


def check(truth,label):
    if not truth:
        raise ValueError(label)


def close(a,b,label,tol=2e-10):
    check(np.all(np.abs(np.asarray(a)-np.asarray(b))<=tol),label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bonus_table():
    """Future gain from preserving the larger of a new score and a prior one."""
    transition=np.maximum.outer(SUPPORT,SUPPORT)
    value=np.zeros(41)
    table=[value]
    for _ in range(9):
        future=value[transition] @ PROB
        table.append((future-value)/.6)
        value=np.maximum(VALUES+value,PROB@VALUES+future)
    check(np.min(table)>-1e-12,"nonnegative option value")
    return np.array(table),value


BONUS,_=bonus_table()


def rows(array):
    """Calculate each feature at the end of the preceding day."""
    if np.any(~np.isfinite(array)):
        raise ValueError("nonfinite day")
    a=np.rint(array*[1,1,1,1,10]).astype(int)
    close(a,array*[1,1,1,1,10],"noninteger")
    city,d,t,y,x=a.T
    starts=np.flatnonzero(t==1)
    check(np.all(y[starts]==1) and set(y)<=set((0,1)),"choices")
    check(np.all((x>=10)&(x<=50)),"scores")
    check(Counter(d[starts])=={h:len(starts)//6 for h in range(5,11)},"durations")
    last=np.r_[starts[1:],len(y)]
    m=np.empty(len(y),dtype=int)
    j=np.empty_like(m)
    strict=np.zeros_like(m)
    equal=np.zeros_like(m)
    trajectories=Counter()
    for i,(l,r) in enumerate(zip(starts,last,strict=True),1):
        check(np.all(city[l:r]==i) and np.all(d[l:r]==r-l)
              and np.array_equal(t[l:r],np.arange(1,r-l+1)),"city")
        m[l:r]=np.maximum.accumulate(x[l:r])
        j[l:r]=np.cumsum(y[l:r])-1
        rb=np.arange(l+1,r)[y[l+1:r]==0]
        check(np.all(x[rb]==m[rb-1]),"known-best rule")
        strict[l+1:r]=(x[l+1:r]>m[l:r-1])*y[l+1:r]
        equal[l+1:r]=(x[l+1:r]>=m[l:r-1])*y[l+1:r]
        trajectories[(*m[l:r-1],j[r-1])]+=1
    pts=int(np.sum(x))
    free=np.flatnonzero(t>1)
    previous=free-1
    duration=d[free]
    n=duration-t[free]+1
    isfirst=t[free]==2
    history=j[previous]
    top=m[previous]
    sign=np.where(isfirst,0,np.where(y[previous]==1,1,-1))
    c=(3.-top/10.)/.6
    u=n/4.-1.25
    v=n/duration*2.-1.
    extra=BONUS[n,top-10]
    q=2.*(history+1)/t[free]-1.
    z=strict[previous]
    w=equal[previous]
    phi=np.column_stack([np.ones(len(free)),c,u,v,duration/2.5-3.,isfirst,
                         c*c,c**3,u*u,v*v,c*u,c*v,u*v,sign,sign*c,sign*v,
                         q,q*c,q*v,extra,sign*extra,z,z*v,w,w*v,c+extra])
    state=np.column_stack([duration,n,top,history,sign,z,w])
    return phi,y[free],state,pts,trajectories


def compare(status,delta,size):
    """Independently reconstruct the equal-tail sign interval."""
    d=np.asarray(sorted(delta))
    n=len(d)
    k=int(binom.ppf(.025/32,n,.5)) if n else 0
    if n and binom.cdf(k,n,.5)<=.025/32:
        k+=1
    check((n,k,size)==(status["n"],status["rank"],status["total"]),"rank")
    check(status["positive"]==sum(d>0) and status["negative"]==sum(d<0)
          and status["zero"]==sum(d==0),"ties")
    if n:
        close(status["mean"],d.mean()/1.e9,"mean")
        close(status["median"],np.median(d)/1.e9,"median")
    else:
        check(status["mean"] is None and status["median"] is None,"empty mean")
    if k:
        close(status["interval"],[d[k-1]*1.e-9-.5e-9,d[-k]*1.e-9+.5e-9],"bounds")
    else:
        check(status["interval"]==[None,None],"no interval")
    how="uncertain"
    if k>0 and 2*n>=size:
        if d[k-1]>0 and d.mean()>.5:
            how="support"
        if d[-k]<0 and d.mean()<-.5:
            how="opposite"
    check(how==status["verdict"],"group verdict")
    return how


def pair_difference(states,y,halves=False,omit=False):
    """Exhaustively compare outcomes within matched sets."""
    early=defaultdict(lambda: [[],[]])
    other=defaultdict(lambda: [[],[]])
    position=0
    for (d,n,m,j,l,z,w),resp in zip(states,y,strict=True):
        position+=int(d-n==1)
        half=halves and 2*position>len(y)/6.5
        if d-n==1 and (d<=6 or d>=9):
            early[half,m][int(d<=6)].append(int(resp))
        if l>0 and (not omit or w==z):
            other[half,d,n,m,j][z].append(int(resp))
    for groups in (early,other):
        vals=[a-b for xs,ys in groups.values() for a,b in product(xs,ys)]
        yield sum(vals)/len(vals) if vals else None,len(vals)


def latent(logits,sign,start,a,s):
    """Sum conditional log probability directly by city, then marginalize."""
    point=-np.logaddexp(0.,-sign[:,None]*(a*logits[:,None]+s*np.arange(-2,3)))
    per_city=np.add.reduceat(point,start,axis=0)
    return -logsumexp(per_city,axis=1,b=WTS)


def participant_cohort(root,files,index):
    n,reps,dim=SHAPES[index-1]
    samples=[]
    names=sorted((f for f in files if f.startswith(f"data/Exp{index} ")),
                 key=lambda f:int(f.split("/")[-1].split(".")[0].lstrip("abcdefghijklmnopqrstuvwxyz_")))
    check(len(names)==n,"files")
    for i,name in enumerate(names,1):
        raw=(root/name).read_bytes()
        check(digest(raw)==files[name]["sha256"],"mat")
        if index==5 and i==54:
            check(raw==(root/names[51]).read_bytes(),"repeat")
            continue
        obs=loadmat(BytesIO(raw),variable_names=["data"])["data"]
        check(obs.shape==(int(7.5*reps),dim),"shape")
        samples.append(rows(obs[:,[0,1,2,4,5]]))
    return samples


def audit_group(index,group,saved,params,cohort):
    check(len(group)==cohort["people"],"people")
    X=np.concatenate([s[0] for s in group])
    y=np.concatenate([s[1] for s in group])
    states=np.concatenate([s[2] for s in group])
    score=sum(s[3] for s in group)
    check(len(X)==cohort["decisions"],"choices")
    starts=np.flatnonzero(states[:,4]==0)
    check(len(starts)==cohort["cities"],"trial count")
    check(score==saved["earned"],"earned")
    close(score/10./len(starts),cohort["observed_points_per_city"],"observed score")
    check(Counter(map(tuple,states))==Counter({tuple(v[:-1]):v[-1] for v in saved["counts"]}),
          "states")
    paths=Counter()
    for person in group:
        paths.update(person[4])
    check(paths==Counter({tuple(v[:-1]):v[-1] for v in saved["sequences"]}),"summaries")
    close(X.T@y,saved["positive"],"sufficient moments",tol=5e-8)
    scores={}
    derivatives=[]
    logits={}
    signs=2*y-1
    for model,idx in MODELS.items():
        coeff=np.array(params[model])
        matrix=X[:,idx]
        z=logits[model]=matrix@coeff
        if index==1:
            g=matrix.T@(expit(z)-y)
            g[1:]+=coeff[1:]
            derivatives.append(abs(g).max())
        scores[model]=np.logaddexp(0.,-signs*z).reshape(len(group),-1).mean(axis=1)
    if index==1:
        check(max(derivatives)<1.01e-6,"training derivative")
        best,a,s=min((latent(logits["static"],signs,starts,a,s).sum(),a,s) for a,s in GRID)
        check([a,s]==params["latent"],"mixture")
    lp=latent(logits["static"],signs,starts,*params["latent"])
    scores["latent"]=lp.reshape(len(group),-1).sum(axis=1)/(len(X)//len(group))
    for key,v in scores.items():
        close(v.mean(),cohort["losses"][key],"mean conditional loss")
    if index==1:
        return dict(gradient_ok=True,mixture_grid=len(GRID),readings=len(y))
    pairs=Counter()
    diff={label:[] for label in LABELS}
    sens={k:[] for k in ("early_late_horizon","early_late_refresh","without_ties")}
    for _,outcomes,inputs,_,_ in group:
        extra=list(pair_difference(inputs,outcomes,halves=True))
        extra.append(list(pair_difference(inputs,outcomes,omit=True))[1])
        for key,(d,_) in zip(sens,extra,strict=True):
            if d is not None:
                sens[key].append(round(d*1.e9))
        for label,(val,number) in zip(LABELS[:2],pair_difference(inputs,outcomes),strict=True):
            pairs[label]+=number
            if val is not None:
                diff[label].append(round(val*1e9))
    for key,vals in sens.items():
        check(sorted(vals)==saved["sensitivity"][key],"sensitivity")
        check(len(vals)==cohort["sensitivity"][key]["n"],"sensitivity count")
        if vals:
            close(np.mean(vals)/1e9,cohort["sensitivity"][key]["mean"],"sensitivity mean")
    check(dict(pairs)==saved["pairs"]==cohort["pairs"],"matched pairs")
    for key in LABELS[2:]:
        diff[key]=np.rint(1.e9*(scores[key]-scores["candidate"])).astype(int).tolist()
    for key,values in diff.items():
        close(sorted(values),saved["deltas"][key],"rounded differences",tol=0)
        compare(cohort["contrasts"][key],values,len(group))
    return dict(readings=len(y),comparisons=len(diff),pairs=dict(pairs))


def normative():
    """Independent finite-horizon expected returns at all six lengths."""
    value=np.zeros_like(VALUES)
    myopic=np.zeros_like(VALUES)
    total=[]
    for day in range(1,10):
        v_next=value[np.maximum.outer(SUPPORT,SUPPORT)]
        m_next=myopic[np.maximum.outer(SUPPORT,SUPPORT)]
        value=np.maximum(VALUES+value,(v_next+VALUES)@PROB)
        myopic=np.where(VALUES>=3.,VALUES+myopic,(m_next+VALUES)@PROB)
        if day>=4:
            total.append([(VALUES+value)@PROB,(VALUES+myopic)@PROB])
    return np.array(total)


def forward(params):
    """Push probability mass forward independently of backward policy evaluation."""
    count=len(MODELS)
    weights=np.zeros((count+5,26))
    for i,(key,idx) in enumerate(MODELS.items()):
        weights[i,idx]=params[key]
    a,s=params["latent"]
    weights[count:]=a*weights[list(MODELS).index("static")]
    weights[count:,0]+=s*np.arange(-2,3)
    # Categories are initial, returned, below, tied, strictly above.
    l=np.array([0,-1,1,1,1])[:,None,None]
    strict=np.array([0,0,0,0,1])[:,None,None]
    weak=np.array([0,0,0,1,1])[:,None,None]
    j=np.arange(11)[None,:,None]
    c=(3.-VALUES)/.6
    less=PROB.cumsum()-PROB
    output={key:[] for key in (*MODELS,"latent")}
    for d in range(5,11):
        mass=np.zeros((count+5,5,11,41))
        mass[:,0,0]=PROB
        expected=np.full(count+5,VALUES@PROB)
        for day in range(2,d+1):
            n=d-day+1
            close(mass.sum(axis=(1,2,3)),1.,"probability conservation")
            q=(2*j-day+2)/day
            u=(n-5.)/4.
            v=(2*n-d)/d
            b=BONUS[n]
            features=np.stack(np.broadcast_arrays(
                1.,c,u,v,.4*(d-7.5),day==2,c*c,c**3,u*u,v*v,c*u,c*v,u*v,
                l,l*c,l*v,q,q*c,q*v,b,b*l,strict,strict*v,weak,weak*v,c+b))
            p=expit((weights@features.reshape(26,-1)).reshape(mass.shape))
            search=(p*mass).sum(axis=1)
            stay=((1.-p)*mass).sum(axis=1)
            expected+=(stay*VALUES).sum(axis=(1,2))+search.sum(axis=(1,2))*(VALUES@PROB)
            mass.fill(0.)
            mass[:,1]=stay
            mass[:,2,1:]=search[:,:-1]*less
            mass[:,3,1:]=search[:,:-1]*PROB
            mass[:,4,1:]=(search.cumsum(axis=2)-search)[:,:-1]*PROB
        for i,key in enumerate(MODELS):
            output[key].append(expected[i])
        output["latent"].append(WTS@expected[count:])
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw",type=Path,required=True)
    p.add_argument("--write",action="store_true")
    a=p.parse_args()
    files=json.loads((BASE/"sources238.json").read_bytes())["files"]
    data=gzip.decompress((BASE/"aggregates238.json.gz").read_bytes())
    archive=json.loads(data)
    report=(BASE/"results238.json").read_bytes()
    results=json.loads(report)
    lock=(BASE/"lock238.json").read_bytes()
    for key,expect in json.loads(lock)["files"].items():
        check(digest((BASE/key).read_bytes())==expect,"plan")
    check(results["inputs"]==digest(lock),"protocol")
    check(results["evidence"]==digest((BASE/"aggregates238.json.gz").read_bytes()),"summary")
    ok={}
    for i in range(1,6):
        key=f"E{i}"
        ok[key]=audit_group(i,participant_cohort(a.raw,files,i),archive[key],
                            results["parameters"],results["cohorts"][key])
    for key,points in zip(("optimal","myopic"),normative().T,strict=True):
        close(results["points"][key]["by_duration"],points,"Bellman "+key)
    for key,points in forward(results["parameters"]).items():
        close(results["points"][key]["by_duration"],points,"forward policy "+key)
        close(results["points"][key]["mean"],np.mean(points),"policy average "+key)
    for label in LABELS:
        group_votes=[results["cohorts"][f"E{k}"]["contrasts"][label]["verdict"]
                     for k in range(2,6)]
        call=group_votes[0] if len(set(group_votes))==1 else "uncertain"
        check(call==results["replication"][label],"overall conclusion")
    check(results["necessary"]==all(results["replication"][label]=="support"
                                   for label in LABELS[2:]),"all contrasts")
    out=dict(per_group=ok,sha256_report=digest(report),valid=True)
    file=BASE/"independent238.json"
    payload=(json.dumps(out,sort_keys=True,indent=2)+"\n").encode()
    if a.write and not file.exists():
        with file.open("xb") as fp:
            fp.write(payload)
    check(payload==file.read_bytes(),"independent receipt")
    print("Raw data cross-check passed",out["sha256_report"])


if __name__=="__main__":
    main()
