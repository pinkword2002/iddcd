"""Follow-up after the adverse audit. This module is never imported by the frozen policy."""
import argparse
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean

from audit216 import check_cost, schedule
from bench216 import SCENES, new_agent, check, pct
from mind216 import Individual216
from scenes214 import Habitat214
from shift216 import Shift216
from stress216 import Hold12

HERE=Path(__file__).resolve().parent
SEEDS=tuple(range(2169000,2169032))
TASKS=SCENES+("outage","reversal")
POLICIES=("adaptive","base","full","recent","rival","hold3","hold12","backoff","backoff_mute")
COMPARED=("adaptive","hold12","full")
STEPS=768


class Hold3(Individual216):
    def receive(self,r):
        super().receive(r)
        if self.last["kind"]=="trial" and not any(r.intake) and not self.locked:
            self.hold[r.site]=self.t+3


class Backoff216(Individual216):
    """Cooldown learned only from closed attempts, per station and epoch.

    Silence from an unchosen station never counts as either outcome. Gaps in
    sampling longer than 64 ticks invalidate the failure streak on next use.
    """
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.streaks={}

    def enter(self):
        super().enter()
        self.streaks.clear()

    def receive(self,r):
        super().receive(r)
        if self.locked:
            return
        if any(r.intake):
            self.streaks.pop(r.site,None)
        elif self.last["kind"]=="trial":
            prior,at=self.streaks.get(r.site,(0,self.t))
            count=1 if self.t-at>64 else min(4,prior+1)
            self.streaks[r.site]=(count,self.t)
            wait=3*2**(count-1)
            self.hold[r.site]=max(self.hold.get(r.site,0),self.t+wait)


def make(policy):
    if policy=="backoff_mute":
        return Backoff216(mode="mute")
    if policy=="backoff":
        return Backoff216()
    if policy=="hold3":
        return Hold3()
    if policy=="hold12":
        return Hold12()
    return new_agent(policy)


def one(seed,task,policy):
    w=(Shift216(seed,"changed") if task=="reversal" else
       Habitat214(seed,"clean" if task=="outage" else task))
    shocks=schedule(seed) if task=="outage" else None
    a=make(policy)
    paid=deque(maxlen=32)
    reads=deque(maxlen=32)
    total=high=services=streak=longest=immediate=failures=previous=0
    recent_failure=None
    actions=bytearray()
    waits=Counter()
    firsts=0
    for i in range(STEPS):
        if shocks is not None:
            w._fault=w.site in shocks[i][1]
        o,d,rates=w.public,w.gaps,w.rates
        act=a.decide(o,d)
        trial=a.last["kind"]=="trial"
        first=act in (4,5) and not trial
        firsts+=first
        immediate+=int(first and o.site==recent_failure)
        paid.append(int(act==6))
        reads.append(a.queries215-previous)
        previous=a.queries215
        check(a.last["expanded"]<=6 and a.last["valued"]<=7 and
              a.last["calls"]<=1 and sum(paid)<=2 and not a.scanned,"budget")
        if isinstance(a,Individual216):
            check(sum(reads)<=10 and len(a.refs)<=4 and reads[-1]<=1,"memory budget")
        r=w.step(act,a.last["tokens"])
        value,severe=check_cost(o,d,rates,act,a.last["tokens"],r)
        a.receive(r)
        actions.append(act)
        total+=value
        high+=severe
        streak=streak+1 if severe else 0
        longest=max(longest,streak)
        services+=any(r.intake)
        recent_failure=None
        if trial and not any(r.intake):
            failures+=1
            recent_failure=o.site
            delay=max(0,a.hold.get(o.site,0)-a.t)
            waits[delay]+=1
            if policy=="hold12":
                check(delay==12,"changed long pause")
            if policy=="hold3":
                check(delay==3,"changed short pause")
            if isinstance(a,Backoff216):
                check(delay in (3,6,7,12,24),"unrecognized pause")
    if policy in ("hold3","hold12","backoff","backoff_mute"):
        check(not immediate,"unhonored pause")
    check(firsts==a.encoded,"wrong feedback count")
    return dict(gap=total/STEPS,severe=high/STEPS,longest=longest,firsts=firsts,
                service=services/STEPS,failures=failures,immediate=immediate,
                reads=previous,paid=a.queries,calls=a.calls,waits=dict(waits),
                commands=sha256(actions).hexdigest())


def run(job):
    seed,task=job
    return dict(seed=seed,task=task,arms={m:one(seed,task,m) for m in POLICIES})


def summarize(rows):
    check([(r["seed"],r["task"]) for r in rows]==[(k,s) for k in SEEDS for s in TASKS],"schedule")
    check(all(set(r["arms"])==set(POLICIES) for r in rows),"arms")
    table={}
    for name in TASKS+("all",):
        table[name]={}
        for m in POLICIES:
            rr=[r["arms"][m] for r in rows if name=="all" or name==r["task"]]
            table[name][m]={k:fmean(v[k] for v in rr) for k in rr[0] if k not in ("waits","commands")}
    rng=Random(2169571)
    reps=[[rng.randrange(len(SEEDS)) for _ in SEEDS] for _ in range(12000)]
    comparisons={}
    for m in COMPARED:
        comparisons[m]={}
        for key in ("gap","severe"):
            v=[fmean(r["arms"]["backoff"][key]-r["arms"][m][key] for r in rows if r["seed"]==k)
               for k in SEEDS]
            boot=sorted(sum(v[i] for i in sample)/len(SEEDS) for sample in reps)
            ci=[pct(boot,.025/6),pct(boot,1.-.025/6)]
            comparisons[m][key]=dict(delta=fmean(v),interval=ci,lower=sum(x<0 for x in v),passed=ci[1]<0)
    return dict(worlds=len(rows),steps=STEPS,actions=STEPS*len(rows)*len(POLICIES),
                means=table,backoff_minus=comparisons,
                joint_support=all(v["passed"] for group in comparisons.values() for v in group.values()))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=2)
    opts=p.parse_args()
    opts.out.mkdir(parents=True,exist_ok=True)
    jobs=[(k,s) for k in SEEDS for s in TASKS]
    with ProcessPoolExecutor(opts.jobs) as pool:
        rows=[]
        for j,r in enumerate(pool.map(run,jobs),1):
            rows.append(r)
            if j%20==0:
                print("retry",j,len(jobs),flush=True)
    result=summarize(rows)
    (opts.out/"retry216.jsonl").write_text("".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n"
                                                   for r in rows))
    (opts.out/"retry216.json").write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(result["actions"],result["joint_support"])


if __name__=="__main__":
    main()
