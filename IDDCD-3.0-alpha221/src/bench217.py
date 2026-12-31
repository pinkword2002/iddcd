"""Matched trials. Each policy has its own trajectory in an exogenously paired world."""
from argparse import ArgumentParser
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from random import Random
from statistics import fmean

from audit216 import check_cost
from bench216 import check, pct
from mind215 import Individual215
from mind216 import Individual216
from mind217 import Individual217
from retry216 import Backoff216
from rival217 import Rival217
from scenes217 import World217, SCENES
from stress216 import Hold12

HERE=Path(__file__).resolve().parent
OWN="adaptive217"
EXTERNAL=("adaptive216","hold12","backoff","full215","rival217")
INTERNAL=("prior217","passive217","mute217","blind217","defer217")
EXTRA=("coin217","stubborn217","local217","global217","both_off217")
PRIMARY=(OWN,)+EXTERNAL+INTERNAL+EXTRA
LONG=(OWN,"adaptive216","hold12","backoff","rival217","prior217","passive217")
SEEDS=tuple(range(2171000,2171048))
LONG_SEEDS=tuple(range(2173000,2173016))
B=20000


def make(mode):
    baseline={"adaptive216":Individual216,"backoff":Backoff216,"hold12":Hold12,
              "rival217":Rival217,"full215":Individual215}
    return baseline[mode](714) if mode in baseline else Individual217(714,mode)


def static_checks(a,z,cmd,obs,prior):
    check(not a.scanned and z["expanded"]<=6 and z["valued"]<=7 and z["calls"]<=1,
          "work",a.t)
    if obs.meter is not None and obs.ready:
        check(cmd==obs.meter+4,"ignored meter")
    elif prior is not None and prior[0]==obs.site and obs.ready:
        check(cmd==5-prior[1] and z["kind"]=="trial","ignored second press")
    if cmd in (4,5):
        check(obs.ready,"ineligible press")


def trajectory(seed,scene,mode,steps):
    a=make(mode)
    w=World217(seed,scene)
    candidate=isinstance(a,Individual217)
    total=high=hits=longest=streak=first=misses=immediate=0
    peak_paid=peak_reads=peak_checks=0
    last=None
    ctl=Counter()
    diagnostics=Counter()
    scope_labels=Counter()
    memory=deque(maxlen=32)
    metering=deque(maxlen=32)
    starts=deque(maxlen=32)
    roll=[]
    gaps=[0.]*5
    run=[0]*5
    peak=[0]*5
    cmds=bytearray()
    bands={}
    periods=[]
    partial=Counter()
    for t in range(1,steps+1):
        before=a.queries215
        o,g,rates,prior=w.public,w.gaps,w.rates,a.provisional
        phase=w.regime
        cmd=a.decide(o,g)
        cmds.append(cmd)
        z=a.last
        static_checks(a,z,cmd,o,prior)
        isfirst=cmd in (4,5) and z["kind"]!="trial"
        first+=isfirst
        immediate+=int(isfirst and o.site==last)
        metering.append(int(cmd==6))
        memory.append(a.queries215-before)
        started=0
        if candidate:
            tr=a._view
            started=int(tr["started"])
            scope_labels[tr["scope"]["label"]]+=1
            check(0<=memory[-1]<=1 and len(a.refs)<=4,"memory bound")
            event=tr["offer"]
            if event is not None:
                check(.10<=event["p"]<=.90 and event["start"]==t,"propensity")
                k=event["kind"]
                if k=="recall":
                    check(int(event["chosen"])==memory[-1],"wrong memory request")
                else:
                    check(k=="cross" and started==int(event["chosen"]),"wrong cross request")
                    if started:
                        check(cmd in (1,2,3) and tr["target"]!=o.site,"not a movement")
                diagnostics[k+"_shift"]+=abs(event["p"]-event["p0"])
                diagnostics[k+"_opportunities"]+=1
            check(not memory[-1] or event is not None and event["kind"]=="recall",
                  "unassigned lookup")
        starts.append(started)
        peak_paid=max(peak_paid,sum(metering))
        peak_reads=max(peak_reads,sum(memory))
        peak_checks=max(peak_checks,sum(starts))
        check(peak_paid<=2 and peak_checks<=4 and (mode=="full215" or peak_reads<=10),
              "rolling allowance",mode,t)
        receipt=w.step(cmd,z["tokens"])
        loss,severe=check_cost(o,g,rates,cmd,z["tokens"],receipt)
        a.receive(receipt)
        last=receipt.site if z["kind"]=="trial" and not any(receipt.intake) else None
        misses+=last is not None
        if candidate:
            cr=a.benefit.last
            roll.append(loss)
            if len(roll)>12:
                roll.pop(0)
            if cr:
                check(cr["stop"]==t and cr["start"]+11==t and
                      isclose(cr["total"],sum(roll),abs_tol=1.e-11),"return was not observed")
            elif len(roll)<12:
                check(not a.benefit.complete,"early label")
        total+=loss
        high+=severe
        hits+=int(any(receipt.intake))
        streak=streak+1 if severe else 0
        longest=max(longest,streak)
        phase_row=bands.setdefault(phase,[0,0.,0])
        phase_row[0]+=1
        phase_row[1]+=loss
        phase_row[2]+=severe
        for j,x in enumerate(receipt.gaps):
            gaps[j]+=x
            run[j]=run[j]+1 if x>=.75 else 0
            peak[j]=max(peak[j],run[j])
        if steps==10000:
            partial["gap"]+=loss
            partial["severe"]+=severe
            partial["reads"]+=memory[-1]
            partial["cross"]+=started
            if t%1000==0:
                periods.append(dict(end=t,gap=partial["gap"]/1000,
                    severe=partial["severe"]/1000,reads=partial["reads"],cross=partial["cross"]))
                partial.clear()
    check(a.t==w.t==steps and first==a.encoded==a.models.n and
          a.queries<=2*((steps+31)//32),"accounting",mode)
    data=dict(gap=total/steps,severe=high/steps,longest=longest,service=hits/steps,
              gap_by_need=[x/steps for x in gaps],peak_by_need=peak,
              pairs=misses,immediate=immediate,paid=a.queries,reads=a.queries215,firsts=first,
              tokens=a.tokens,peak_paid=peak_paid,peak_reads=peak_reads,peak_checks=peak_checks,
              actions=sha256(cmds).hexdigest(),phases=bands)
    if periods:
        data.update(periods=periods)
    if candidate:
        info=a.progress217()
        check(info["judgments"]==a.reg.closed==a.scope217.n and
              info["offered"]["cross"]==diagnostics["cross_opportunities"] and
              info["offered"]["recall"]==diagnostics["recall_opportunities"],"opportunities")
        check(info["chosen"]["cross"]==info["verified"]+info["abandoned"]+
              info["deferred"]+int(info["pending_check"]) and
              info["chosen"]["recall"]==data["reads"],"authorization totals")
        check(len(a.benefit.tables)<=16 and len(a._run217)<=20 and len(a.episodes)<=64,
              "unbounded cognitive state")
        if mode=="prior217":
            check(not diagnostics["cross_shift"] and not diagnostics["recall_shift"],"prior")
        data.update(cross=info["chosen"]["cross"],verified=info["verified"],
                    checked_hits=info["successful_checks"],withdrawals=info["withdrawals"],
                    reversals=info["flips"],cross_moves=info["verification_moves"],
                    progress=info,labels=dict(scope_labels),interventions=dict(diagnostics),
                    quit=info["abandoned"],credited=info["credited"])
    return data


def world(job):
    k,s,modes,steps=job
    return dict(seed=k,scene=s,arms={m:trajectory(k,s,m,steps) for m in modes})


def boot_indices(n,seed):
    rng=Random(seed)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(B)]


def interval(values,draws,count):
    n=len(values)
    estimates=sorted(sum(values[i] for i in row)/n for row in draws)
    return [pct(estimates,.025/count),pct(estimates,1.-.025/count)]


def summarize(rows,long=False):
    arms,seeds,steps=(LONG,LONG_SEEDS,10000) if long else (PRIMARY,SEEDS,1024)
    check([(r["seed"],r["scene"]) for r in rows]==[(k,s) for k in seeds for s in SCENES],
          "wrong pairing")
    for r in rows:
        check(set(r["arms"])==set(arms),"missing arm")
        for m,x in r["arms"].items():
            check(abs(x["gap"]-fmean(x["gap_by_need"]))<2.e-12 and
                  max(x["peak_by_need"])<=x["longest"]<=round(x["severe"]*steps),"needs")
            check(sum(v[0] for v in x["phases"].values())==steps and
                  abs(sum(v[1] for v in x["phases"].values())/steps-x["gap"])<1.e-12 and
                  sum(v[2] for v in x["phases"].values())/steps==x["severe"],"phase totals")
            check(x["peak_paid"]<=2 and x["peak_checks"]<=4 and
                  (m=="full215" or x["peak_reads"]<=10),"budget")
            if long:
                check(len(x["periods"])==10 and all(abs(fmean(p[f] for p in x["periods"])-
                      x[f])<1.e-12 for f in ("gap","severe")),"period totals")
            if "progress" in x:
                q=x["progress"]
                check(q["credited"]+q["unfinished"]==sum(q["offered"].values()) and
                      x["cross"]==x["verified"]+x["quit"]+q["deferred"]+q["pending_check"] and
                      sum(x["labels"].values())==steps,"trial counts")
                if m in ("mute217","both_off217"):
                    check(x["reads"]==0,"memory leak")
                if m in ("passive217","both_off217"):
                    check(x["cross"]==0,"cross leak")
    aggs={}
    for s in ("all",*SCENES):
        table=aggs[s]={}
        for m in arms:
            data=[r["arms"][m] for r in rows if s=="all" or s==r["scene"]]
            agg=table[m]={k:fmean(v[k] for v in data)
                          for k,value in data[0].items() if type(value) in (int,float)}
            agg["gap_by_need"]=[fmean(v["gap_by_need"][j] for v in data) for j in range(5)]
            if long:
                agg["periods"]=[{f:fmean(v["periods"][i][f] for v in data)
                                  for f in ("end","gap","severe","reads","cross")} for i in range(10)]
                for key,block in (("first",agg["periods"][:2]),("last",agg["periods"][-2:])):
                    agg[key]={f:fmean(v[f] for v in block) for f in ("gap","severe")}
    draws=boot_indices(len(seeds),2179992 if long else 2179991)
    matched={(r["seed"],r["scene"]):r["arms"] for r in rows}
    tests={}
    for m in arms[1:] if long else EXTERNAL+INTERNAL:
        summary={}
        for f in (("gap","severe","longest") if long else ("gap","severe")):
            vals=[fmean(matched[k,s][OWN][f]-matched[k,s][m][f] for s in SCENES) for k in seeds]
            bounds=interval(vals,draws,18 if long else 10)
            passed=(bounds[1]<0. if f=="gap" else bounds[1]<=(.01 if f=="severe" else 25))
            summary[f]=dict(mean=fmean(vals),interval=bounds,lower=sum(v<0 for v in vals),
                            equal=sum(v==0 for v in vals),passed=passed)
        tests[m]=summary
    scores=[x["passed"] for m,block in tests.items() if m in EXTERNAL for x in block.values()]
    return dict(actions=len(rows)*len(arms)*steps,worlds=len(rows),steps=steps,seeds=len(seeds),
        arms=list(arms),means=aggs,comparisons=tests,external_passed=sum(scores),external_total=len(scores),
        external_all=all(scores),mechanisms={m:all(v["passed"] for v in tests[m].values())
                             for m in tests if m in INTERNAL})


def main():
    ap=ArgumentParser()
    ap.add_argument("--long",action="store_true")
    ap.add_argument("--out",type=Path,default=HERE)
    ap.add_argument("--jobs",type=int,default=3)
    args=ap.parse_args()
    arms,seeds,steps=(LONG,LONG_SEEDS,10000) if args.long else (PRIMARY,SEEDS,1024)
    name="longrun217" if args.long else "main217"
    tasks=[(k,s,arms,steps) for k in seeds for s in SCENES]
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i,r in enumerate(pool.map(world,tasks),1):
            rows.append(r)
            if i%5==0:
                print(name,i,len(tasks),flush=True)
    report=summarize(rows,args.long)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/(name+".jsonl")).write_text("".join(json.dumps(v,allow_nan=False,sort_keys=True)+"\n"
                                                  for v in rows))
    (args.out/(name+".json")).write_text(json.dumps(report,allow_nan=False,sort_keys=True,indent=2)+"\n")
    print(report["actions"],report["external_passed"],report["external_total"])


if __name__=="__main__":
    main()
