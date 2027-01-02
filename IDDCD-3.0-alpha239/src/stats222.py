"""Pair on independently drawn worlds, averaging conditions before any resampling."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean
from itertools import groupby
import json

from bench222 import (STUDY,MAIN,ABLATE,TRANSFER,DATA,DRAWS,REPS,OWN,OLD,SHAM,NATIVE,
                      verify_lock,decode,require,WARM)
from check222 import valid
from data219 import HERE,digest,save_json,jsonline
from stats220 import paired,resamples

REPORT=HERE/"results222.json"
GUARD={"S":.010,"C":.005,"D":.005,"Y":12.,"L":25.}
MEASURES=(*GUARD,"late","fees","hits","paid")
FLOW=("generated","external","imported","differentiated","fused","granted","restored",
      "revoked","eliminated","external_revoked","external_grants","fusion_grants",
      "branch_grants","exported_grants","region_grants","region_revoked","region_restored",
      "cooperative","competitive","joint","external_votes","external_pivotal",
      "fusion_votes","branch_votes","masked","mask_steps","votes","considered",
      "tested","suspended","suspended_wrong","wrong_records","teacher_receipts",
      "teacher_calls","teacher_labels","teacher_positive","tp","fp","tn","fn",
      "direct","admissible","changes","fits","rule_tests")


def by_seed(rows,m,key):
    return [fmean(r["arms"][m]["post"][key] for r in group)
            for _,group in groupby(rows,key=lambda x:x["seed"])]


def comparison(rows,m,q,key,family,tol=0.,strict=True):
    x=by_seed(rows,m,key)
    y=by_seed(rows,q,key)
    return paired([a-b for a,b in zip(x,y,strict=True)],
                  resamples(len(x),DRAWS+len(x),REPS),family,tol,strict=strict)


def info(rows,arm):
    stats={k:fmean(by_seed(rows,arm,k)) for k in MEASURES}
    subset=[r["arms"][arm] for r in rows]
    if "network" not in subset[0]:
        return stats
    a=[r["network"] for r in subset]
    totals={k:sum(r[k] for r in a) for k in FLOW}
    positive={k:sum(r[k]>0 for r in a) for k in FLOW}
    after={k:sum(r["network"][k]-r["cut"][k] for r in subset) for k in FLOW}
    actual=sum(r["masked_stale"] for r in subset)
    require(totals["masked"]==actual+sum(r["masked_valid"] for r in subset),"mask total")
    def ratio(x,y):
        return x/y if y else None
    stats.update(trajectories=len(rows),totals=totals,active_cases=positive,post_totals=after,
                 max_nodes=max(v["peak"] for v in a),
                 masked_stale=actual,masked_valid=totals["masked"]-actual,
                 stale_given_mask=ratio(actual,totals["masked"]),
                 donor_sensitivity=ratio(totals["tp"],totals["tp"]+totals["fn"]),
                 donor_specificity=ratio(totals["tn"],totals["tn"]+totals["fp"]),
                 rules_at_cut=sum(len(r["export"]["rules"]) for r in subset),
                 external_end=sum(r["external_live"]>0 for r in a))
    return stats


def changed(rows,m,q,start):
    diff=Counter()
    for r in rows:
        episodes=[decode(r["arms"][mode]["actions"],r["steps"]) for mode in (m,q)]
        first=next((i for i in range(start,r["steps"])
                    if episodes[0][3*i]&7!=episodes[1][3*i]&7),None)
        if first is not None:
            diff["paths"]+=1
            if "network" in r["arms"][m] and r["arms"][m]["network"]["external_pivotal"]:
                diff["with_external_change"]+=1
    return dict(paths=diff["paths"],total=len(rows),with_external_change=diff["with_external_change"])


def calculate(rows):
    result={}
    for name,(_,count,steps,cases,arms) in STUDY.items():
        block=[r for r in rows if r["group"]==name]
        require(len(block)==count*len(cases),"incomplete sample")
        result[name]=dict(worlds=count,actions=len(block)*steps*len(arms),
                         trajectories=len(block)*len(arms),
                         means={m:info(block,m) for m in arms},
                         scenes={c:{m:{k:fmean(r["arms"][m]["post"][k] for r in block if r["case"]==c)
                                      for k in MEASURES} for m in arms} for c in cases})
    relation=[r for r in rows if r["group"]=="relation"]
    transfer=[r for r in rows if r["group"]=="transfer"]
    primary={m:comparison(relation,OWN,m,"S",len(MAIN)-1) for m in MAIN[1:]}
    controls={m:comparison(relation,OWN,m,"S",len(ABLATE)) for m in ABLATE}
    moved={m:comparison(transfer,"graft",m,"S",2) for m in TRANSFER[1:]}
    safety={}
    pieces={"relation":relation}
    for group in ("guard","duration"):
        for scene in STUDY[group][3]:
            pieces[scene]=[r for r in rows if r["group"]==group and r["case"]==scene]
    family=len(pieces)*len(GUARD)-1
    for scene,subset in pieces.items():
        safety[scene]={key:comparison(subset,OWN,OLD,key,family,bound,False)
                       for key,bound in GUARD.items() if scene!="relation" or key!="S"}
    gate=all(r["passed"] for v in safety.values() for r in v.values())
    effect={m:changed(relation,OWN,m,WARM) for m in (NATIVE,SHAM,OLD)}
    transplant={m:changed(transfer,"graft",m,0) for m in TRANSFER[1:]}
    for r in relation:
        pair=changed([r],OWN,NATIVE,WARM)
        require(pair["paths"]==pair["with_external_change"],"unexplained donor influence")
    return dict(groups=result,total=sum(v["actions"] for v in result.values()),
                trajectories=sum(v["trajectories"] for v in result.values()),
                paired_worlds=sum(v["worlds"] for v in result.values()),primary=primary,
                controls=controls,transfer=moved,risks=safety,action_changed=effect,
                transfer_changed=transplant,claims=dict(
                    better_than_221=primary[OLD]["passed"],
                    content_benefit=primary[NATIVE]["passed"] and primary[SHAM]["passed"],
                    leading=all(r["passed"] for r in primary.values()),
                    portable_benefit=all(r["passed"] for r in moved.values()),
                    protection=gate))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--data",type=Path,default=DATA)
    cli.add_argument("--save",type=Path)
    o=cli.parse_args()
    data=[r for sp,r in valid(o.data)]
    report=dict(lock=verify_lock(),archive=digest(o.data),**calculate(data))
    if o.save:
        save_json(o.save,report)
    else:
        require(report==json.loads(REPORT.read_text()),"statistics disagree")
    print(report["total"],report["trajectories"],jsonline(report["claims"]))
    print(jsonline(report["primary"]))
