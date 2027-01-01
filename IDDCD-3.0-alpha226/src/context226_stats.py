"""A preregistered supplement. Each world contributes one attributed pair."""
from argparse import ArgumentParser
from collections import Counter
from statistics import median
import json

from analysis225 import finalize,inference,resamples
from check_context226 import inspect
from data219 import HERE,digest
from lab225 import readback,require
import context226 as k


def analyze(jobs,rows,dev=False):
    table = []
    source = Counter()
    ids = [z[0] for z in jobs]
    for spec,row in zip(jobs,rows,strict=True):
        table.append(inspect(spec,row))
        q = row["origin"]
        source["eligible"] += int(q["live"])
        source["same_rule"] += int(q["live"] and tuple(q["expr"])==k.DIRECT)
        source["different_rule"] += int(q["live"] and tuple(q["expr"])!=k.DIRECT)
        if len(table)%8==0:
            print("context",len(table),len(ids),flush=True)
    draws = resamples(len(ids),k.DRAW,512 if dev else k.REPS)
    contrasts,panels = {},{}
    for name in (*k.FUTURES,"pooled"):
        envs = k.FUTURES if name=="pooled" else (name,)
        unit = k.POST*len(envs)
        per = {arm:[sum(z[e][arm]["n"] for e in envs) for z in table] for arm in k.ARMS}
        stats = {}
        for arm in k.ARMS:
            vals = [r[e][arm] for r in table for e in envs]
            times = [z["first"] for z in vals if z["first"]]
            flags = {t:sum(z[t] for z in vals) for t in ("granted","authority","withdrawn","recovered")}
            diff = [x-y for x,y in zip(per[arm],per["reset"],strict=True)]
            stats[arm] = dict(S=sum(per[arm])/(len(ids)*unit),contexts=len(vals),
                              adverse=sum(x*100>unit for x in diff),better=sum(x*100< -unit for x in diff),
                              median_first=median(times) if times else None,**flags)
        panels[name]=stats
        for m in ("reset","fixed","continuous"):
            diff = [a-b for a,b in zip(per["carry"],per[m],strict=True)]
            contrasts[name+"."+m] = inference(ids,diff,unit,draws,9)
    require(len(contrasts)==9 and source["eligible"]==source["same_rule"]+source["different_rule"],
            "comparison bookkeeping")
    return dict(source=source,worlds=len(jobs),comparisons=contrasts,panels=panels,
                physical=k.EXEC*len(jobs),logical=len(jobs)*len(k.FUTURES)*len(k.ARMS)*k.N)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--dev",action="store_true")
    p.add_argument("--write",action="store_true")
    opt=p.parse_args()
    if opt.dev:
        items=[json.loads((HERE/".runtime"/f"context{z[0]}.json").read_bytes())
               for z in k.pilot()]
        result=analyze([x for x,y in items],[y for x,y in items],True)
        print(result["source"],result["panels"]["pooled"]["carry"])
    else:
        jobs = list(k.specs())
        lock = k.check()
        z=analyze(jobs,readback(k.NAME,lock,jobs))
        z.update(lock=lock,archive=digest(HERE/(k.NAME+".jsonl.gz")))
        finalize("context226.json",z,opt.write)
