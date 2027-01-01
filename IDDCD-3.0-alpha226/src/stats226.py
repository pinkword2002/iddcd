"""Locked world-level primary analysis. One mean per world, never per step."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from itertools import groupby
from statistics import fmean
import bench226 as b
from bench226 import FULL,OLD,BASE,NATIVE,STUDY,CUT
from lab225 import require, readback
from analysis225 import (HERE,digest,average,inference,count_of,resamples,
                         movement,finalize,table)

PROTECTION={"S":.010,"C":.005,"D":.005,"L":25,"Y":12}
TESTS={"primary":b.PRIMARY,"mechanism":b.MECHANISMS, "longterm":b.LONG}


def describe(group,rows):
    _,n,t,scenes,policies=STUDY[group]
    nstep=t-CUT
    names=sorted({r["scene"] for r in rows})
    summary={}
    for m in policies:
        items=[r["arms"][m] for r in rows]
        flow=Counter()
        if m!=FULL:
            for r,s in zip(rows,items,strict=True):
                flow.update(movement(r["arms"][FULL]["actions"],s["actions"],nstep))
        state=dict(paths=len(items),post_steps=nstep*len(items),
                   metrics=average([s["metrics"] for s in items]),versus_full=dict(flow))
        if "new" in items[0]:
            new = [q["new"] for q in items]
            p = [q["program"] for q in new]
            valid = [z for z in p if z["expr"]]
            state.update(
                admission=dict(accepted=len(valid),
                    unique=sum(z["ties"]==1 for z in valid),
                    exact=sum(tuple(z["expr"])==(2,0,24,6) for z in valid),
                    certified=sum(z["grants"]>0 for z in valid),
                    lost=sum(z["revoked"]>0 for z in valid),
                    revived=sum(z["grants"]>1 for z in valid),
                    presided=sum(z["counts"]["used"]>0 for z in valid),
                    released=sum(q["release"]["released"]>0 for q in new),
                    taught=sum(z["labels"] for z in p),
                    checked=sum(z["checked"] for z in p),
                    correct=sum(z["correct"] for z in p)),
                expression=dict(Counter(".".join(map(str,z["expr"])) for z in valid)),
                authority=dict(sum((Counter(z["counts"]) for z in p),Counter())),
                release=dict(sum((Counter(q["release"]) for q in new),Counter())),
                episodes=dict(sum((Counter(q["duration"]["tally"]) for q in new),Counter())))
        if group=="long":
            state["stages"]=[average([s["segments"][j] for s in items]) for j in range(5)]
        else:
            state["scenes"]={x:average([r["arms"][m]["metrics"] for r in rows
                                         if r["scene"]==x]) for x in names}
        summary[m]=state
    return summary


def versus(rows,group,m,key,draws,family,safety=False):
    worlds,values=[],[]
    t=STUDY[group][2]-CUT
    def value(r,method):
        x=r["arms"][method]["metrics"][key]
        if key in ("S","C"):
            return count_of(x,t)
        return x
    width=None
    for seed,g in groupby(rows,lambda r:r["seed"]):
        block=list(g)
        width=width or len(block)
        require(width==len(block)==len(set(r["scene"] for r in block)),"unpaired scenes")
        change=[value(r,FULL)-value(r,m) for r in block]
        worlds.append(seed)
        values.append(fmean(change) if key=="D" else sum(change))
    unit=None if key=="D" else width*(t if key in ("S","C") else 1)
    result=inference(worlds,values,unit,draws,family,
                     margin=PROTECTION[key] if safety else 0.,strict=not safety)
    result.update(metric=key,comparator=m,group=group)
    if key=="S":
        result.update(over_point=sum(100*x>unit for x in values),
                      below_point=sum(100*x < -unit for x in values))
    return result


def analyze():
    seal=b.check()
    specs=list(b.specs())
    cohorts=defaultdict(list)
    for (seed,case,s,t,group),r in zip(specs,readback(b.NAME,seal,specs),strict=True):
        require(set(r["arms"])==set(STUDY[group][-1]),"missing comparator")
        cohorts[group].append(dict(seed=seed,scene=case,arms=r["arms"]))
    stats={}
    draws={}
    for i,(group,(_,n,_,_,_)) in enumerate(STUDY.items()):
        rows=cohorts[group]
        require(n==len(set(r["seed"] for r in rows)),"group size")
        stats[group]=describe(group,rows)
        draws[group]=resamples(n,b.DRAW+i,b.REPS)
    fam={}
    for family,policies in TESTS.items():
        z="long" if family=="longterm" else "main"
        fam[family]={m:versus(cohorts[z],z,m,"S",draws[z],len(policies)) for m in policies}
    guard={}
    for name in ("main",*STUDY["guard"][3],"long"):
        z=name if name in ("main","long") else "guard"
        rows=[r for r in cohorts[z] if z!="guard" or r["scene"]==name]
        for key in PROTECTION:
            if name=="main" and key=="S":
                continue
            for comparator in (OLD,"timer"):
                guard[comparator+"."+name+"."+key]=versus(rows,z,comparator,key,draws[z],58,True)
    fam["protection"]=guard
    require([len(v) for v in fam.values()]==[7,8,6,58],"family sizes")
    gate=dict(all_main=all(d["passed"] for d in fam["primary"].values()),
              guard_passed=sum(d["passed"] for d in guard.values()),
              unresolved=[k for k,d in guard.items() if not d["passed"]],
              passed={kind:[k for k,d in rows.items() if d["passed"]]
                      for kind,rows in fam.items() if kind!="protection"})
    gate["promotion_discussion"]=bool(all(fam[family][m]["passed"]
        for family in ("primary","longterm") for m in (OLD,"timer","anchor"))
        and gate["guard_passed"]==58)
    return dict(lock=seal,archive=digest(HERE/(b.NAME+".jsonl.gz")),size=b.size(),
                estimates=stats,comparisons=fam,decision=gate)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    data=analyze()
    for k,rows in data["comparisons"].items():
        print(k)
        table(rows,1 if k=="protection" else 100)
    print(data["decision"])
    finalize("stats226.json",data,args.write)
