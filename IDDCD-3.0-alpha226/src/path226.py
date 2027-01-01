"""Supplementary first differences. These are descriptions, not extra tests."""
from argparse import ArgumentParser
import json
from statistics import median

from analysis225 import finalize
from data219 import HERE,digest
from horizon224 import unpack
from lab225 import readback,require
import bridge226 as b


def fields(record):
    raw,flags,mask = record
    return dict(mask=mask,command=raw&7,fee=raw>>3&511,read=raw>>12&7,
                cross=raw>>15,route=flags&15,hit=bool(flags&32),severe=bool(flags&16))


def first(a,z):
    changes={}
    for i,(left,right) in enumerate(zip(a,z,strict=True),1):
        if left==right:
            continue
        l,r = fields(left),fields(right)
        require(l!=r,"ignored field")
        for f in l:
            if l[f]!=r[f] and f not in changes:
                changes[f]=i
    if changes:
        require("mask" in changes and min(changes.values())==changes["mask"],
                "difference preceded mask",changes)
    return changes


def inspect(origins,rows):
    merged=[]
    for origin,row in zip(origins,rows,strict=True):
        paths={a:unpack(r["actions"],b.POST) for a,r in row["arms"].items()}
        results={}
        for pair,old in origin["paths"].items():
            changes=first(paths[pair[0]],paths[pair[2]])
            require(changes.get("command")==old["first_action"] and
                    changes.get("mask")==old["first_mask"] and
                    (not changes)==old["same"],"mismatch",pair)
            results[pair]=changes
        merged.append(dict(seed=origin["seed"],pairs=results))
    report={}
    for pair in merged[0]["pairs"]:
        results=[d["pairs"][pair] for d in merged]
        changed = {}
        for what in fields((0,0,0)):
            times=[f[what] for f in results if what in f]
            changed[what]=dict(n=len(times),median=median(times) if times else None)
        early=[]
        for z,event in zip(merged,results,strict=True):
            billed=min(event.get(field,b.POST+1) for field in ("fee","read","cross"))
            if billed<event.get("command",b.POST+1):
                early.append(z["seed"])
        report[pair]=dict(identical=results.count({}),times=changed,
                          earlier_price_or_lookup=len(early),example=early[0] if early else None)
    return dict(summary=report,records=merged)


def analyze():
    jobs=b.specs()
    lock=b.check()
    primary=HERE/(b.NAME+".json")
    main=json.loads(primary.read_bytes())
    archive=digest(HERE/(b.NAME+".jsonl.gz"))
    require(main["lock"]==lock and main["archive"]==archive and
            [d["seed"] for d in main["details"]]==[s[0] for s in jobs],"wrong study")
    data=inspect(main["details"],readback(b.NAME,lock,jobs))
    data.update(archive=archive,lock=lock,main=digest(primary),source=digest(HERE/"path226.py"))
    return data


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--dev",action="store_true")
    p.add_argument("--write",action="store_true")
    a=p.parse_args()
    if a.dev:
        import check_bridge226 as audit
        x=inspect([audit.inspect(k,r) for k,r in zip(b.specs(True),audit.dev(),strict=True)],audit.dev())
        print(x["records"][0])
    else:
        finalize("path226.json",analyze(),a.write)
