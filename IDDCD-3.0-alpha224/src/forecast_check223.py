"""Rebuild each pre-assignment forecast using normal equations, never the RLS source."""
from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
from itertools import zip_longest
from math import fsum,prod,sqrt
from pathlib import Path
from statistics import fmean
import json
from unittest.mock import patch

import check223 as chk
import stats223 as st
import fork_check223 as fork
import forecast_study223 as s
from calibrate221 import calendar
from data219 import HERE,digest,jsonline,load_rows,save_json
from physical221 import SHORT,decode
from stats220 import paired,resamples

OUTPUT=HERE/"forecast223.json"
require=s.require
WIDTH=12


def solve(a,b):
    """Positive ridge term makes the discounted normal matrix positive definite."""
    rows=[u+[v] for u,v in zip(a,b,strict=True)]
    m=len(a)
    for i in range(m):
        require(rows[i][i]>0.,"singular projection")
        rows[i]=[z/rows[i][i] for z in rows[i]]
        for k,r in enumerate(rows):
            if k!=i:
                rows[k]=[v-r[i]*w for w,v in zip(rows[i],r,strict=True)]
    return [r[-1] for r in rows]


def regressors(gaps,t):
    d=sorted(gaps[t])
    largest=d[-1]
    return [1.]+d[::-1]+[float(largest>=v) for v in (.6,.7,.75,1.)]+[
        float(d[-2]>=.6),largest-max(gaps[t-4]) if t>=4 else 0.]


def predict(gaps,requested):
    """No value at index greater than 'i' is used to forecast at 'i'."""
    matrix=[[float(i==j) for j in range(WIDTH)] for i in range(WIDTH)]
    y=[0.,.4,.05,.05,.05,.05,0.,0.,.3,.1,0.,0.]
    answer={}
    begin=0
    for i in sorted(set(requested)):
        while begin+12<=i:
            x=regressors(gaps,begin)
            target=fmean(chk.burden(gaps[j]) for j in range(begin+1,begin+13))
            matrix=[[.997*v+z*x[j] for j,v in enumerate(r)]
                    for r,z in zip(matrix,x,strict=True)]
            y=[.997*v+target*z for v,z in zip(y,x,strict=True)]
            begin+=4
        raw=fsum(v*q for v,q in zip(solve(matrix,y),regressors(gaps,i),strict=True))
        answer[i]=min(1.,max(0.,raw))
    return answer


def calibrated(arm,row,stream,cut,gaps):
    """Check the forecasted score, then normalize only a private copy for the base verifier."""
    predictions=predict(gaps,[q[0]-1 for q in row["windows"]])
    adjusted=deepcopy(row["windows"])
    for t,ids,groups,diff,ps,z,r in adjusted:
        if r is None:
            continue
        phat=predictions[t-1]
        weights=[1/(p if b else p-1) for b,p in zip(z,ps,strict=True)]
        mean,credits,joint=r
        require(len(credits)==len(weights) and all(chk.close((phat-mean)*w,c)
                for w,c in zip(weights,credits,strict=True)),"bad prospective baseline")
        if len(weights)==2:
            require(chk.close((phat-mean)*prod(weights),joint),"bad adjusted joint")
        else:
            require(joint is None,"orphan interaction")
        original=chk.burden(gaps[t-1])-mean
        r[1]=[original*w for w in weights]
        r[2]=prod(weights)*original if len(weights)==2 else None
    return previous(arm,dict(row,windows=adjusted),stream,cut,gaps)


previous=chk.accounting


def row_checks(spec,row,repeat=False):
    _,k,c,stream,n,arms=spec
    start,ticks,op,stamp=calendar(k,c,n)
    require(not op and row["calendar"]==stamp and row["packets"] is None,"unexpected phase")
    s.b.compare(spec,row["arms"],None)
    totals=Counter()
    for m in arms:
        saved=row["arms"][m]
        if m==s.ARM:
            with patch.object(chk,"accounting",calibrated):
                totals.update(chk.single(s.b.OWN,saved,start,ticks,op,1024,stream))
        else:
            totals.update(chk.single(m,saved,start,ticks,op,1024,stream))
    if repeat:
        require(jsonline(dict(s.generate(spec),lock=row["lock"]))==jsonline(row),"panel replay")
        totals["policy_steps"]=len(arms)*n
    return totals


def policy(data,rerun):
    key=s.lock()
    rows=[]
    counts=Counter()
    for spec,row in zip_longest(s.specs(),load_rows(data)):
        require(spec and row,"panel size")
        s.b.matches(row,spec,key)
        counts.update(row_checks(spec,row,rerun and spec[1]==s.FIRST))
        rows.append(row)
    require(counts["physical_steps"]==573440 and counts["trajectories"]==256,"unexpected size")
    means={m:st.describe(rows,m) for m in s.ARMS}
    compare={m:st.compare(rows,s.ARM,m,"S",3) for m in s.ARMS[1:]}
    return dict(archive=digest(data),lock=key,checked=dict(counts),means=means,contrasts=compare,
                changes={m:st.movement(rows,s.ARM,m) for m in s.ARMS[1:]},
                passed=all(a["passed"] for a in compare.values()))


def uncertainty(cost,ps,base,expected,j):
    """Exact conditional variance. j=None denotes the interaction."""
    probabilities=fork.distribution(len(ps),ps)
    require(set(cost)==set(probabilities),"missing assignment")
    def contrast(z):
        return prod(1/(p if bit=="1" else p-1) for i,(bit,p) in enumerate(zip(z,ps,strict=True))
                    if j is None or j==i)
    w={z:contrast(z) for z in cost}
    total=fsum(q*w[z]**2 for z,q in probabilities.items())
    optimum=fsum(q*w[z]**2*cost[z] for z,q in probabilities.items())/total
    def variance(m):
        return fsum(q*(w[z]*(m-cost[z])-true)**2 for z,q in probabilities.items())
    true=-fsum(q*w[z]*cost[z] for z,q in probabilities.items())
    require(abs(fsum(q*w[z]*(expected-cost[z]) for z,q in probabilities.items())-true)<1e-11,
            "credit target changed")
    original,new,minimum=map(variance,(base,expected,optimum))
    require(min(original,new)+1e-13>=minimum,"violated minimum variance bound")
    return original,new,minimum,true**2


def diagnostics(row):
    k,c=row["seed"],row["scene"]
    state,ticks,_,_=calendar(k,c,fork.N)
    gaps=[state[1]]
    for i,(code,_) in enumerate(SHORT.iter_unpack(decode(row["factual"]["actions"],fork.N))):
        state=chk.physical(state,ticks[i],i,code&7,(code>>3)&511)[0]
        gaps.append(state[1])
    p={r[0]:r[4] for r in row["factual"]["windows"]}
    forecasts=predict(gaps,[q["start"]-1 for q in row["forks"] if q["tags"]])
    result={"first":[],"pair":[]}
    for item in row["forks"]:
        t=item["start"]
        for tag in item["tags"]:
            which=list(range(len(p[t]))) if tag=="first" else [None]
            cost={key:v["cost"] for key,v in item["branches"].items()}
            values=[uncertainty(cost,p[t],chk.burden(gaps[t-1]),forecasts[t-1],j) for j in which]
            result[tag].append([fmean(x) for x in zip(*values,strict=True)])
    return result


def precision(data,manifest):
    lock=fork.f.check()
    report=json.loads(manifest.read_bytes())
    require(report["archive"]==digest(data) and report["lock"]==lock and
            report["checker"]==digest(HERE/"fork_check223.py"),"unverified fork source")
    rows={}
    for spec,row in zip_longest(fork.f.specs(),load_rows(data)):
        require(spec and row and row["lock"]==lock and
               spec==(row["seed"],row["scene"],row["stream"]),"incompatible fork data")
        rows[spec[:2]]=diagnostics(row)
    out={}
    for tag in ("first","pair"):
        means={key:[fmean(x) for x in zip(*r[tag],strict=True)] if r[tag]
               else [0.]*4 for key,r in rows.items()}
        averages=[fmean(v) for v in zip(*means.values(),strict=True)]
        x=[fmean(means[k,c][1]-means[k,c][0] for c in fork.f.CASES)
           for k in range(fork.f.FIRST,fork.f.FIRST+fork.f.N)]
        out[tag]=dict(covered_paths=sum(bool(r[tag]) for r in rows.values()),paths=len(rows),
            windows=sum(len(r[tag]) for r in rows.values()),
            original_rmse=sqrt(averages[0]),forecast_rmse=sqrt(averages[1]),
            unattainable_floor=sqrt(averages[2]),truth_rms=sqrt(averages[3]),
            mse_change=paired(x,resamples(len(x),32359011),2,strict=True))
    return dict(archive=report["archive"],outcomes=out)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--save",type=Path)
    cli.add_argument("--data",type=Path,default=s.DATA)
    cli.add_argument("--test",action="store_true")
    cli.add_argument("--policy",action="store_true")
    opt=cli.parse_args()
    if opt.test:
        r,=load_rows(HERE/".runtime"/"forecast223"/"dev.gz")
        print(row_checks(("forecast",32300051,"pair",1240,s.STEPS,s.ARMS),r))
        d,=load_rows(HERE/".runtime"/"fork223"/"dev0.gz")
        print({k:len(v) for k,v in diagnostics(d).items()})
    else:
        out=dict(script=digest(HERE/"forecast_check223.py"),policy=policy(opt.data,opt.policy),
                 precision=precision(fork.f.DATA,fork.REPORT))
        if opt.save:
            require(opt.policy,"publish only with independent policy replay")
            save_json(opt.save,out)
        else:
            actual=json.loads(OUTPUT.read_bytes())
            if not opt.policy:
                actual["policy"]["checked"].pop("policy_steps")
            require(out==actual,"baseline results changed")
        print(jsonline(out["precision"]),jsonline(out["policy"]["contrasts"]))
