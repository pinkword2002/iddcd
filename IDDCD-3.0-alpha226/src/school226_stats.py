"""Predeclared tests of teacher identity, source allocation and downstream burden."""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from statistics import fmean
import json
from analysis225 import average, finalize, inference, resamples, movement, count_of
from check_school226 import check_one
from data219 import HERE, digest
from lab225 import readback, require
import school226 as sc

SECONDARY = (("standard","self"),("standard","timer"),("standard","sham"),
             ("anchor","self"),("quorum","self"))
STEPS = sc.N-sc.CUT


def lesson(row,checks):
    arms = row["arms"]
    ix = arms["panel"]["pre"]["selected"]
    name = "none" if ix is None else row["order"][ix]
    s = {k:count_of(e["metrics"]["S"],STEPS) for k,e in arms.items()}
    slots = [s[k] for k in sc.SLOTS]
    costs = dict(worst=max(slots),best=min(slots),score=s["panel"],
                 gap=s["panel"]-min(slots),avoidable=int(s["panel"]>min(slots)),
                 best_tie=int(s["panel"]==min(slots)),first=s["slot0"],
                 one_available=sum(v[-1] and v[-2]>0 for v in arms["panel"]["pre"]["sources"]))
    models = {}
    moves = {}
    f1 = {}
    for k,run in arms.items():
        moves[k] = movement(arms["self"]["actions"],run["actions"],STEPS)
        if k!="timer":
            node = run["pre"]["program"]
            expression = tuple(node["expr"] or ())
            stats = run["new"]["program"]
            truth = (2,0,*sc.TIMES[k]) if k in sc.TIMES else ()
            models[k] = dict(accepted=int(bool(expression)),withdraw_live=int(node["live"]),
                       unique=int(bool(expression) and node["ties"]==1),
                       exact=int(bool(truth) and truth==expression),trained=node["labels"],
                       personal=node["checked"],after_checks=stats["checked"]-node["checked"],
                       lost=int(stats["revoked"]>0),reinstated=int(stats["grants"]>1),
                       used=int(bool(stats["counts"]["used"])),uses=stats["counts"]["used"],
                       every_mask=int(k in checks and k in checks[k] and checks[k][k]["error"]==0))
    for k,results in checks.items():
        f1[k] = {}
        for tutor,v in results.items():
            d = v["target"]+v["pred"]
            require(v["target"]>0 and d-2*v["tp"]==v["error"],"public support",k,tutor)
            f1[k][tutor] = 2*v["tp"]/d
    return dict(who=name,s=s,models=models,slot=costs,movement=moves,
                scores=f1,counts=checks,metrics={k:e["metrics"] for k,e in arms.items()})


def sum_counts(seq):
    counter = Counter()
    for row in seq:
        counter.update(row)
    return dict(counter)


def overview(items):
    out = {}
    for k in sc.ARMS:
        own = [z["s"][k]-z["s"]["self"] for z in items]
        d = dict(metrics=average([z["metrics"][k] for z in items]),
                 move=sum_counts(z["movement"][k] for z in items),
                 harm=sum(100*v>STEPS for v in own),help=sum(100*v<-STEPS for v in own))
        if k!="timer":
            d["model"] = sum_counts(z["models"][k] for z in items)
        if k in items[0]["scores"]:
            d["f1"] = average([z["scores"][k] for z in items])
            d["tape"] = {t:sum_counts(z["counts"][k][t] for z in items) for t in sc.TUTORS}
        out[k] = d
    agg = sum_counts(x["slot"] for x in items)
    return dict(n=len(items),chosen=dict(Counter(x["who"] for x in items)),
                eligible=dict(Counter(str(x["slot"]["one_available"]) for x in items)),
                slots=agg,mean_regret=agg["gap"]/len(items)/STEPS,arms=out)


def analyze(jobs,rows,dev=False):
    data = []
    for j,(spec,row) in enumerate(zip(jobs,rows,strict=True),1):
        audit = check_one(spec,row)
        data.append(lesson(row,audit))
        if j%8==0:
            print("school",j,flush=True)
    ids = [s[0] for s in jobs]
    draw = resamples(len(ids),sc.DRAW,512 if dev else sc.REPS)
    identity = {}
    for a,b in combinations(sc.CANDIDATES,2):
        x = [z["scores"] for z in data]
        differences = [((d[a][b]-d[a][a])+(d[b][a]-d[b][b]))/2 for d in x]
        identity[a+"_"+b] = inference(ids,differences,None,draw,3)
    decisions = {}
    for m in sc.BASES:
        if m=="average":
            values = [3*z["s"]["panel"]-sum(z["s"][k] for k in sc.SLOTS) for z in data]
            unit = 3*STEPS
        else:
            values = [z["s"]["panel"]-z["s"][m] for z in data]
            unit = STEPS
        decisions[m] = inference(ids,values,unit,draw,len(sc.BASES))
    specific = {}
    for a,b in SECONDARY:
        specific[a+"_"+b] = inference(ids,[z["s"][a]-z["s"][b] for z in data],
                                      STEPS,draw,len(SECONDARY))
    mixture = {label:overview([z for s,z in zip(jobs,data,strict=True) if s[1]==label])
               for label in ("dense","sparse")}
    totals = overview(data)
    require(totals["arms"]["mute"]["move"]["command_steps"]==0,"contact")
    return dict(all=totals,groups=mixture,identity=identity,policy=decisions,
                specific=specific,worlds=len(jobs),paid=len(jobs)*sc.TOTAL,
                simulated=len(jobs)*len(sc.ARMS)*sc.N,
                passes=dict(discriminate=all(r["passed"] for r in identity.values()),
                          allocation=all(decisions[k]["passed"] for k in ("slot0","average")),
                          benchmark=all(decisions[k]["passed"] for k in ("self","standard","timer"))))


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--dev",action="store_true")
    a = cli.parse_args()
    if a.dev:
        pairs = [json.loads((HERE/".runtime"/f"school{s}.json").read_text()) for s in (32600300,32600303)]
        x = analyze([z[0] for z in pairs],[z[1] for z in pairs],True)
        print(x["paid"],x["all"]["chosen"],len(x["policy"]))
    else:
        seal = sc.check()
        jobs = sc.specs()
        out = analyze(jobs,readback(sc.NAME,seal,jobs))
        out.update(archive=digest(HERE/(sc.NAME+".jsonl.gz")),lock=seal)
        finalize("school226.json",out,a.write)
