"""Independent verification of 76 paired intervals. Read raw action bytes directly."""
from argparse import ArgumentParser
from base64 import b64decode
from collections import defaultdict,Counter
from fractions import Fraction as F
from functools import lru_cache
from math import isclose
from pathlib import Path
from random import Random
from unittest.mock import patch
from zlib import decompress
import json

from data219 import HERE,load_rows,digest,save_json,jsonline
import integer223 as previous

require=previous.test


@lru_cache(maxsize=5)
def reindex(n):
    rng=Random(32419087+n)
    return [bytes(rng.randrange(n) for _ in range(n)) for _ in range(50000)]


def endpoints():
    main="adaptive224"
    for dest in ("adaptive223","adaptive222","native222","rival224","rival223","rival222"):
        yield "primary","relation",main,dest,"S",6
    for dest in ["native","sham","raw","short","nopair","noveto","fixed","norisk","nograde",
                 "predict","quiet","fixedprob","oldmap"]:
        yield "mechanism","relation" if dest in ("native","sham") else "subset",main,dest+"224","S",13
    for q in ("blank","all","sample","positive","legacy","shuffle","unsafe"):
        yield "transfer","transfer",{"shuffle":"equal","unsafe":"all"}.get(q,"joint"),q,"S",7
    for base in ("adaptive223","adaptive222"):
        for scope in ("relation","single12","wide48","stable","duration"):
            for field in ("S","C","D","L","Y"):
                if field=="S" and scope=="relation":
                    continue
                yield "protection",scope,main,base,field,48
    for dest in ("fixed224","noveto224"):
        yield "continuous","duration",main,dest,"S",2


def build(path):
    table=defaultdict(lambda:defaultdict(list))
    length=trials=0
    for row in load_rows(path):
        k=row["seed"]
        label=row["case"] if row["group"]=="guard" else row["group"]
        before=0 if label=="transfer" else 1024
        block={}
        for name,m in row["arms"].items():
            raw=decompress(b64decode(m["actions"],validate=True))
            length+=row["steps"]
            trials+=1
            require(len(raw)==3*row["steps"],"short archive")
            severe=bytes((f>>4)&1 for f in raw[3*before+2::3])
            n=len(severe)
            s=m["post"]
            run=max(map(len,severe.split(bytes(1))))
            total=sum(severe)
            require(s["S"]==total/n and s["n"]==n and run==s["L"] and
                    s["C"]==round(s["C"]*n)/n,"literal suffix mismatch")
            block[name]=dict(S=F(total,n),C=F(round(n*s["C"]),n),D=F(s["D"]),Y=F(s["Y"]),L=F(run))
        table[label][k].append(block)
        if label=="relation" and 32410000<=k<32410064:
            table["subset"][k].append(block)
    require(length==21529600 and trials==8648,"incomplete study")
    return table


def calculate(root):
    raw=root/"runs224.jsonl.gz"
    report=root/"results224.json"
    records=json.loads(report.read_bytes())
    require(records["archive"]==digest(raw),"wrong source file")
    table=build(raw)
    results={}
    counts=Counter()
    with patch.object(previous,"draws",reindex):
        for spec,actual in zip(endpoints(),records["contrasts"],strict=True):
            family,group,a,b,field,width=spec
            require(spec[:-1]==tuple(actual[f] for f in ("family","cohort","first","second","metric")),
                    "comparison omitted or reordered",spec)
            sample=table[group]
            require(len(sample)==actual["worlds"] and records["families"][family]==width,
                    "wrong independent units")
            tol=previous.MARGIN[field] if family=="protection" else None
            row,diag=previous.contrast(sample,a,b,field,width,tol)
            require(float(tol or 0)==actual["margin"],"tolerance")
            for key,val in row.items():
                if key in ("mean","interval"):
                    left=val if key=="interval" else [val]
                    right=actual[key] if key=="interval" else [actual[key]]
                    require(all(isclose(x,y,rel_tol=0.,abs_tol=2e-14)
                            for x,y in zip(left,right,strict=True)),key,spec,left,right)
                else:
                    require(val==actual[key],key,spec,val,actual[key])
            for x,y in zip(diag["omit_one_mean_range"],actual["omit_one_range"],strict=True):
                require(isclose(x,y,rel_tol=0.,abs_tol=2e-14),"leave-one-out mismatch")
            counts[family]+=row["passed"]
            results["/".join(spec[:5])]=diag
    require(len(results)==76 and counts==Counter(records["claims"]["passes"]),"summary flags")
    return dict(archive=digest(raw),stats=digest(report),count=len(results),passes=dict(counts),
                sensitivity=results)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--save",type=Path)
    args=p.parse_args()
    report=calculate(args.root)
    if args.save:
        require(not args.save.exists(),"choose a fresh path")
        save_json(args.save,report)
    else:
        require(report==json.loads((args.root/"integer224.json").read_bytes()),"interval check changed")
    print(report["count"],jsonline(report["passes"]))
