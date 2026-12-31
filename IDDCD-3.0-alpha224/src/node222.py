"""Exploratory, same-state voting interventions at the first divergent action.

Keep every non-external vote and all prior history. Suppress exactly one
external node, or allow just that one in the external pool. Only the factual
prefix is settled. Experimental unit is an action, not a lifelong effect.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json

from audit220 import NoWorld
from bench222 import OWN,DATA,make,require
from calibrate221 import world
from check222 import valid
from data219 import HERE,digest,load_rows,jsonline,save_json
from mechanism222 import ROWS,decisions
from prev212 import Habitat212
from scenarios221 import enter,advance,SITE
from signals221 import cached

FILE=HERE/"node222.json"


def change(a,o,g,fn):
    shadow=deepcopy(a,{id(a.port.bank):a.port.bank})
    eligible=[(w,p) for w,p in shadow.network222.eligible() if not p.source or fn(p.uid)]
    with patch.object(shadow.network222,"eligible",return_value=eligible):
        cmd=NoWorld.call(shadow.decide,o,g)
    return [cmd,shadow.last["tokens"]],sorted(SITE[s] for s in shadow._report222["mask"])


def inspect(pair):
    row,ref=pair
    m="graft" if row["group"]=="transfer" else OWN
    moves=decisions(row,m)
    step=ref["change"]["step"]
    a=make(m,row["stream"],row["source"])
    w,parts=world(row["seed"],row["case"],row["steps"])
    events=[]
    with cached(),patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for part in parts:
            enter(w,part)
            for _ in range(part.count):
                t,o,g=a.t,w.public,w.gaps
                if t+1==step:
                    base,mask=change(a,o,g,lambda i:True)
                    off,silent=change(a,o,g,lambda i:False)
                    require(base==ref["change"]["actual"] and off==ref["change"]["silenced"]
                            and base[0]!=off[0] and sorted(set(mask)^set(silent))==ref["change"]["modified_sites"]
                            and a.teacher222 is None,"unaligned intervention")
                    records=[]
                    for weight,p in a.network222.eligible():
                        if not p.source:
                            continue
                        without=change(a,o,g,lambda i:i!=p.uid)[0]
                        only=change(a,o,g,lambda i:i==p.uid)[0]
                        records.append(dict(uid=p.uid,kind=p.operation,weight=weight,
                                       drop=without,alone=only,necessary=without[0]!=base[0],
                                       sufficient=only[0]==base[0]))
                    require(records,"no voters")
                    cmd=NoWorld.call(a.decide,o,g)
                    require([cmd,a.last["tokens"]]==base,"intervention contaminated original")
                    result=dict(seed=row["seed"],case=row["case"],group=row["group"],step=step,
                                actual=base,off=off,nodes=records)
                    if row["seed"]==32210000 and row["case"]=="pair":
                        result.update(events=events,graph=a.network222.graph(),mask=mask,silent=silent)
                    return result
                cmd=NoWorld.call(a.decide,o,g)
                actual=cmd,a.last["tokens"]
                require(actual==moves[t],"prefix mismatch")
                NoWorld.call(a.receive,advance(w,*actual,part))
                if row["seed"]==32210000 and row["case"]=="pair":
                    events.extend(e for e in a.network222.events if e[0]==t+1)
    raise ValueError("missing action")


def cases():
    for (_,row),ref in zip(valid(DATA),load_rows(ROWS),strict=True):
        require(all(row[k]==ref[k] for k in ("group","seed","case")),"misaligned data")
        if row["group"] in ("relation","transfer"):
            yield row,ref


def summarize(items):
    result={}
    for g in ("relation","transfer"):
        rows=[r for r in items if r["group"]==g]
        out=dict(transitions=len(rows),eligible=sum(len(r["nodes"]) for r in rows))
        for tag in ("necessary","sufficient","both"):
            def yes(n):
                return (n["necessary"] and n["sufficient"]) if tag=="both" else n[tag]
            events=[{n["kind"] for n in r["nodes"] if yes(n)} for r in rows]
            out[tag]=dict(any=sum(bool(s) for s in events),
                          kinds=dict(Counter(k for s in events for k in s)))
        result[g]=out
    return result


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--save",type=Path)
    args=p.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        rows=[]
        for i,x in enumerate(pool.map(inspect,cases()),1):
            rows.append(x)
            if i%24==0:
                print("fork",i,flush=True)
    require(len(rows)==192,"incomplete")
    d=dict(data=digest(DATA),mechanism=digest(ROWS),source=digest(Path(__file__)),
           groups=summarize(rows),rows=rows)
    if args.save:
        save_json(args.save,d)
    else:
        require(jsonline(d)==jsonline(json.loads(FILE.read_text())),"perturbations changed")
    print(jsonline(d["groups"]))
