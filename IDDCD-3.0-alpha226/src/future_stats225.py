"""Independent post-trajectory checks and by-world analysis of later lottery sensitivity."""
from argparse import ArgumentParser
from collections import Counter
from math import exp,log
from statistics import fmean,variance
from analysis225 import average,finalize,inference,resamples,table
from calibrate221 import calendar
from data219 import HERE,digest,jsonline
import future225 as u
from forecast_stats225 import H,read_branches,expectation
from horizon224 import unpack
from horizon224_check import physics,close
from lab225 import readback,require


def score(forecast,medium,gains,shift,base):
    """The choice is made from two forecasts, before accessing any outcome."""
    use=forecast*medium>0
    agreed=forecast if use else 0.
    require(len(gains)==len(shift)==len(base)==u.K,"replicate counts")
    mean=fmean(gains)
    var=variance(gains)
    def risk(x):
        mse=fmean((x-g)**2 for g in gains)
        require(close(mse,(x-mean)**2+var*(u.K-1)/u.K),"risk factorization")
        return mse
    r= dict(mse192=risk(forecast),mse0=risk(0.),mseAgree=risk(agreed),
            mean_g=mean,mean_sq_bar=mean**2,variance=var,
            learn=fmean(shift),base=fmean(base),agree=fmean(shift if use else base))
    require(close(r["mse192"]-r["mse0"],forecast**2-2*forecast*mean),"risk difference")
    return r


def inspect(spec,record,counts):
    seed,scene,_,_=spec
    at=record["at"]
    initial,ticks,*_=calendar(seed,scene,u.f.SIZE)
    n=u.f.SIZE-H+1 if at is None else at+H
    path=unpack(record["factual"],n)
    states,_=physics(path,initial,ticks,0,[])
    counts["realized_steps"]+=n
    if at is None:
        require(not record["groups"],"branch without a candidate")
        counts["ineligible"]+=1
        return None
    require(u.f.CUT<=at<=u.f.SIZE-H and len(record["groups"])==u.K,"invalid intervention")
    origin=record["groups"][0]
    f=origin["learn"]["forecast"]
    (long,_,_,_,medium),=f["estimates"]
    a,b=origin["learn"]["event"],origin["base"]["event"]
    require(a[:2]==b[:2] and a[4]==b[4] and len(a[1])==1,"different candidate")
    x=log((b[2][0]-.15)/(.80-b[2][0]))
    require(close(a[2][0],.15+.65/(1+exp(-x-3*max(-.36,min(.36,24*long))))),
            "invalid propensity")
    gains,shift,base=[],[],[]
    prefixes={}
    for k,pair in enumerate(record["groups"]):
        require(set(pair)==set(u.f.CODES),"missing condition")
        for name in u.f.CODES:
            row=pair[name]
            require(row["event"]==origin[name]["event"] and row["forecast"]==f,"future accessed")
            pi,cost,paths,_=read_branches(row,at,states,ticks,path,k==0 and name=="learn")
            prefix={z:p[:12] for z,p in paths.items()}
            require(prefix==prefixes.setdefault(name,prefix),"future changed opening interval")
            (shift if name=="learn" else base).append(expectation(pi,cost[H]))
            if name=="learn":
                gains.append(cost[H]["0"]-cost[H]["1"])
            if a[2]==b[2]:
                require(pair["learn"]["trials"]==pair["base"]["trials"],"equal p, different arms")
    counts["allocated_steps"]+=H*4*u.K
    counts["branches"]+=4*u.K
    counts["nonzero_forecast"]+=long!=0
    counts["allowed"]+=long*medium>0
    counts["opposed"]+=long*medium<0
    counts["lost_shift"]+=long!=0 and long*medium<=0
    counts["nonzero_future"]+=any(gains)
    counts["unchanged"]+=len(set(gains))==1
    counts["opposite_future"]+=min(gains)<0<max(gains)
    counts["cost_direction_flip"]+=min(x-y for x,y in zip(shift,base))<0<max(x-y for x,y in zip(shift,base))
    counts["environments"]+=1
    return score(long,medium,gains,shift,base),dict(seed=seed,scene=scene,at=at,
             prediction=long,medium=medium,gains=gains,learn=shift,base=base)


def analyze(sample=False):
    seal=u.check()
    counts=Counter()
    series={}
    examples={}
    for i,(spec,row) in enumerate(zip(u.specs(),readback(u.NAME,seal,u.specs()),strict=True)):
        if sample:
            if i<4:
                require(jsonline(u.run(spec))==jsonline(row),"single-history rerun",spec[0])
            continue
        read=inspect(spec,row,counts)
        if read is None:
            continue
        summary,case=read
        series[spec[0]]=summary
        if min(case["gains"])<0<max(case["gains"]):
            examples.setdefault("first_flip",case)
    if sample:
        print("verified four complete supplemental histories")
        return
    ids=sorted(series)
    require(len(ids)==counts["environments"]==u.N-counts["ineligible"],"world count")
    require(counts["allowed"]+counts["lost_shift"]==counts["nonzero_forecast"],"agreement count")
    results=dict(archive=digest(HERE/(u.NAME+".jsonl.gz")),lock=seal,
                 counts=dict(counts),examples=examples,means=average(list(series.values())))
    draws=resamples(len(ids),u.DRAW,50000)
    for family,x,y,z in (("prediction","mse192","mse0","mseAgree"),
                         ("behavior","learn","base","agree")):
        results[family]={a+"-"+b:inference(ids,[series[k][a]-series[k][b] for k in ids],
                        None,draws,3) for a,b in [(x,y),(z,y),(z,x)]}
    return results


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--sample",action="store_true")
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    data=analyze(args.sample)
    if data:
        print(data["counts"],data["means"])
        table(data["prediction"],1.)
        table(data["behavior"],100.)
        finalize("future_stats225.json",data,args.write)
