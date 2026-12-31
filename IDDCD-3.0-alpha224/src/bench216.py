"""Matched trials, controller-independent scoring. Only the evaluator owns a habitat."""
import argparse
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import floor
from pathlib import Path
from random import Random
from statistics import fmean

from lean210 import Lean210
from mind215 import Individual215
from mind216 import Individual216
from rival216 import Rival216
from scenes214 import Habitat214

SCENES=("clean","switch","burst")
RIVALS=("base","full","recent","lean","rival")
ABLATE=("mute","always","unguarded","fixed","flat","cue_off","common","contrast","lottery","monitor",
        "uncalibrated","dense")
ARMS=("adaptive",)+RIVALS+ABLATE
LONG=("adaptive","base","full","lean","rival","mute")
SEEDS=tuple(range(2161000,2161048))
LSEEDS=tuple(range(2163000,2163004))
STEPS=1024
DRAWS=20000
HERE=Path(__file__).resolve().parent


def check(ok,*where):
    if not ok:
        raise AssertionError(where)


def new_agent(mode):
    if mode=="lean":
        return Lean210(714)
    if mode=="rival":
        return Rival216(714)
    if mode in ("base","full","recent"):
        return Individual215(714,mode)
    return Individual216(714,mode)


def simulate(mode,scene,seed,steps,periods=False):
    agent=new_agent(mode)
    w=Habitat214(seed,scene)
    actions=bytearray()
    stage=[]
    stats=Counter()
    gates=Counter()
    switches=Counter()
    total_d=total_fee=0.
    gaps=[0.]*5
    by_need=[0]*5
    run=[0]*5
    peak=[0]*5
    severe_run=max_run=0
    reads,paid=deque(maxlen=32),deque(maxlen=32)
    recent=0
    partial=Counter()
    old=None
    for t in range(steps):
        o=w.public
        act=agent.decide(o,w.gaps)
        z=agent.last
        req=getattr(agent,"queries215",0)
        reads.append(req-recent)
        recent=req
        paid.append(int(act==6))
        check(0<=z["expanded"]<=6 and 0<=z["valued"]<=7 and not agent.scanned,
              "search cap",seed,t,mode)
        check(0<=z["calls"]<=1 and sum(paid)<=2 and (o.ready or act not in (4,5)),
              "signal cap",seed,t,mode)
        if isinstance(agent,Individual216):
            tr=agent._trace
            check(0<=tr["read"]==reads[-1]<=1 and len(agent.refs)<=4,"missing accounting")
            check(mode=="always" or sum(reads)<=10,"rolling memory cap")
            gates[tr["gate"]]+=1
            code=(tr["strategy"],tr["axis"])
            if old is not None and code!=old:
                switches[old[0]+"->"+code[0]]+=1
            old=code
            for key in ("eligible","applied","blocked","reversal","switched","probe","model_calls"):
                stats[key]+=int(tr[key])
            partial["switches"]+=int(tr["switched"])
        stats["paid"]+=int(act==6)
        stats["nodes"]+=z["expanded"]
        stats["valued"]+=z["valued"]
        stats["calls"]+=z["calls"]
        stats["tokens"]+=z["tokens"]
        stats["peak_paid"]=max(stats["peak_paid"],sum(paid))
        stats["peak_read"]=max(stats["peak_read"],sum(reads))
        partial["queries"]+=reads[-1]
        partial["paid"]+=paid[-1]
        actions.append(act)
        r=w.step(act,z["tokens"])
        agent.receive(r)
        check(r.action==act and r.serial==agent.t==t+1,mode,t)
        value=sum(r.gaps)/5
        high=max(r.gaps)>=.75
        total_d+=value
        total_fee+=sum(r.expense)
        partial["gap"]+=value
        partial["severe"]+=high
        partial["service"]+=int(any(r.intake))
        stats["service"]+=int(any(r.intake))
        stats["severe"]+=high
        severe_run=severe_run+1 if high else 0
        max_run=max(max_run,severe_run)
        for j,g in enumerate(r.gaps):
            gaps[j]+=g
            by_need[j]+=int(g>=.75)
            run[j]=run[j]+1 if g>=.75 else 0
            peak[j]=max(peak[j],run[j])
        if periods and (t+1)%1000==0:
            stage.append(dict(first=t-998,gap=partial["gap"]/1000,severe=partial["severe"]/1000,
                              service=partial["service"]/1000,reads=partial["queries"],
                              switches=partial["switches"],paid=partial["paid"]))
            partial.clear()
    result=dict(gap=total_d/steps,severe=stats["severe"]/steps,service=stats["service"]/steps,
                reads=recent,paid=stats["paid"],tokens=stats["tokens"],calls=stats["calls"],
                peak_read=stats["peak_read"],peak_paid=stats["peak_paid"],
                nodes=stats["nodes"],valued=stats["valued"],expense=total_fee,
                longest=max_run,worst=max(by_need)/steps,per_need=by_need,peak_per_need=peak,
                gaps=[n/steps for n in gaps],actions=sha256(actions).hexdigest())
    if periods:
        result["periods"]=stage
    if isinstance(agent,Individual216):
        a=agent.reg
        check(agent.encoded==agent.models.n and len(agent.episodes)<=64,"feedback")
        check(a.crossings==stats["reversal"] and a.blocks==stats["blocked"],"adjustments")
        check(sum(switches.values())==stats["switched"] and sum(a.by_strategy.values())==steps,
              "strategy count")
        result.update({k:stats[k] for k in ("eligible","applied","blocked","reversal",
                                                 "switched","probe","model_calls")})
        result.update(gates=dict(gates),strategies=a.by_strategy,transitions=dict(switches),
                      firsts=agent.encoded,graded=a.score_count,prior_loss=a.loss_prior,
                      memory_loss=a.loss_raw,extra_cues_saved=a.saved_reads,closed=a.closed,
                      paired_failures=a.no_service,active=len(agent.episodes),groups=len(a.groups))
    return result


def group(job):
    scene,seed,arms,steps,periods=job
    results={m:simulate(m,scene,seed,steps,periods) for m in arms}
    if "monitor" in results and "mute" in results:
        check(results["monitor"]["actions"]==results["mute"]["actions"],"monitor changed action")
    return dict(seed=seed,scene=scene,arms=results)


def pct(a,f):
    p=(len(a)-1)*f
    i=floor(p)
    return a[i]+(p-i)*(a[i+1]-a[i])


def summary(rows,periods=False):
    arms=LONG if periods else ARMS
    seeds=LSEEDS if periods else SEEDS
    steps=10000 if periods else STEPS
    paired={(r["seed"],r["scene"]):r["arms"] for r in rows}
    check(len(paired)==len(rows)==len(seeds)*3,"sample")
    check(all(set(paired[k,s])==set(arms) for k in seeds for s in SCENES),"arms")
    table={}
    for scene in (*SCENES,"all"):
        sub=[r["arms"] for r in rows if r["scene"]==scene or scene=="all"]
        table[scene]={}
        for m in arms:
            group=[r[m] for r in sub]
            agg={k:fmean(r[k] for r in group) for k in group[0] if type(group[0][k]) in (int,float)}
            if m not in RIVALS:
                agg["strategies"]={k:sum(r["strategies"][k] for r in group)
                                   for k in ("economy","common","contrast")}
                agg["gates"]=dict(sum((Counter(r["gates"]) for r in group),Counter()))
                agg["peak_read_max"]=max(r["peak_read"] for r in group)
                agg["peak_paid_max"]=max(r["peak_paid"] for r in group)
            if periods:
                agg["periods"]=[{k:fmean(r["periods"][i][k] for r in group)
                                for k in group[0]["periods"][i]} for i in range(10)]
            table[scene][m]=agg
    result=dict(steps=steps,worlds=len(rows),arms=arms,actions=steps*len(rows)*len(arms),means=table)
    if periods:
        return result
    rng=Random(2169991)
    resamples=[[rng.randrange(len(seeds)) for k in seeds] for _ in range(DRAWS)]
    primary={}
    exploratory={}
    for m in RIVALS+ABLATE:
        comp={}
        for y in ("gap","severe"):
            per=[fmean(paired[k,s]["adaptive"][y]-paired[k,s][m][y] for s in SCENES)
                 for k in seeds]
            boots=sorted(sum(per[j] for j in rep)/len(seeds) for rep in resamples)
            alpha=.0025 if m in RIVALS else .025
            lo,hi=pct(boots,alpha),pct(boots,1.-alpha)
            comp[y]=dict(delta=fmean(per),interval=[lo,hi],better_seeds=sum(v<0 for v in per))
            if m in RIVALS:
                comp[y]["pass"]=hi<0 if y=="gap" else hi<=.01
        comp["worlds_different"]=sum(v["adaptive"]["actions"]!=v[m]["actions"] for v in paired.values())
        (primary if m in RIVALS else exploratory)[m]=comp
    ratio=table["all"]["adaptive"]["reads"]/table["all"]["full"]["reads"]
    passed=sum(primary[m][y]["pass"] for m in RIVALS for y in ("gap","severe"))
    result.update(primary=primary,diagnostics=exploratory,read_ratio=ratio,
                  tests_passed=passed,replace=bool(passed==10 and ratio<=.25))
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--long",action="store_true")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    steps=10000 if a.long else STEPS
    seeds=LSEEDS if a.long else SEEDS
    arms=LONG if a.long else ARMS
    tasks=[(s,k,arms,steps,a.long) for k in seeds for s in SCENES]
    name="life" if a.long else "main"
    rows=[]
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(group,tasks),1):
            rows.append(r)
            if i%6==0 or a.long: print(name,i,len(tasks),flush=True)
    content=summary(rows,a.long)
    (a.out/(name+"216.jsonl")).write_text("".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n" for r in rows))
    (a.out/(name+"216.json")).write_text(json.dumps(content,sort_keys=True,allow_nan=False,indent=2)+"\n")
    print(content["actions"],content.get("replace","long"),flush=True)


if __name__=="__main__":
    main()
