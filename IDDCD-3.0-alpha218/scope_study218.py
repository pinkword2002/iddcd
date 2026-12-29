"""Did earlier evidence change the scope judgment? Read-only paired ledger analysis."""
from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from statistics import fmean

from bench216 import pct
from bench217 import boot_indices, check
from check218 import hazards
from prev212 import SITES212
from scope217 import Scope217
from value218 import SEEDS, STEPS, jobs, paired

HERE=Path(__file__).resolve().parent
TIMES=("deadline","4","12")
SOURCE=("outage","patch")


def scope_after(history,start):
    """Use the same finite window as the individual, with no future closures."""
    u=Scope217()
    for i in range(max(0,start-u.LOOKBACK),start):
        if history["closed"][i]=="1":
            u.events.append((i+1,SITES212[history["sites"][i]],history["hit"][i]=="0"))
    return u


def outcomes(before,offset,arm,due,truth):
    model=deepcopy(before)
    planned={"deadline":due,"4":4,"12":12}
    report={}
    for j,idx in enumerate(arm["sites"]):
        n=offset+j+1
        site=SITES212[idx]
        if arm["closed"][j]=="1":
            model.events.append((n,site,arm["hit"][j]=="0"))
        if j+1 in planned.values():
            r=model.report(n,site)
            y=truth[n-1]
            for key,lag in planned.items():
                if lag==j+1:
                    report[key]=dict(truth=y,label=r["label"],correct=int(r["label"]==y),
                                      unknown=int(r["label"]=="unknown"),
                                      error=(r["p_global"]-int(y=="global"))**2)
    return report


def readout(row):
    if row["scene"] not in SOURCE:
        return []
    truth=["global" if len(h)==20 else "local" if h else "clear"
           for h in hazards(row["seed"],row["scene"],len(row["history"]["losses"]))]
    result=[]
    for trial,pair in paired(row,"cross"):
        z=trial["timing"]
        offset=trial["start"]-1
        before=scope_after(row["history"],offset)
        prior=before.report(offset,SITES212[z["origin"]])
        p=prior["p_global"]
        check(prior["label"]==z["label"] and abs(z["uncertainty"]-4*p*(1-p))<1.e-12,
              "pre-intervention judgment drift")
        result.append(dict(seed=row["seed"],scene=row["scene"],start=offset+1,
            same=z["ordinary"]==z["target"],deadline=z["deadline"],chosen=z["chosen"],
            delta=pair["delta"],on=pair["launch"]["arrival"],off=pair["skip"]["arrival"],
            launch=outcomes(before,offset,pair["launch"],z["deadline"],truth),
            skip=outcomes(before,offset,pair["skip"],z["deadline"],truth)))
    return result


def interval_by_seed(rows,key,metric,draws):
    totals=[]
    counts=[]
    for seed in SEEDS:
        group=[r for r in rows if r["seed"]==seed]
        counts.append(len(group))
        sign=1 if metric=="correct" else -1
        totals.append(sign*fsum(r["launch"][key][metric]-r["skip"][key][metric] for r in group))
    check(min(counts)>0,"empty seed without an estimable ratio")
    boot=sorted(fsum(totals[i] for i in b)/sum(counts[i] for i in b) for b in draws)
    lo,hi=pct(boot,.025/6),pct(boot,1-.025/6)
    return dict(mean=fsum(totals)/sum(counts),interval=[lo,hi],passed=lo>0)


def describe(rows,key):
    if not rows:
        return {"n":0}
    out={"n":len(rows)}
    for arm in ("launch","skip"):
        a=[r[arm][key] for r in rows]
        out[arm]=dict(correct=sum(e["correct"] for e in a),unknown=sum(e["unknown"] for e in a),
                      wrong=sum(1-e["correct"]-e["unknown"] for e in a),
                      error=fmean(e["error"] for e in a))
    right=[r for r in rows if r["launch"][key]["correct"] and not r["skip"][key]["correct"]]
    wrong=[r for r in rows if not r["launch"][key]["correct"] and r["skip"][key]["correct"]]
    counter=[r for r in right if r["delta"]<0. and r["on"]<r["off"] and r["on"]<=
             (r["deadline"] if key=="deadline" else int(key))]
    out.update(gained=len(right),lost=len(wrong),earlier_correct_but_costly=len(counter),
               example=counter[0] if counter else None)
    return out


def summarize(data):
    check([(r["seed"],r["scene"],r["stream"]) for r in data]==jobs() and
          all(len(r["history"]["actions"])==STEPS for r in data),"scope cohort")
    cases=[v for r in data for v in readout(r)]
    check(all(x["launch"][key]["truth"]==x["skip"][key]["truth"]
              for x in cases for key in TIMES),"unmatched ground truth")
    draws=boot_indices(len(SEEDS),2189994)
    series={}
    for key in TIMES:
        series[key]=dict(overall=describe(cases,key),
              by_scene={s:describe([r for r in cases if r["scene"]==s],key) for s in SOURCE},
              tests={m:interval_by_seed(cases,key,m,draws) for m in ("correct","error")})
    return dict(pairs=len(cases),same=sum(x["same"] for x in cases),times=series)


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--root",type=Path,default=HERE)
    opts=p.parse_args()
    raw=(opts.root/"value218.jsonl").read_bytes()
    out=summarize([json.loads(line) for line in raw.splitlines()])
    out["source_sha256"]=sha256(raw).hexdigest()
    opts.out.mkdir(parents=True,exist_ok=True)
    (opts.out/"scope218.json").write_text(json.dumps(out,sort_keys=True,allow_nan=False,indent=2)+"\n")
    print(out["pairs"],"paired scope judgments")


if __name__=="__main__":
    main()
