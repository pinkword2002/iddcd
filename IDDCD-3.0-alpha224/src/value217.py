"""Joint online credit and offline matched interventions on a different cohort."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
from random import Random
from statistics import fmean

from bench217 import boot_indices, interval, static_checks, check
from benefit217 import HORIZON, FAMILIES
from mind217 import Individual217
from scenes217 import World217, SCENES
from state215 import encode_state

HERE=Path(__file__).resolve().parent
SEEDS=tuple(range(2172000,2172024))
RATES={"cross":4,"recall":6}
STEPS=1024


def jobs(seeds=SEEDS):
    coins=Random(2172514)
    design=Random(2172515)
    return [(k,s,coins.getrandbits(64),{name:design.randrange(div) for name,div in RATES.items()})
            for k in seeds for s in SCENES]


def step(a,w,force=None):
    prior=a.provisional
    o=w.public
    act=a.decide(o,w.gaps,force217=force)
    static_checks(a,a.last,act,o,prior)
    offer=a._view["offer"]
    started=a._commit217["start"] if a._commit217 else 0
    verified=a.checked217
    r=w.step(act,a.last["tokens"])
    a.receive(r)
    return dict(cmd=act,gap=sum(r.gaps)/5.,high=max(r.gaps)>=.75,offer=offer,receipt=r,
                checked=started if a.checked217>verified else 0,site=r.site,
                opportunity=bool(a._judgment217))


def branch(a,w,n,allow):
    # The module-global immutable bank is shared. Both actors, environments,
    # streams, decisions and remaining opportunities are otherwise independent.
    x,y=deepcopy((a,w),{id(a.port.bank):a.port.bank})
    origin=y.site
    events=[step(x,y,allow if j==0 else None) for j in range(HORIZON)]
    outcome=x.benefit.last
    check(outcome["chosen"]==allow and outcome["start"]==n and outcome["stop"]==n+11,
          "assignment and outcome window")
    chosen=events[0]["offer"]
    stats=dict(commands=[e["cmd"] for e in events],losses=[e["gap"] for e in events],
               severe=sum(e["high"] for e in events)/HORIZON,
               gap=fmean(e["gap"] for e in events),
               alternate=any(e["opportunity"] and e["site"]!=origin for e in events),
               confirmed=any(e["checked"]==n for e in events),reads=x.queries215-a.queries215,
               paid=x.queries-a.queries,cross=x.benefit.starts["cross"]-a.benefit.starts["cross"])
    return chosen,stats,events


def matched(a,w,n,actual):
    before=encode_state((a,w))
    options={}
    for label,allow in (("start",True),("skip",False)):
        proposal,result,events=branch(a,w,n,allow)
        check(proposal==dict(actual[0]["offer"],chosen=allow),"allocation changed predecision state")
        if actual[0]["offer"]["chosen"]==allow:
            check(events==actual,"factual fork diverged",n)
        options[label]=result
    check(before==encode_state((a,w)),"fork changed history")
    yes,no=options["start"],options["skip"]
    return dict(n=n,**options,delta=no["gap"]-yes["gap"],
                first_changed=yes["commands"][0]!=no["commands"][0],
                path_changed=yes["commands"]!=no["commands"])


def sample(rows,offsets,steps):
    counts=Counter()
    targets=[]
    for x in rows:
        k=x["kind"]
        if x["start"]+HORIZON-1<=steps and counts[k]%RATES[k]==offsets[k]:
            targets.append(x["start"])
        counts[k]+=1
    return targets


def run_world(job,steps=STEPS):
    seed,scene,stream,offsets=job
    def restart():
        return Individual217(714,stream=stream),World217(seed,scene)
    a,w=restart()
    events=[]
    trials=[]
    for n in range(1,steps+1):
        evt=step(a,w)
        events.append(evt)
        if evt["offer"]:
            trials.append(dict(**evt["offer"],scope=a._view["scope"]["label"]))
        if a.benefit.last:
            forecast=a.benefit.last
            start=forecast["start"]
            r=events[start-1]["offer"]
            check(r and all(forecast[k]==v for k,v in r.items()),"lost offer")
            event=next(x for x in reversed(trials) if x["start"]==start)
            event.update(reward=forecast["reward"],gamma=forecast["gamma"])
    schedule=set(sample(trials,offsets,steps))
    a,w=restart()
    pairs=[]
    for n in range(1,steps+1):
        if n in schedule:
            pairs.append(matched(a,w,n,events[n-1:n-1+HORIZON]))
        check(step(a,w)==events[n-1],"replay differs")
    data=dict(seed=seed,scene=scene,stream=stream,offsets=offsets,
              trials=trials,pairs=pairs,actions=sha256(bytes(e["cmd"] for e in events)).hexdigest(),
              losses=[e["gap"] for e in events])
    validate(data,steps)
    return data


def validate(row,steps):
    seen={}
    check(len(row["losses"])==steps,"bad duration")
    coin=Random("IDDCD217/benefit/"+str(row["stream"]))
    for x in row["trials"]:
        n=x["start"]
        check(n not in seen and n<=steps and n>max(seen,default=0),"duplicate opportunity")
        seen[n]=x
        a,p=x["chosen"],x["p"]
        check(.1<=p<=.9 and a==(coin.random()<p),"unreproducible assignment")
        if n>1:
            check(row["losses"][n-2]==x["initial"],"pre-action gap")
        if n+HORIZON-1>steps:
            check("gamma" not in x and "reward" not in x,"invented outcome")
            continue
        observed=x["initial"]-sum(row["losses"][n-1:n+11])/HORIZON
        independent=(int(a)-p)*(observed-(1-p)*x["m1"]-p*x["m0"])/(p*(1.-p))
        check(isclose(observed,x["reward"],rel_tol=0.,abs_tol=2e-14) and
              isclose(x["gamma"],independent,rel_tol=0.,abs_tol=2e-14),
              "actual reward reconstruction")
    check(sample(row["trials"],row["offsets"],steps)==[p["n"] for p in row["pairs"]],
          "selective intervention")
    for pair in row["pairs"]:
        n=pair["n"]
        x=seen[n]
        yes,no=pair["start"],pair["skip"]
        real=yes if x["chosen"] else no
        check(real["losses"]==row["losses"][n-1:n+11],"actual losses")
        for label,v in (("start",yes),("skip",no)):
            check(len(v["commands"])==len(v["losses"])==HORIZON and
                  fmean(v["losses"])==v["gap"] and 0<=v["gap"]<=1,"fork ledger")
            if v["confirmed"]:
                check(label=="start" and x["kind"]=="cross" and v["alternate"],"false verification")
        check(no["gap"]-yes["gap"]==pair["delta"],"outcome difference")
        check((yes["commands"][0]!=no["commands"][0])==pair["first_changed"] and
              (yes["commands"]!=no["commands"])==pair["path_changed"],"change flag")


def detail(row,k):
    trials=[x for x in row["trials"] if x["kind"]==k and "gamma" in x]
    lookup={x["start"]:x for x in trials}
    paired=[p for p in row["pairs"] if p["n"] in lookup]
    scale=1000./len(row["losses"])
    result=dict(eligible=len(trials),selected=sum(x["chosen"] for x in trials),
                censored=sum(x["kind"]==k and "gamma" not in x for x in row["trials"]),
                gamma=scale*sum(x["gamma"] for x in trials),
                delta=scale*RATES[k]*sum(q["delta"] for q in paired),
                learned=scale*RATES[k]*sum((lookup[q["n"]]["p"]-lookup[q["n"]]["p0"])*q["delta"]
                                            for q in paired),
                pairs=len(paired),first_changed=sum(x["first_changed"] for x in paired),
                path_changed=sum(x["path_changed"] for x in paired),
                positive=sum(x["delta"]>0 for x in paired),negative=sum(x["delta"]<0 for x in paired),
                confirmed=sum(x["start"]["confirmed"] for x in paired),
                other_if_yes=sum(x["start"]["alternate"] for x in paired),
                other_if_no=sum(x["skip"]["alternate"] for x in paired))
    return result


def summarize(rows):
    check([(r["seed"],r["scene"],r["stream"],r["offsets"]) for r in rows]==jobs(),"sampling")
    for r in rows:
        validate(r,STEPS)
    draws=boot_indices(len(SEEDS),2179993)
    output={}
    for k in FAMILIES:
        d={(r["seed"],r["scene"]):detail(r,k) for r in rows}
        table={}
        for s in ("all",*SCENES):
            vals=[v for (_,scene),v in d.items() if s=="all" or s==scene]
            table[s]={key:(fmean(v[key] for v in vals) if key in ("gamma","delta","learned")
                           else sum(v[key] for v in vals)) for key in vals[0]}
        tests={}
        for field in ("gamma","delta","learned"):
            scores=[fmean(d[seed,scene][field] for scene in SCENES) for seed in SEEDS]
            ci=interval(scores,draws,6)
            tests[field]=dict(mean=fmean(scores),interval=ci,passed=ci[0]>0,positive=sum(v>0 for v in scores))
        output[k]=dict(table=table,tests=tests)
    pairs=sum(len(r["pairs"]) for r in rows)
    return dict(worlds=len(rows),seeds=len(SEEDS),steps=STEPS,factual_steps=len(rows)*STEPS,
                pairs=pairs,branch_steps=2*HORIZON*pairs,results=output)


def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        facts=[]
        for j,row in enumerate(pool.map(run_world,jobs()),1):
            facts.append(row)
            if j%5==0:
                print("assigned and paired",j,len(SEEDS)*len(SCENES),flush=True)
    result=summarize(facts)
    args.out.mkdir(exist_ok=True,parents=True)
    (args.out/"value217.jsonl").write_text("".join(json.dumps(r,sort_keys=True,separators=(",",":"),
                                                    allow_nan=False)+"\n" for r in facts))
    (args.out/"value217.json").write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(result["pairs"],"paired histories")


if __name__=="__main__":
    main()
