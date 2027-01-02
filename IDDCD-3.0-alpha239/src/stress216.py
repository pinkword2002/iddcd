"""Follow-up to the eight counterexamples. See stress_plan216.md.

No prior result files or main benchmark imports. Only the exogenous phase
schedule is reused. Each controller sees its own public observations.
"""
from collections import Counter, deque
from hashlib import sha256
from math import floor
from random import Random
from statistics import fmean
import json

from audit216 import schedule
from mind215 import Individual215
from mind216 import Individual216
from rival216 import Rival216
from scenes214 import Habitat214

SEEDS=range(2168500,2168524)
STEPS=768
STAGES=("open","local","all","recovery")
COUNTS=("first","trial","both_failed","short_retry","immediate","short_miss",
        "short_both_failed","press_without_service")


def require(ok, *detail):
    if not ok:
        raise AssertionError(detail)


class Hold12(Individual216):
    """One change only: make all completed two-press failures cool off for 12."""
    def receive(self,r):
        super().receive(r)
        if self.last["kind"]=="trial" and not any(r.intake):
            self.hold[r.site]=self.t+12


ARMS={"adaptive":Individual216, "base":lambda s:Individual215(s,mode="base"),
      "full":lambda s:Individual215(s,mode="full"), "rival":Rival216,
      "mute":lambda s:Individual216(s,mode="mute"), "hold12":Hold12}


def run(seed, phases, arm):
    a=ARMS[arm](714)
    w=Habitat214(seed,"clean")
    stage={k:Counter() for k in STAGES}
    paid=deque()
    actions=bytearray()
    last_pair={}
    retry=None
    streak=worst=total=high=tokens=calls=0
    for step,(phase,blocked) in enumerate(phases,1):
        row=stage[phase]
        o,d,rates=w.public,w.gaps,w.rates
        w._fault=o.site in blocked
        act=a.decide(o,d)
        info=a.last
        actions.append(act)
        v=info["tokens"]
        require(info["expanded"]<=6 and info["valued"]<=7 and info["calls"]<=1
                and not a.scanned, "decision budget",arm,seed,step)
        tokens+=v
        calls+=info["calls"]
        if o.meter is not None and o.ready:
            require(act==4+o.meter,"ignored paid observation")
        if act==6:
            paid.append(step)
            while paid[0]<=step-32:
                paid.popleft()
            require(len(paid)<=2,"paid budget")
            row["paid"]+=1
        trial=info["kind"]=="trial"
        require(trial==(retry is not None),"unfulfilled commitment",step)
        if trial:
            require(retry[:2]==(o.site,9-act),"wrong alternate")
        if act in (4,5):
            require(o.ready,"unavailable service")
        r=w.step(act,v)
        require((r.action,r.serial,r.site)==(act,step,o.site),"receipt mismatch")
        expense=(.0013*(act in (1,2,3))+.003*(act in (4,5))+.009*(act==6)+.000012*v,
                 .008*o.weather,0.,0.,.005*(o.help==1))
        require(r.expense==expense,"unpriced action")
        gaps=tuple(min(1.,max(0.,x+y+c-b)) for x,y,c,b in
                   zip(d,rates,expense,r.intake,strict=True))
        require(r.gaps==gaps,"wrong need accounting")
        gap=sum(gaps)/5
        severe=int(max(gaps)>=.75)
        total+=gap
        high+=severe
        streak=streak+1 if severe else 0
        worst=max(streak,worst)
        row["ticks"]+=1
        row["sum"]+=gap
        row["high"]+=severe
        if act in (4,5):
            miss=not any(r.intake)
            row["press_without_service"]+=miss
            if trial:
                row["trial"]+=1
                if miss:
                    row["both_failed"]+=1
                    row["short_both_failed"]+=retry[2]
                    last_pair[o.site]=step
                retry=None
            else:
                dt=step-last_pair.get(o.site,-100)
                short=1<=dt<=12
                row["first"]+=1
                row["short_retry"]+=short
                row["immediate"]+=dt==1
                row["short_miss"]+=short and miss
                if miss and r.after.ready:
                    retry=(o.site,act,short)
        a.receive(r)
        if trial and not any(r.intake) and arm=="hold12":
            require(a.hold.get(o.site)==step+12,"intervention failed")
    require(a.t==STEPS and a.tokens==tokens and a.calls==calls,"episode budget")
    counts={k:sum(r[k] for r in stage.values()) for k in COUNTS}
    require(counts["first"]==a.models.n==a.encoded,"learning from invalid outcomes")
    require(counts["both_failed"]==a.backoffs,"backoff condition")
    require(sum(r["paid"] for r in stage.values())==a.queries,"unpaid query")
    if arm in ("base","full","hold12"):
        require(counts["short_retry"]==0,"reentered before expiry",arm)
    detail={}
    for name,r in stage.items():
        require(r["ticks"]>0,"missing phase")
        detail[name]=dict(ticks=r["ticks"],gap=r["sum"]/r["ticks"],severe=r["high"]/r["ticks"],
                          **{k:r[k] for k in COUNTS})
    return dict(gap=total/STEPS,severe=high/STEPS,longest=worst,reads=a.queries215,
                tokens=tokens,paid=a.queries,**counts,phase=detail,
                actions_sha256=sha256(actions).hexdigest())


def q(ordered,p):
    k=p*(len(ordered)-1)
    i=floor(k)
    return ordered[i]+(k-i)*(ordered[i+1]-ordered[i])


def records():
    for s in SEEDS:
        phases=schedule(s)
        require(len(phases)==STEPS,"wrong schedule")
        yield dict(seed=s,arms={arm:run(s,phases,arm) for arm in ARMS})


def summarize(rows):
    require([r["seed"] for r in rows]==list(SEEDS),"missing paired world")
    metrics=("gap","severe","longest","reads","tokens","paid",*COUNTS)
    means={arm:{k:fmean(r["arms"][arm][k] for r in rows) for k in metrics} for arm in ARMS}
    stages={arm:{p:{k:fmean(r["arms"][arm]["phase"][p][k] for r in rows)
                    for k in ("ticks","gap","severe",*COUNTS)} for p in STAGES} for arm in ARMS}
    rng=Random(2168530)
    draws=[tuple(rng.randrange(len(rows)) for _ in rows) for _ in range(10000)]
    pairs={}
    for arm in ARMS:
        if arm=="adaptive":
            continue
        out=pairs[arm]={}
        for k in ("gap","severe","longest","short_retry","short_both_failed","both_failed"):
            d=[r["arms"]["adaptive"][k]-r["arms"][arm][k] for r in rows]
            reps=sorted(sum(d[i] for i in sample)/len(rows) for sample in draws)
            m=out[k]=dict(delta=fmean(d),higher=sum(x>0 for x in d),
                          lower=sum(x<0 for x in d),tie=d.count(0),
                          ci95=[q(reps,.025),q(reps,.975)])
            if arm in ("base","full") and k in ("gap","severe"):
                m["ci9875"]=[q(reps,.00625),q(reps,.99375)]
    repeated=all(pairs[arm]["gap"]["ci9875"][0]>0. for arm in ("base","full"))
    return dict(means=means,phase=stages,adaptive_minus=pairs,gap_disadvantage_repeated=repeated)


def study():
    rows=list(records())
    return dict(steps=STEPS,worlds=len(rows),arms=list(ARMS),
                actions=STEPS*len(rows)*len(ARMS),resamples=10000,bootstrap_seed=2168530,
                summary=summarize(rows),records=rows)


if __name__=="__main__":
    print(json.dumps(study(),sort_keys=True,indent=2,allow_nan=False))
