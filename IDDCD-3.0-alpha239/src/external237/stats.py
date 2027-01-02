"""Equal-weight paired worlds. No claim of sampling independent weather histories."""
from collections import Counter
from math import fsum
import json

from check218 import require
from exact227 import paired
from .plan import (ARCHIVE, ARMS, AUDIT, LIMITS, N, SLICES, SUMMARY, TASKS,
                   digest, save, verify_lock)
from .verify import rows, track

SCOPES = {"both":TASKS,"pair":("pair",),"third":("third",)}
FAMILY = len(SCOPES)*(len(ARMS)-1)*len(LIMITS)
SPAN = SLICES["earlier"][1]-SLICES["earlier"][0]


def describe(r):
    jobs = r["jobs"]
    done = sum(jobs["done"])
    return dict(**r["score"],miss=(jobs["issued"]-done)/jobs["issued"],processed=done,
                early=r["early"]["S"],later=r["later"]["S"],batches=jobs["batches"],
                lag=jobs["lag"]/done if done else 0.,
                **{"per_"+k:v for k,v in r["ctrl"].items()})


def extract():
    cells = {k:{a:[] for a in ARMS} for k in TASKS}
    disclosure = Counter()
    timers,exceptions = Counter(),Counter()
    for row in rows():
        pkt = row["packet"]
        disclosure["sources"] += 1
        disclosure["clock"] += int(bool(pkt["timer"]))
        disclosure["exception"] += int(pkt["except"][0]!="none")
        disclosure["graph"] += int(bool(pkt["graph"]["rules"]))
        disclosure["linked"] += int(bool(pkt["graph"]["links"]))
        timers[str(pkt["timer"])] += 1
        exceptions[str(pkt["except"])] += 1
        for name in TASKS:
            data = row["target"][name]
            lead = track(data["retain"],SPAN)
            for arm in ARMS:
                record = data[arm]
                obs = describe(record)
                if arm!="retain":
                    path = track(record,SPAN)
                    first = next((j for j,(a,b) in enumerate(zip(lead,path,strict=True))
                                     if (a[0]&7)!=(b[0]&7)),None)
                    obs.update(different_actions=int(first is not None),
                               early_change=int(first is not None and first<512),
                               different_ledger=int(data["retain"]["jobs"]["ledger"]
                                                    !=record["jobs"]["ledger"]))
                else:
                    c = record["ctrl"]
                    obs.update(graph_active=int(c["graph_votes"]>0),activated=int(c["grants"]>0),exercised=int(c["votes"]>0),
                               effective=int(c["changed"]>0),released=int(c["released"]>0))
                cells[name][arm].append(obs)
    return cells,dict(counts=dict(disclosure),timers=dict(timers),exceptions=dict(exceptions))


def contrast(obs,baseline,key,m):
    # For S,C,L,Y use integer counts, exactly inverse to their displayed means.
    unit = m*SPAN if key in ("S","C") else m
    if key in ("D","miss"):
        paired_values = [a[key]-b[key] for a,b in zip(obs,baseline,strict=True)]
        return paired(paired_values,1,FAMILY,margin=LIMITS[key],strict=False,resolution=4000)
    paired_values = [round(a[key]*unit)-round(b[key]*unit) for a,b in zip(obs,baseline,strict=True)]
    return paired(paired_values,unit,FAMILY,margin=LIMITS[key],strict=False)


def average(records):
    return {k:fsum(r[k] for r in records)/len(records) for k in records[0]}


def study():
    verified = json.loads(AUDIT.read_bytes())
    require(verified["archive"]==digest(ARCHIVE) and verified["lock"]==verify_lock(),
            "replay before inference")
    cells,source = extract()
    results,means = {},{}
    for key,which in SCOPES.items():
        obs = {arm:[average([cells[k][arm][i] for k in which]) for i in range(N)]
               for arm in ARMS}
        means[key] = {arm:average(v) for arm,v in obs.items()}
        results[key] = {}
        for arm in ARMS[1:]:
            results[key][arm] = {metric:contrast(obs["retain"],obs[arm],metric,len(which))
                                 for metric in LIMITS}
    gates = {}
    for arm in ARMS[1:]:
        failures = [f"{task}.{m}" for task,checks in results.items()
                    for m,d in checks[arm].items() if not d["passed"]]
        pooled = results["both"][arm]
        gates[arm] = dict(failures=failures,severity=pooled["S"]["improved"] and not failures,
                          work=pooled["miss"]["improved"] and not failures)
    out = dict(lock=verify_lock(),archive=digest(ARCHIVE),audit=digest(AUDIT),n=N,
               contrasts=FAMILY,means=means,source=source,intervals=results,gates=gates,
               transfer=gates["reset"]["severity"],
               beyond_prior=all(gates[x]["severity"] for x in ("reset","fixed")),
               competitive=all(gates[x]["severity"] for x in ("rule227","witness")))
    if SUMMARY.exists():
        require(json.loads(SUMMARY.read_bytes())==out,"result drift")
    else:
        save(SUMMARY,out)
    print("paired clusters",N,"intervals",FAMILY,"source",source["counts"])
    for arm in ARMS[1:]:
        p = results["both"][arm]
        print(arm,*(f"{k} {100*p[k]['mean']:+.3f} "
                    f"[{100*p[k]['interval'][0]:+.3f}, {100*p[k]['interval'][1]:+.3f}] pp"
                    for k in ("S","miss")),gates[arm])


if __name__=="__main__":
    study()
