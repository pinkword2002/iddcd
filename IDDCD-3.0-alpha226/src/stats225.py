"""Locked world-level primary analysis. One mean per world, never per step."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from itertools import groupby
from statistics import fmean
import bench225 as b
from bench225 import FULL,BASE,NATIVE,STUDY,CUT
from lab225 import require, readback
from analysis225 import (HERE,digest,average,inference,count_of,resamples,
                         movement,finalize,table)

PROTECTION={"S":.010,"C":.005,"D":.005,"L":25,"Y":12}
TESTS={"primary":(BASE,NATIVE,*b.DIRECT),"mechanism":b.ABLATIONS,
       "longterm":(BASE,"timer","local","nohold225","no192_225")}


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
        info=[s["info"] for s in items]
        counts=Counter()
        for e in info:
            counts.update({k:v for k,v in e.items() if type(v) is int})
        off=Counter()
        for e in info:
            off.update(e.get("expiry",{}))
        support={k:sum(u.get(k,0)>0 for u in info) for k in
                 ("open","admitted","adjusted","high_votes","guarded","urgent_held",
                  "risk_stops","high_stops","grade_bad","added_hold","windows192","pair")}
        state=dict(paths=len(items),post_steps=nstep*len(items),
                   metrics=average([s["metrics"] for s in items]),events=dict(counts),
                   expiry=dict(off),nonzero_paths=support,versus_full=dict(flow))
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
    specs=b.specs()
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
            guard[name+"."+key]=versus(rows,z,BASE,key,draws[z],24,True)
    fam["protection"]=guard
    require([len(v) for v in fam.values()]==[5,7,5,24],"family sizes")
    gate=dict(all_main=all(d["passed"] for d in fam["primary"].values()),
              against224=fam["primary"][BASE]["passed"],against_native=fam["primary"][NATIVE]["passed"],
              long224=fam["longterm"][BASE]["passed"],
              guard_passed=sum(d["passed"] for d in guard.values()),
              unresolved=[k for k,d in guard.items() if not d["passed"]])
    gate["promotion_discussion"]=bool(gate["against224"] and gate["against_native"] and
                                        gate["long224"] and gate["guard_passed"]==24)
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
    finalize("stats225.json",data,args.write)
