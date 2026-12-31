"""Descriptive continuous-use stress test. Never reset the individual or physical state."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
from unittest.mock import patch
import json

import audit_check221 as numeric
import audit_rights223 as rights
import bench223 as b
import calibrate221
import check223
from data219 import HERE,digest,jsonline,save_json,save_rows,load_rows
from physical221 import decode

SEEDS=range(32380000,32380012)
SUBJECT=32389001
CASES=("pair","cycle","split","relay")
ARMS=(b.OWN,b.OLD,"native223")
BLOCK=2240
N=5*BLOCK
DATA="duration223.jsonl.gz"
OUTPUT="duration223.json"
LOCK=HERE/"duration_lock223.json"
require=b.require


def contract():
    files=("duration223.py","duration_plan223.md","check223.py","audit_rights223.py",
           "audit_check221.py","audit221.py","scenarios221.py")
    return dict(main=b.lock(),files={k:digest(HERE/k) for k in files},seeds=list(SEEDS),
                coin=SUBJECT,cases=list(CASES),arms=list(ARMS),segment=BLOCK,steps=N)


def check():
    require(contract()==json.loads(LOCK.read_bytes()),"continuation contract")
    return digest(LOCK)


def specs():
    rng=Random(SUBJECT)
    for index,k in enumerate(SEEDS):
        yield "duration",k,CASES[index%4],rng.getrandbits(64),N,ARMS


def world(seed,scene,n):
    # Create the simulator only once. Other segment maps are static schedule templates.
    offset=CASES.index(scene)
    w=None
    parts=[]
    for i in range(5):
        obj,schedule=calibrate221.world(seed,CASES[(offset+i)%4],BLOCK)
        if w is None:
            w=obj
        parts.extend(schedule)
    require(sum(t.count for t in parts)==n==N,"duration")
    return w,parts


def calendar(seed,scene,n):
    """Rebuild the whole path using a second implementation of the intervention calendar."""
    require(n==N and numeric.DAYS==BLOCK,"calendar size")
    with patch.object(numeric,"DAYS",n):
        c=numeric.Calendar(seed)
    h=sha256()
    ticks=[]
    for t,(trend,w,a,rate,bad) in enumerate(c.draw):
        name=numeric.SCENES[(numeric.SCENES.index(scene)+t//2240)%4]
        roles,mask,i=c.schedules[name][t%2240]
        h.update(pack("<20BIB",*roles,mask,i))
        drift=tuple(v+.02 if j==i else v for j,v in enumerate(trend))
        off=frozenset(j for j in range(20) if mask & (1<<j))
        ticks.append((c.graph,c.button,roles,off,drift,w,a,rate,bad))
    require(len(ticks)==N,"ticks missing")
    return c.root,ticks,{},h.hexdigest()


def generate(spec):
    with patch.object(b.b,"world",world):
        return dict(b.simulate(spec),lock=check())


def examine(arg):
    spec,row=arg
    b.matches(row,spec,check())
    require(row["packets"] is None,"unexpected transfer")
    with patch.object(check223,"calendar",calendar):
        physics=check223.row_check(spec,row,False)
    _,k,c,stream,_,_=spec
    main=row["arms"][b.OWN]
    with patch.object(rights,"calendar",calendar):
        rights.replay(k,c,N,stream,main)
    saved={m:decode(a["actions"],N) for m,a in row["arms"].items()}
    blocks=[]
    for t in range(5):
        start=max(t*BLOCK,1024)
        stop=(t+1)*BLOCK
        data={m:v[3*start:3*stop] for m,v in saved.items()}
        events=[r for r in main["windows"] if start<r[0]<=stop]
        high={m:sum((v>>4)&1 for v in raw[2::3]) for m,raw in data.items()}
        commands={m:sum((i&7)!=(j&7) for i,j in zip(data[b.OWN][::3],raw[::3],strict=True))
                  for m,raw in data.items() if m!=b.OWN}
        blocks.append(dict(n=stop-start,windows=len(events),allowed=sum(sum(z[5]) for z in events),
                           severe=high,commands=commands))
    require(sum(x["windows"] for x in blocks)==main["summary"]["starts"],"start count")
    for m in ARMS:
        require(sum(x["severe"][m] for x in blocks)/(N-1024)==row["arms"][m]["post"]["S"],
                "post outcome")
    return physics,dict(seed=k,first=c,blocks=blocks)


def total(group):
    n=sum(r["n"] for r in group)
    return dict(n=n,windows=sum(r["windows"] for r in group),active=sum(r["windows"]>0 for r in group),
                allowed=sum(r["allowed"] for r in group),S={m:sum(r["severe"][m] for r in group)/n for m in ARMS},
                different={m:sum(r["commands"][m] for r in group) for m in ARMS[1:]})


def validate(data,workers):
    counts=Counter()
    paths=[]
    with ProcessPoolExecutor(workers) as pool:
        for checked,row in pool.map(examine,zip(specs(),load_rows(data),strict=True)):
            counts.update(checked)
            paths.append(row)
    require(counts["physical_steps"]==403200 and len(paths)==12,"audit sample")
    blocks=[total([r["blocks"][i] for r in paths]) for i in range(5)]
    combined=total([item for row in paths for item in row["blocks"]])
    combined["active"]=sum(any(x["windows"]>0 for x in r["blocks"]) for r in paths)
    return dict(lock=check(),archive=digest(data),checked=dict(counts),paths=paths,parts=blocks,total=combined)


if __name__=="__main__":
    ap=ArgumentParser()
    g=ap.add_mutually_exclusive_group()
    g.add_argument("--lock",action="store_true")
    g.add_argument("--run",action="store_true")
    ap.add_argument("--workers",type=int,default=1)
    ap.add_argument("--root",type=Path,default=HERE)
    opt=ap.parse_args()
    if opt.lock:
        require(not LOCK.exists(),"locked")
        save_json(LOCK,contract())
        print(check())
        raise SystemExit
    check()
    archive=opt.root/DATA
    output=opt.root/OUTPUT
    if opt.run:
        require(not archive.exists() and not output.exists(),"choose a clean directory")
        def records(pool):
            for i,row in enumerate(pool.map(generate,specs()),1):
                print("completed worlds",i,flush=True)
                yield row
        with ProcessPoolExecutor(opt.workers) as pool:
            save_rows(archive,records(pool))
    report=validate(archive,opt.workers)
    if opt.run:
        save_json(output,report)
    else:
        require(report==json.loads(output.read_bytes()),"different duration table")
    print(jsonline([report["total"],report["parts"]]))
