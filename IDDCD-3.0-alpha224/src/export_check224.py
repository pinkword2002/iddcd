"""Post-hoc trace of why pair selection did/did not change donor expressions.

No recipient outcome is used here. Each directed pair is counted once per
donor, even if the pair appeared in many windows.
"""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from unittest.mock import patch

from check218 import require
from data219 import HERE,load_rows,digest,jsonline,save_json
from ledger224 import Observer,old,risk,mean


def examine(row):
    a=row["arms"]["adaptive224"]
    stream=row["stream"]
    n=row["steps"]
    observer=Observer(stream,a,True)
    observer.probs={w[0]:w[4] for w in a["windows"]}
    with patch.object(old,"Audit",return_value=observer):
        old.replay(row["seed"],"pair",n,stream,a,None,shuffle=False)
    observer.verify_export(n)
    counts=Counter(donors=1,steps=n,windows=a["summary"]["veto_chosen"])
    nominees=set()
    mature=set()
    for w,v in zip(a["windows"],a["value224"],strict=True):
        if v[3] and v[3][3]:
            nominees.add(tuple(w[1]))
            if v[7]:
                mature.add(tuple(w[1]))
                counts["mature_windows"]+=1
                counts["witness_windows"]+=int(v[6][3][1]==1)
    require(set(observer.pair)<=mature<=nominees,"pair survival mismatch")
    counts.update(unique=len(nominees),mature=len(mature),retained=len(observer.pair))
    qualified=set()
    positive=set()
    for i,p in observer.nodes.items():
        m=observer.measures[i]
        if (p.source and p.live and m.amount>=2 and m.score>0 and m.sleep<=n and
                not risk(p,m,n) and all(reg.live for reg in p.regions)):
            qualified.add(i)
            if m.seen and mean(observer.long,i,6.)>0:
                positive.add(i)
    kept=positive.copy()
    for (i,j),(team,cross,seen) in observer.pair.items():
        valid={i,j}<=qualified
        counts["both_eligible"]+=valid
        counts["has_witness"]+=seen>0
        counts["team_positive"]+=team>0
        counts["interaction_positive"]+=cross>0
        counts["compatible"]+=valid and seen>0
        counts["positive_joint"]+=valid and seen>0 and team>0
        if valid and seen>0 and team>0 and cross>0:
            counts["accepted"]+=1
            kept.update((i,j))
    plans=a["packet224"]
    counts.update(added=len(kept-positive),alone=len(positive),
                  identical=int(plans["positive"]==plans["joint"]),
                  offered_donors=int(bool(nominees)),veto_donors=int(bool(observer.pair)))
    require(len(plans["positive"]["rules"])==len(positive) and
            len(plans["joint"]["rules"])==len(kept) and
            counts["added"]==observer.audit["added_by_pair"],"packet count")
    return dict(seed=row["seed"],counts=dict(counts))


def analyze(inputs):
    results=[]
    total=Counter()
    for row in inputs:
        if row["group"]=="relation" and row["case"]=="pair":
            item=examine(row)
            results.append(item)
            total.update(item["counts"])
        if len(results)==96:
            break
    require([x["seed"] for x in results]==list(range(32410000,32410096)) and
            total["steps"]==215040,"donor roster")
    return dict(worlds=results,total=dict(total))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--shards",type=Path)
    p.add_argument("--out",type=Path,default=HERE/"export_check224.json")
    args=p.parse_args()
    if args.shards:
        require(not args.out.exists(),"use a new output")
        rows=(next(load_rows(args.shards/("relation-"+str(s)+"-pair.jsonl.gz")))
              for s in range(32410000,32410096))
    else:
        rows=load_rows(HERE/"runs224.jsonl.gz")
    report=dict(script=digest(HERE/"export_check224.py"),**analyze(rows))
    if args.shards:
        save_json(args.out,report)
    else:
        require(report==json.loads(args.out.read_bytes()),"different donor analysis")
    print(jsonline(report["total"]))
