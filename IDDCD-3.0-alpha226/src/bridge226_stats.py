"""Measure net changes at each step of a prespecified substitution sequence."""
from argparse import ArgumentParser
from collections import Counter
from statistics import fmean,median

from analysis225 import finalize,inference,resamples
from check_bridge226 import inspect,dev
from data219 import HERE,digest
from lab225 import readback,require
import bridge226 as k


def delta(c,name):
    if name=="X-half":
        return 2*c["X"]-c["T"]-c["P"]
    return c[name[0]]-c[name[2]]


def compare(samples,pilot=False):
    ids = [r["seed"] for r in samples]
    draw = resamples(len(samples),k.DRAW,512 if pilot else k.REPS)
    estimates = {}
    differences = {}
    for key in k.CONTRASTS:
        marks = [delta(r["counts"],key) for r in samples]
        estimates[key] = inference(ids,marks,k.POST*(2 if key=="X-half" else 1),
                                    draw,len(k.CONTRASTS))
        if key=="X-half":
            continue
        items = [r["paths"][key] for r in samples]
        seen = dict(identical=sum(i["same"] for i in items),
                    different_outcome=sum(x!=0 for x in marks))
        for name in ("first_mask","first_action"):
            times = [i[name] for i in items if i[name] is not None]
            seen[name]=dict(worlds=len(times),median=median(times) if times else None)
        differences[key]=seen
    parts = ("X-T","G-X","N-G","F-N")
    require(abs(sum(estimates[p]["mean"] for p in parts)-estimates["F-T"]["mean"])<1e-12,
            "telescope")
    return dict(contrasts=estimates,changed=differences,
                above_half=all(estimates[p]["improved"] for p in ("T-P","X-P","X-half")))


def analyze(jobs,rows,pilot=False):
    data = []
    totals = {a:Counter() for a in k.ARMS}
    for spec,raw in zip(jobs,rows,strict=True):
        record = inspect(spec,raw)
        data.append(record)
        for arm,e in record["events"].items():
            totals[arm].update(e)
        if len(data)%16==0:
            print("bridge",len(data),flush=True)
    n=len(data)
    return dict(worlds=n,proportion={arm:fmean(q["counts"][arm] for q in data)/k.POST
                        for arm in k.ARMS},
                physical=k.EXEC*n,logical=k.N*n*len(k.ARMS),
                events=totals,**{f:sum(s[f] for s in data) for f in ("exact","admitted","tied")},
                **compare(data,pilot),details=data)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    o=cli.parse_args()
    jobs=k.specs(o.dev)
    if o.dev:
        print(analyze(jobs,dev(),True)["proportion"])
    else:
        seal=k.check()
        results=analyze(jobs,readback(k.NAME,seal,jobs))
        results.update(lock=seal,archive=digest(HERE/(k.NAME+".jsonl.gz")))
        finalize("bridge226.json",results,o.write)
