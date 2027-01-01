"""Paired effects of three kinds of decision permission in newly sampled worlds."""
from argparse import ArgumentParser
from collections import Counter
from statistics import fmean

from analysis225 import finalize,inference,resamples
from calendar226 import PHASE
from check_cue226 import dev,inspect
from data219 import HERE,digest
from lab225 import require,readback
import cue226 as u


def action_delta(row,pair):
    burden={k:v["values"]["S"] for k,v in row["arms"].items()}
    if pair=="interaction":
        return burden["full"]-burden["linked"]-burden["other"]+burden["time"]
    i,j=pair.split("-")
    return burden[i]-burden[j]


def analyze(jobs,rows,pilot=False):
    data=[]
    for spec,row in zip(jobs,rows,strict=True):
        data.append(inspect(spec,row))
        if not len(data)%16:
            print("cue",len(data),flush=True)
    n=len(data)
    reps=512 if pilot else u.REPS
    draws=resamples(n,u.DRAW,reps)
    seeds=[r["seed"] for r in data]
    summary,behavior,first,guards={},{},{},{}
    for name in u.ALLOWED:
        group=[r["arms"][name] for r in data]
        total=Counter()
        for entry in group:
            total.update(entry["first"])
        means={k:fmean(v["values"][k] for v in group)/(u.POST if k in ("S","C") else 1)
               for k in u.RISK}
        summary[name]=dict(metrics=means,counts=total)
    for pair in u.PAIRS:
        behavior[pair]=inference(seeds,[action_delta(r,pair) for r in data],u.POST,draws,9)
    for name in ("linked","other","time"):
        for key in ("wrong","correct"):
            delta=[1000*(r["arms"][name]["first"][key]-r["arms"]["full"]["first"][key])
                   for r in data]
            first[name+"."+key]=inference(seeds,delta,u.POST,draws,6)
    for k in ("C","D","L","Y"):
        delta=[r["arms"]["linked"]["values"][k]-r["arms"]["full"]["values"][k] for r in data]
        unit=u.POST if k=="C" else None if k=="D" else 1
        guards[k]=inference(seeds,delta,unit,draws,8,margin=u.RISK[k],strict=False)
    for i,tag in enumerate(PHASE,1):
        subset=[r for r in data if r["pace"]==tag]
        require(len(subset)*4==n,"schedule")
        guards[tag]=inference([r["seed"] for r in subset],
                      [action_delta(r,"linked-full") for r in subset],u.POST,
                      resamples(len(subset),u.DRAW+i,reps),8,margin=u.RISK["S"],strict=False)
    passed=sum(v["passed"] for v in guards.values())
    qualifies=(passed==8 and behavior["linked-full"]["improved"] and
               first["linked.wrong"]["improved"])
    return dict(worlds=n,physical=u.EXEC*n,logical=u.N*len(u.ALLOWED)*n,
                summary=summary,behavior=behavior,first=first,guards=guards,details=data,
                guard_passed=passed,prioritize=qualifies)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    o=cli.parse_args()
    jobs=u.specs(o.dev)
    if o.dev:
        q=analyze(jobs,dev(),True)
        print(q["worlds"],q["physical"],len(q["guards"]),q["summary"]["full"],flush=True)
    else:
        lock=u.check()
        study=analyze(jobs,readback(u.NAME,lock,jobs))
        study.update(lock=lock,archive=digest(HERE/(u.NAME+".jsonl.gz")))
        finalize("cue226.json",study,o.write)
