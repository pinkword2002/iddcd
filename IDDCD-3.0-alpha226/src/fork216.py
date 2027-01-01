"""Paired interventions on whole pre-action states. No alternative reaches the agent."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
from statistics import fmean

from bench216 import SCENES, check, simulate
from mind216 import Individual216
from scenes214 import Habitat214

STEPS = 896
HORIZON = 12
FORKS = tuple(range(2162100,2162112))
PRICE = tuple(range(2162200,2162212))
CLASSES = ("value","cost","bounded")
FEES = ("cheap","adaptive","expensive")
HERE = Path(__file__).resolve().parent


def stratum(trace):
    if not trace["eligible"]:
        return None
    if trace["gain"] > trace["price"]:
        return "value"
    return "cost" if trace["opportunity"] > 0 else "bounded"


def schedule(seed,scene):
    """Determine eligibility BEFORE each feedback. Never filter on future outcomes."""
    w=Habitat214(seed,scene)
    a=Individual216()
    counts=Counter()
    queries=Counter()
    sample={}
    for n in range(1,STEPS+1):
        act=a.decide(w.public,w.gaps)
        t=a._trace
        group=stratum(t)
        if group:
            counts[group]+=1
            queries[group]+=t["read"]
            if group!="bounded" or counts[group]%16==1:
                sample[n]=(group,t["probe"],t["read"],t["gain"],t["price"],act)
        a.receive(w.step(act,a.last["tokens"]))
    check(sum(queries.values())==a.queries215,"ineligible query")
    return sample,dict(counts),dict(queries)


def branch(original,world,force):
    # Only an immutable replay bank is shared. All learning and RNGs are copied.
    a=deepcopy(original,{id(original.port.bank):original.port.bank})
    w=deepcopy(world)
    total=high=0
    commands=[]
    before=a.queries215
    for offset in range(HORIZON):
        act=a.decide(w.public,w.gaps,intervention=None if offset else force)
        commands.append(act)
        r=w.step(act,a.last["tokens"])
        if offset==0:
            t=a.trace216
            check(t["gate"]=="intervention" and t["read"]==int(force=="read"),
                  "invalid read intervention")
            forecast=None
            if t["read"] and a.refs and act in (4,5) and a.last["kind"]!="trial":
                b,=a.bindings
                failure=int(not any(r.intake))
                forecast={k:(b[k]-failure)**2 for k in ("prior","proposal","used")}
        a.receive(r)
        total+=sum(r.gaps)/5
        high+=int(max(r.gaps)>=.75)
    return dict(first=commands[0],path=commands,gap=total/HORIZON,severe=high/HORIZON,
                reads=a.queries215-before),t,forecast


def pair(a,w,n,tag):
    group,probe,natural_read,gain,price,factual=tag
    yes,t,forecast=branch(a,w,"read")
    no,q,_=branch(a,w,"skip")
    check(stratum(t)==stratum(q)==group and t["price"]==q["price"]==price and
          t["gain"]==q["gain"]==gain and t["margin"]==q["margin"],"different pre-state")
    check((yes if natural_read else no)["first"]==factual,"counterfactual drift")
    changed=yes["first"]!=no["first"]
    check(changed==t["reversal"],"stated crossing",n)
    if t["margin"]>t["bound"]:
        check(not changed,"linear bound failed",n)
    return dict(n=n,group=group,probe=probe,margin=t["margin"],bound=t["bound"],
                gain=gain,price=price,blocked=t["blocked"],reasons=t["reasons"],
                acted=t["applied"],forecast=forecast,changed=changed,
                path_changed=yes["path"]!=no["path"],read=yes,skip=no)


def world(job):
    k,scene=job
    targets,counts,queries=schedule(k,scene)
    a=Individual216()
    w=Habitat214(k,scene)
    items=[]
    for n in range(1,STEPS+1):
        if n in targets:
            items.append(pair(a,w,n,targets[n]))
        act=a.decide(w.public,w.gaps)
        if n in targets:
            tr=a._trace
            check(targets[n]==(stratum(tr),tr["probe"],tr["read"],tr["gain"],tr["price"],act),
                  "contaminated factual run")
        a.receive(w.step(act,a.last["tokens"]))
    check(a.queries215==sum(queries.values()),"contaminated call counter")
    return dict(seed=k,scene=scene,eligible=counts,queries=queries,samples=items)


def pricing(job):
    k,s=job
    fields=("reads","gap","severe","paid","peak_read","reversal","calls")
    def cost(m):
        trial=simulate(m,s,k,STEPS)
        return {f:trial[f] for f in fields}
    return dict(seed=k,scene=s,policies={m:cost(m) for m in FEES})


def delta(row,field):
    return row["read"][field]-row["skip"][field]


def group_stats(data):
    items=[r for seq in data for r in seq]
    if not items:
        return dict(count=0)
    by_seed={}
    for metric in ("gap","severe","reads"):
        values=[fmean(delta(r,metric) for r in seq) for seq in data if seq]
        by_seed[metric]=dict(mean=fmean(values),seeds=len(values),
                             negative=sum(x<0 for x in values),positive=sum(x>0 for x in values))
    forecasts=[r["forecast"] for r in items if r["forecast"] is not None]
    return dict(count=len(items),first_changed=sum(r["changed"] for r in items),
                path_changed=sum(r["path_changed"] for r in items),
                strict_bound=sum(r["bound"]<r["margin"] for r in items),
                blocked=sum(r["blocked"] for r in items),applied=sum(r["acted"] for r in items),
                probe=sum(r["probe"] for r in items),
                better=sum(delta(r,"gap")<0 for r in items),worse=sum(delta(r,"gap")>0 for r in items),
                per_seed_difference=by_seed,forecasts=len(forecasts),
                observed_mse={k:fmean(r[k] for r in forecasts) for k in forecasts[0]} if forecasts else {})


def summarize(records,prices):
    result={}
    for data,seeds in ((records,FORKS),(prices,PRICE)):
        check([(r["seed"],r["scene"]) for r in data]==[(k,s) for k in seeds for s in SCENES],
              "incomplete replication")
    total=0
    for label in CLASSES:
        groups=[[item for r in records if r["seed"]==k for item in r["samples"]
                 if item["group"]==label] for k in FORKS]
        info=group_stats(groups)
        info["eligible"]=sum(r["eligible"].get(label,0) for r in records)
        info["natural_reads"]=sum(r["queries"].get(label,0) for r in records)
        total+=info["count"]
        result[label]=info
    for r in records:
        counts=Counter(x["group"] for x in r["samples"])
        for label in CLASSES:
            n=r["eligible"].get(label,0)
            check(counts[label]==((n+15)//16 if label=="bounded" else n),"sampling")
        for x in r["samples"]:
            check((x["gain"]>x["price"])==(x["group"]=="value"),"price class")
            check(len(x["read"]["path"])==len(x["skip"]["path"])==HORIZON,"wrong span")
            check(x["read"]["first"]==x["read"]["path"][0] and x["skip"]["first"]==x["skip"]["path"][0],
                  "first command")
            check(x["changed"]==(x["read"]["first"]!=x["skip"]["first"]) and
                  x["path_changed"]==(x["read"]["path"]!=x["skip"]["path"]),"differences")
            check(x["margin"]<=x["bound"] or not x["changed"],"violated bound")
    fee_result={m:{f:fmean(r["policies"][m][f] for r in prices)
                   for f in prices[0]["policies"][m]} for m in FEES}
    return dict(groups=result,forks=total,paired_steps=2*HORIZON*total,step_horizon=HORIZON,
                factual_steps=STEPS*len(records),price_steps=STEPS*len(prices)*len(FEES),
                price_means=fee_result)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=1)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        records=[]
        for i,row in enumerate(pool.map(world,[(k,s) for k in FORKS for s in SCENES]),1):
            records.append(row)
            if i%6==0:
                print("forks",i,flush=True)
        prices=list(pool.map(pricing,[(k,s) for k in PRICE for s in SCENES]))
    info=summarize(records,prices)
    for name,data in (("fork",records),("price",prices)):
        (args.out/(name+"216.jsonl")).write_text("".join(
            json.dumps(r,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n" for r in data))
    (args.out/"fork216.json").write_text(json.dumps(info,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(info["forks"])


if __name__=="__main__":
    main()
