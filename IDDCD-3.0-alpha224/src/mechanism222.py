"""Secondary trace audit. Full candidate policy replay and a same-state intervention.

Every full treatment trajectory (and every real transplant) is rerun against
the public interface. At its first action or token divergence from native, a
copy is denied the already learned external vote for exactly that decision.
A receipt never enters the copy and no hypothetical action is ever graded.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json

from audit217 import check_six
from audit218 import record_calls
from audit220 import NoWorld
from bench222 import (DATA,WARM,OWN,NATIVE,STUDY,make,decode,verify_lock,
                      specs,shard,file_for,require)
from calibrate221 import world
from check222 import valid
from data219 import HERE,digest,jsonline,save_json,save_rows,load_rows
from prev212 import Habitat212
from scenarios221 import SITE,enter,advance
from signals221 import cached

ROWS=HERE/"mechanism222.jsonl.gz"
RESULT=HERE/"mechanism222.json"


def decisions(row,m):
    raw=decode(row["arms"][m]["actions"],row["steps"])
    return [(raw[i]&7,((raw[i]+(raw[i+1]<<8))>>3)&511) for i in range(0,len(raw),3)]


def probe(row):
    graft=row["group"]=="transfer"
    m,ref=("graft","blank") if graft else (OWN,NATIVE)
    treatment=row["arms"][m]
    moves,other=decisions(row,m),decisions(row,ref)
    codes=decode(treatment["masks"],row["steps"])
    cutoff=0 if graft else WARM
    first=next((i for i,pair in enumerate(zip(moves,other,strict=True)) if pair[0]!=pair[1]),None)
    require(first is None or first>=cutoff,"prefix divergence")
    actor=make(m,row["stream"],row["source"])
    w,segments=world(row["seed"],row["case"],row["steps"])
    tally=Counter()
    trace=sha256()
    change=None
    earliest=None
    with cached(),record_calls() as calls,patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for part in segments:
            enter(w,part)
            for _ in range(part.count):
                o,g,t=w.public,w.gaps,actor.t
                if t==cutoff:
                    require(actor.report222()==treatment["cut"] and actor.export222()==treatment["export"]
                            and actor.teacher222 is None and not actor.network222.examples,
                            "cut state differs")
                if first==t:
                    inactive=deepcopy(actor,{id(actor.port.bank):actor.port.bank})
                    inactive.disable_external_votes()
                    off=NoWorld.call(inactive.decide,o,g)
                    alt=off,inactive.last["tokens"]
                    calls.clear()
                cmd=NoWorld.call(actor.decide,o,g)
                check_six(actor,o,cmd,t+1,calls,tally)
                calls.clear()
                act=cmd,actor.last["tokens"]
                require(act==moves[t],"non-reproducing policy",row["seed"],row["case"],t)
                tr=actor._report222
                mask=sum(1<<SITE[s] for s in tr["mask"])
                require(mask==int.from_bytes(codes[t*3:t*3+3],"little"),"different station",t)
                trace.update(repr((t,tr["decisions"])).encode())
                if earliest is None and actor.network222.stats["external_pivotal"]:
                    earliest=t+1
                if first==t:
                    require(earliest is not None,"no prior pivotal exposure")
                    diff=set(tr["mask"])^set(inactive._report222["mask"])
                    require(inactive.network222.stats["external_votes"]==
                            actor.network222.stats["external_votes"]-
                            sum(bool(ids[2] or ids[3]) for _,ids,_ in tr["decisions"]),
                            "ineligible external vote")
                    change=dict(step=t+1,actual=act,silenced=alt,native=other[t],
                                modified_sites=sorted(SITE[s] for s in diff),
                                action_changed=act[0]!=alt[0],
                                action_or_cost_changed=act!=alt,
                                reproduces_native=alt==other[t])
                receipt=advance(w,*act,part)
                NoWorld.call(actor.receive,receipt)
    require(actor.t==row["steps"] and treatment["network"]==actor.report222()
            and trace.hexdigest()==treatment["trace"],"history or verdict mismatch")
    return dict(group=row["group"],seed=row["seed"],case=row["case"],steps=actor.t,
                first_pivotal=earliest,change=change,six=dict(tally),source=sha256(jsonline(row).encode()).hexdigest())


def assess(job):
    row,folder,stamp=job
    file=folder/f'{row["group"]}-{row["seed"]}-{row["case"]}.json' if folder else None
    if file and file.exists():
        payload=json.loads(file.read_text())
        require(payload["source"]==sha256(jsonline(row).encode()).hexdigest()
                and payload["version"]==stamp,"changed mechanism cache")
    else:
        payload=dict(probe(row),version=stamp)
        if file:
            save_json(file,payload)
    return payload


def total(rows):
    result={}
    for group in STUDY:
        selected=[r for r in rows if r["group"]==group]
        x=[r["change"] for r in selected if r["change"]]
        counts=Counter()
        for r in selected:
            counts.update(r["six"])
        result[group]=dict(trajectories=len(selected),steps=sum(r["steps"] for r in selected),
                           routes=counts,first_divergence=len(x),
                           any_pivot=sum(r["first_pivotal"] is not None for r in selected),
                           immediate_action=sum(r["action_changed"] for r in x),
                           immediate_action_or_cost=sum(r["action_or_cost_changed"] for r in x),
                           native_reproduced=sum(r["reproduces_native"] for r in x),
                           different_sites=sum(bool(r["modified_sites"]) for r in x))
    return result


def run(data,workers,cache=None,partial=None):
    version=digest(Path(__file__))
    if cache:
        cache.mkdir(parents=True,exist_ok=True)
    lock=verify_lock()
    if partial:
        rows=(shard(file_for(partial,s),lock,s) for s in specs() if file_for(partial,s).exists())
    else:
        rows=(r for sp,r in valid(data))
    with ProcessPoolExecutor(workers) as pool:
        done=[]
        for i,payload in enumerate(pool.map(assess,((row,cache,version) for row in rows)),1):
            done.append(payload)
            if i%24==0:
                print("verified",i,flush=True)
    require(version==digest(Path(__file__)) and lock==verify_lock(),"file changed in run")
    return done


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--cache",type=Path)
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--partial",type=Path)
    p.add_argument("--data",type=Path,default=DATA)
    p.add_argument("--save",type=Path)
    arg=p.parse_args()
    items=run(arg.data,arg.workers,arg.cache,arg.partial)
    if arg.partial:
        print("checked available rows",len(items))
    else:
        if arg.save:
            path=arg.save/ROWS.name
            save_rows(path,items)
        else:
            path=ROWS
            require([jsonline(i) for i in items]==[jsonline(i) for i in load_rows(path)],"counterfactuals")
        results=dict(data=digest(arg.data),file=digest(path),groups=total(items))
        if arg.save:
            save_json(arg.save/RESULT.name,results)
        else:
            require(json.loads(RESULT.read_text())==results,"mechanism summary")
        print(jsonline(results["groups"]))
