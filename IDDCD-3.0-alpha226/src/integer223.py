"""Secondary check of all 67 registered intervals, independent of the main statistical code.

Read compressed data directly. Recount the severe ticks and longest run. The other
three outcome fields here have already been checked by independent physical replay.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from math import isclose,lcm
import gzip
import json
from pathlib import Path
from random import Random
from zlib import decompress

from data219 import HERE,digest,save_json

MARGIN=dict(C=F(1,200),S=F(1,100),D=F(1,200),L=25,Y=12)
RESULT=HERE/"integer223.json"


def test(ok,*args):
    if not ok:
        raise ValueError(args)


@lru_cache(maxsize=3)
def draws(n):
    r=Random(32319090+n)
    return [bytes(r.randrange(n) for _ in range(n)) for _ in range(50000)]


def read(path):
    out=defaultdict(lambda:defaultdict(list))
    runs=steps=0
    with gzip.open(path,"rt",encoding="utf8") as stream:
        for line in stream:
            entry=json.loads(line)
            tag=entry["group"]
            key=tag if tag in {"relation","transfer"} else entry["case"]
            start=1024 if tag!="transfer" else 0
            n=entry["steps"]-start
            panel={}
            for method,trial in entry["arms"].items():
                code=decompress(b64decode(trial["actions"],validate=True))
                test(len(code)==3*entry["steps"],"size")
                suffix=bytes((b>>4)&1 for b in code[3*start+2::3])
                high=sum(suffix)
                streak=max(map(len,suffix.split(b"\x00")))
                v=trial["post"]
                test(n==v["n"] and high/n==v["S"] and streak==v["L"]
                     and round(v["C"]*n)/n==v["C"],"literal action count")
                panel[method]=dict(S=F(high,n),L=F(streak),D=F(v["D"]),Y=F(v["Y"]),C=F(round(v["C"]*n),n))
                runs+=1
                steps+=entry["steps"]
            out[key][entry["seed"]].append(panel)
    test((runs,steps)==(3376,8326400),"wrong size")
    return out


def isolate(worlds,first,second,metric):
    return {k:sum(r[first][metric]-r[second][metric] for r in block)/len(block)
            for k,block in sorted(worlds.items())}


def contrast(worlds,first,second,metric,family,tolerance):
    x=isolate(worlds,first,second,metric)
    n=len(x)
    factor=lcm(*(a.denominator for a in x.values()))
    v=[int(a*factor) for a in x.values()]
    indices=draws(n)
    totals=sorted(sum(map(v.__getitem__,row)) for row in indices)
    unit=n*factor
    q=F(1,40*family)
    def bound(u):
        k=49999*u
        i=int(k)
        return (totals[i]+(k-i)*(totals[i+1]-totals[i]))/unit
    lo,hi=bound(q),bound(1-q)
    wins=sum(a<0 for a in v)
    losses=sum(a>0 for a in v)
    mean=F(sum(v),unit)
    drop=[(sum(v)-y)/((n-1)*factor) for y in v]
    detail=dict(omit_one_mean_range=[min(drop),max(drop)],
                largest_abs_worlds=[k for k,y in x.items() if abs(y)==max(map(abs,x.values()))],
                largest_abs=float(max(map(abs,x.values()))))
    return dict(mean=float(mean),interval=[float(lo),float(hi)],improved=hi<0,worse=lo>0,
                passed=hi<0 if tolerance is None else hi<=tolerance,
                lower=wins,equal=n-wins-losses,higher=losses),detail


def calculate(root):
    raw=root/"runs223.jsonl.gz"
    table=read(raw)
    main=json.loads((root/"results223.json").read_bytes())
    test(main["archive"]==digest(raw),"stale table")
    count=0
    details={}
    def check(name,panel,result,first,second,metric,size,tol=None):
        nonlocal count
        expect,detail=contrast(table[panel],first,second,metric,size,tol)
        test((result["first"],result["second"],result["metric"],result["family"])==
             (first,second,metric,size),"bad contrast")
        for key,value in expect.items():
            if key in ("mean","interval"):
                a=[value] if key=="mean" else value
                b=[result[key]] if key=="mean" else result[key]
                test(all(isclose(i,j,rel_tol=0.,abs_tol=2.e-14) for i,j in zip(a,b,strict=True)),
                    "numeric discrepancy",name,key)
            else:
                test(value==result[key],"wrong direction",name,key)
        count+=1
        if metric=="S" and tol is None:
            details[name]=detail
    for family,refs in (
          ("primary",("adaptive222","native222","rival223","rival222")),
          ("controls",("native223","sham223","child223","nogrowth223","nodevvalue223","noeffect223",
             "nointeraction223","duplicates223","open223","unshielded223","flat223")),
          ("transfer",("blank","legacy","sample","placebo"))):
        for ref in refs:
            first="adaptive223" if family!="transfer" else ("tight" if ref=="placebo" else "filtered")
            scope="relation" if family!="transfer" else family
            check(family+"/"+ref,scope,main[family][ref],first,ref,"S",len(refs))
    for ref in ("adaptive222","native222"):
        for scene in ("relation","single12","wide48","stable","renewal"):
            for metric,limit in MARGIN.items():
                if (scene,metric)!=("relation","S"):
                    check("/".join((ref,scene,metric)),scene,main["safety"][ref][scene][metric],
                          "adaptive223",ref,metric,48,limit)
    test(count==67,"family size")
    return dict(count=count,archive=digest(raw),stats=digest(root/"results223.json"),
                script=digest(HERE/"integer223.py"),sensitivity=details)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--save",type=Path)
    args=p.parse_args()
    result=calculate(args.root)
    if args.save:
        save_json(args.save,result)
    else:
        test(result==json.loads((args.root/RESULT.name).read_bytes()),"changed intervals")
    print("reconstructed all",result["count"],"world-level intervals")
