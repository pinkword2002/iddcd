"""Identical-history timing challenge. Experimental road state is evaluator-only."""
from argparse import ArgumentParser
from collections import Counter, defaultdict, deque
from dataclasses import asdict
from hashlib import sha256
from itertools import combinations
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

from audit218 import (BLOCKS, SPAN, STEPS, WARM, Ledger, Shock, calendar,
                      check_sources, clone, forecast, record_calls, require)
from mind218 import Individual218
from prev212 import Habitat212, MOVES212, SITES212


HERE = Path(__file__).resolve().parent
PLAN = "3dff3af3a52dd09c062453e3715a73838968c051bd1b0bc948b39e2476fffeec"
SEEDS = tuple(range(2188600, 2188632))
NAMES = ("open", "brief", "sustained")
REPS, RNG = 20000, 2188899
INDEX = {s:i for i,s in enumerate(SITES212)}


def sources():
    check_sources()
    require(sha256((HERE / "limit_plan218.md").read_bytes()).hexdigest() == PLAN,
            "changed plan")


def digest(r):
    return sha256(json.dumps(asdict(r), sort_keys=True, separators=(",",":"),
                              allow_nan=False).encode()).hexdigest()


def revise(cdf, h, action, site, after):
    """Only the actual first action and observed displacement can change this score."""
    return cdf[h-2] if action in MOVES212 and site == after else cdf[h-1]


def floor_loss(labels, classes):
    """Best attainable in each indistinguishable set, evaluated with oracle labels."""
    groups = defaultdict(list)
    for y,c in zip(labels,classes,strict=True):
        groups[c].append(y)
    # For m rows and k positives in a class, minimum RSS is k(m-k)/m.
    return fsum(sum(z)*(len(z)-sum(z))/len(z) for z in groups.values()) / len(labels)


def rollout(state, plan, calls, proposal, blocked_steps):
    """Commit only to skipping at the first opportunity. Time and costs still accrue."""
    a,w,bill = state
    h = proposal["deadline"]
    require(0 <= blocked_steps < h, "invalid blocking duration")
    path, draws = [], []
    adjusted = None
    for i in range(h):
        gate = Shock(plan[w.t].blocked, i < blocked_steps)
        x = bill.tick(a, w, gate, calls, force=False if i == 0 else None)
        r = x.receipt
        if i == 0:
            require(x.timing == dict(proposal,chosen=False) and x.offer and not x.started,
                    "intervention changed timing inputs")
            adjusted = revise(x.timing["cdf"],h,r.action,r.site,r.after.site)
        else:
            require(not x.offer and not x.started, "unexpected check in six-step lockout")
        require(a.timing218.until == proposal["start"] + 5, "refractory window drift")
        path.append(x)
        draws.append(w.draw)
    origin = path[0].receipt.site
    first = path[0].receipt
    events = [x.receipt for x in path]
    require(all(r.serial == proposal["start"] + i for i,r in enumerate(events)),
            "observation clock")
    rec = dict(actions="".join(str(r.action) for r in events),
               sites=[INDEX[origin]]+[INDEX[r.after.site] for r in events],
               closed="".join(str(int(x.closed)) for x in path),
               hits="".join(str(int(any(r.intake))) for r in events),
               first_receipt=digest(first), expenses=[r.expense[0] for r in events],
               updated=adjusted)
    return rec,path,draws


def compare(snapshot,plan,calls,observed):
    proposal = observed.timing
    f = forecast(proposal)
    h = f["deadline"]
    tick = observed.receipt.serial
    require(tick == proposal["start"] and snapshot[1].t == tick-1,
            "snapshot must precede the opportunity")
    # All forks get the same complete state, including both random streams.
    branches = [rollout(clone(*snapshot),plan,calls,proposal,n) for n in (0,1,h-1)]
    require(branches[0][2] == branches[1][2] == branches[2][2],
            "unequal exogenous random numbers")
    for (_,a,_),(_,b,_) in combinations(branches,2):
        for x,y in zip(a,b,strict=True):
            r,s = x.receipt,y.receipt
            # Equal prefixes must imply equal commands and equal charges. The only
            # possible first divergence is a movement which no longer succeeds.
            require((x.offer,x.started,x.timing,r.site,r.action,r.expense)==
                    (y.offer,y.started,y.timing,s.site,s.action,s.expense),
                    "road state leaked before observation")
            if r != s:
                require(r.action in MOVES212 and r.after.site != s.after.site and
                        r.gaps == s.gaps and r.intake == s.intake,"impossible first divergence")
                break
    require(branches[1][1][0] == branches[2][1][0],"different first blocked receipt")
    if h == 2:
        require(branches[1][1] == branches[2][1],"same one-step gate must match exactly")
    row = dict(tick=tick,chosen=observed.started,**f,
               paths={k:x[0] for k,x in zip(NAMES,branches,strict=True)})
    return row,branches[0][1]


def experiment(seed):
    a = Individual218(714,stream=seed+100)
    w = Habitat212(seed,"pristine")
    plan = [Shock(x.blocked,False) for x in calendar(seed,"adjacent",w.law)]
    bill = Ledger()
    rows,actions,offers = [],bytearray(),[]
    # Only an originally declined invitation should equal the open-road skip fork.
    expected = deque()
    last = -1
    failed = False
    with record_calls() as calls:
        for t,service in enumerate(plan):
            segment,j = divmod(t-WARM,SPAN)
            eligible = 0<=segment<BLOCKS and j<36 and last!=segment
            before = clone(a,w,bill) if eligible and failed else None
            x = bill.tick(a,w,service,calls)
            actions.append(x.receipt.action)
            if x.offer:
                offers.append(t+1)
            if eligible and x.offer:
                require(before is not None and not expected,"invalid invitation")
                row,path = compare(before,plan,calls,x)
                rows.append(row)
                if not x.started:
                    expected.extend(path)
                last = segment
            if expected:
                require(expected.popleft()==x,"unblocked factual trajectory changed")
            failed = x.double_miss
    require(not expected and len(actions)==STEPS,"truncated main trajectory")
    return dict(seed=seed,actions_sha256=sha256(actions).hexdigest(),offers=offers,
                opportunities=rows,totals=dict(bill.bill.counts))


def analyze(row):
    h,cdf = row["deadline"],row["cdf"]
    require(2 <= h <= 6 and len(cdf)==6 and cdf[0]==0 and
            sorted(cdf)==list(cdf) and cdf[-1]<=1 and .1<=row["p"]<=.9 and
            set(row["paths"])==set(NAMES),"invalid pre-action forecast")
    labels, signatures, changes, success, after = [], [], [], [], []
    first = None
    for j,arm in enumerate(NAMES):
        path = row["paths"][arm]
        sites,act = path["sites"],path["actions"]
        require(len(act)==len(path["closed"])==len(path["hits"])==len(path["expenses"])==h
                and len(sites)==h+1 and all(0<=s<20 for s in sites) and
                set(act)<=set("0123456") and set(path["closed"]+path["hits"])<=set("01"),
                "invalid trajectory")
        token = sites[0],act[0],path["expenses"][0]
        if first is None:
            first = token
        require(token==first,"changed first choice")
        for i,c in enumerate(act):
            moved = sites[i]!=sites[i+1]
            require(moved == (int(c) in MOVES212 and i>=(0,1,h-1)[j]),"unobserved movement")
            if path["closed"][i]=="1":
                require(c in "45","unearned closure")
            if path["hits"][i]=="1":
                require(path["closed"][i]=="1","unearned success")
        def foreign(key):
            return int(any(s!=sites[0] and bit=="1"
                           for s,bit in zip(sites[:h],path[key],strict=True)))
        y = foreign("closed")
        prob = revise(cdf,h,int(act[0]),sites[0],sites[1])
        require(prob==path["updated"],"post-observation forecast")
        labels.append(y)
        success.append(foreign("hits"))
        after.append(prob)
        signatures.append(path["first_receipt"])
        changes.append((cdf[h-1]-y)**2-(prob-y)**2)
    movement = int(first[1]) in MOVES212
    require(signatures[1]==signatures[2] and (signatures[0]!=signatures[1])==movement,
            "wrong observation classes")
    require(not labels[2] and not success[2],"early closure despite blocked travel")
    if h==2:
        require(row["paths"]["brief"]==row["paths"]["sustained"],"one-step gate")
    lo0 = floor_loss(labels,[0]*3)
    lo1 = floor_loss(labels,signatures)
    loss0 = [(cdf[h-1]-y)**2 for y in labels]
    loss1 = [(p-y)**2 for p,y in zip(after,labels,strict=True)]
    require(lo1<=lo0+1e-14 and lo1<=fmean(loss1)+1e-14 and lo0<=fmean(loss0)+1e-14 and
            isclose(fmean(loss0),lo0+(cdf[h-1]-fmean(labels))**2,abs_tol=1e-14),
            "Brier envelope violated")
    return dict(h=h,first_move=movement,before=loss0,after=loss1,delta=changes,
                labels=labels,hits=success,pre=lo0,post=lo1,
                adjusted=after[1]!=cdf[h-1])


def summarize(rows,seeds=SEEDS,reps=REPS):
    require(tuple(r["seed"] for r in rows)==tuple(seeds),"seed order")
    cases,by_seed=[],[]
    for record in rows:
        offers=record["offers"]
        require(all(b-a>=6 for a,b in zip(offers,offers[1:])) and
                len(offers)==record["totals"]["offers"],"invitation clock")
        wanted=[]
        for b in range(BLOCKS):
            t = WARM+b*SPAN
            wanted.extend([x for x in offers if t<x<=t+36][:1])
        require(wanted==[z["tick"] for z in record["opportunities"]],"selective sampling")
        batch = [analyze(r) for r in record["opportunities"]]
        require(batch,"empty seed has no estimable bound")
        cases.extend(batch)
        by_seed.append(batch)
    counts=[len(g) for g in by_seed]
    rng=Random(RNG)
    draws=[[rng.randrange(len(rows)) for _ in rows] for __ in range(reps)]
    den=[sum(counts[i] for i in ids) for ids in draws]
    metrics={}
    for j,arm in enumerate((*NAMES,"mixture")):
        def take(x):
            return x[j] if j<3 else fmean(x)
        totals=[fsum(take(c["delta"]) for c in group) for group in by_seed]
        boot=[fsum(totals[i] for i in ids)/n for ids,n in zip(draws,den,strict=True)]
        ci=quantiles(boot,n=160,method="inclusive")
        metrics[arm]=dict(evidence=fmean(take(x["labels"]) for x in cases),
                          success=fmean(take(x["hits"]) for x in cases),
                          frozen=fmean(take(x["before"]) for x in cases),
                          updated=fmean(take(x["after"]) for x in cases),
                          gain=fsum(totals)/len(cases),interval=[ci[0],ci[-1]],
                          improved=ci[0]>0,harmed=ci[-1]<0)
    first_skip=sum(not x["chosen"] for r in rows for x in r["opportunities"])
    return dict(steps=STEPS*len(rows),extra_steps=sum(x["h"]*3 for x in cases),
                n=len(cases),empty=BLOCKS*len(rows)-len(cases),factual_replays=first_skip,
                first_move=sum(x["first_move"] for x in cases),
                changed_after_block=sum(x["adjusted"] for x in cases),
                by_deadline=dict(Counter(str(x["h"]) for x in cases)),
                label_patterns=dict(Counter("".join(map(str,x["labels"])) for x in cases)),
                irreducible_before=fmean(x["pre"] for x in cases),
                irreducible_after=fmean(x["post"] for x in cases),
                ambiguous_before=sum(x["pre"]>0 for x in cases),
                ambiguous_after=sum(x["post"]>0 for x in cases),metrics=metrics)


def main():
    parser=ArgumentParser()
    parser.add_argument("--out",type=Path,default=HERE)
    parser.add_argument("--check",action="store_true",help="audit saved rows and statistics")
    opt=parser.parse_args()
    sources()
    dst=opt.out/"limit218.json"
    if opt.check:
        data=json.loads(dst.read_bytes())
        require(data["plan"]==PLAN and data["reps"]==REPS and data["draw_seed"]==RNG
                and summarize(data["rows"])==data["results"],"saved summary")
    else:
        rows=[]
        for seed in SEEDS:
            rows.append(experiment(seed))
            print(seed,len(rows[-1]["opportunities"]),flush=True)
        data=dict(plan=PLAN,reps=REPS,draw_seed=RNG,rows=rows,results=summarize(rows))
        opt.out.mkdir(exist_ok=True,parents=True)
        dst.write_text(json.dumps(data,sort_keys=True,allow_nan=False,separators=(",",":"))+"\n")
    print(json.dumps(data["results"],sort_keys=True,indent=2))


if __name__=="__main__":
    main()
