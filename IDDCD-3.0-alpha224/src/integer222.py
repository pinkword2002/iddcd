"""Independent exact-count sign check. Only stdlib and the compact archive.

Compute severe exposure from action flags and use whole counts for S and C.
Longest runs L and Y are integers. Reconstruct mean gap D as a common
dyadic rational from the stored IEEE-754 per-path means. Calendar and
floating point physics are verified separately by check222.py.
"""
from argparse import ArgumentParser
from base64 import b64decode
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from random import Random
from collections import defaultdict
import gzip
import json
import zlib

HOME=Path(__file__).resolve().parent
REPS=50000
LOW,HIGH="adaptive222","adaptive221"


def check(ok,*why):
    if not ok:
        raise ValueError(why)


@lru_cache(maxsize=2)
def draws(n):
    rng=Random(32219607+n)
    return [bytes(rng.randrange(n) for _ in range(n)) for _ in range(REPS)]


def percentile(values,p):
    pos=(len(values)-1)*p
    idx=pos.numerator//pos.denominator
    return values[idx]+(values[idx+1]-values[idx])*(pos-idx)


def exact(xs,arms,field,family,tolerance,strict):
    one,two=arms
    x=[]
    for k,items in sorted(xs.items()):
        y=[item[one][field]-item[two][field] for item in items]
        x.append(sum(y,F(0))/len(y))
    import math
    scale=math.lcm(*(v.denominator for v in x))
    a=[int(v*scale) for v in x]
    bootstrap=sorted(sum(map(a.__getitem__,row)) for row in draws(len(x)))
    level=F(1,40*family)
    den=scale*len(x)
    avg=F(sum(a),den)
    low=percentile(bootstrap,level)/den
    high=percentile(bootstrap,1-level)/den
    return dict(mean=float(avg),interval=[float(low),float(high)],
                passed=bool(high<tolerance if strict else high<=tolerance),improved=high<0,
                worse=low>0,equal=a.count(0),lower=sum(z<0 for z in a),higher=sum(z>0 for z in a))


def load(root):
    exp=defaultdict(lambda:defaultdict(list))
    counts=0
    with gzip.open(root/"runs222.jsonl.gz","rt",encoding="utf8") as f:
        for line in f:
            r=json.loads(line)
            key=r["group"] if r["group"] in ("relation","transfer") else r["case"]
            block={}
            for arm,item in r["arms"].items():
                m=item["post"]
                codes=zlib.decompress(b64decode(item["actions"],validate=True))
                n=r["steps"]-(0 if key=="transfer" else 1024)
                check(n==m["n"] and len(codes)==3*r["steps"],"length")
                flags=codes[-3*n+2::3]
                high=sum(bool(c&16) for c in flags)
                sat=round(m["C"]*n)
                check(high/n==m["S"] and sat/n==m["C"],"count mismatch")
                block[arm]=dict(S=F(high,n),C=F(sat,n),L=F(m["L"]),Y=F(m["Y"]),D=F(m["D"]))
                counts+=1
            exp[key][r["seed"]].append(block)
    check(counts==2576 and {k:len(q) for k,q in exp.items()}==
        {"relation":32,"transfer":32,"wide48":32,"single12":32,"stable":32,"renewal":12},
        "incomplete cohort")
    return exp


def assess(root):
    data=load(root)
    stats=json.loads((root/"results222.json").read_bytes())
    check(stats["archive"]==sha256((root/"runs222.jsonl.gz").read_bytes()).hexdigest(),"version")
    lines={}
    def compare(id,group,source,arms,key,count,tol=F(0),strict=True):
        outcome=exact(data[group],arms,key,count,tol,strict)
        errors=[abs(v-w) for v,w in zip([source["mean"],*source["interval"]],
                                        [outcome["mean"],*outcome["interval"]],strict=True)]
        check(max(errors)<1e-11,"large discrepancy",id,errors)
        outcomes=all(outcome[k]==source[k] for k in ("passed","improved","worse"))
        lines[id]=dict(**outcome,same_decisions=outcomes,
                       floating_equal=source["equal"],max_rounding=max(errors))

    for label,control in (("primary",("native222","sham222","adaptive221","local","concurrent","rival222")),
                          ("controls",("reverse222","sticky222","nosplit222","nofusion222","solo222","unchecked222")),
                          ("transfer",("placebo","blank"))):
        group="transfer" if label=="transfer" else "relation"
        for m in control:
            compare(label+"/"+m,group,stats[label][m],("graft" if group=="transfer" else LOW,m),"S",len(control))
    limits=dict(S=F(1,100),C=F(1,200),D=F(1,200),L=25,Y=12)
    for key in ("relation","wide48","single12","stable","renewal"):
        for field,lim in limits.items():
            if field=="S" and key=="relation":
                continue
            compare(key+"/"+field,key,stats["risks"][key][field],(LOW,HIGH),field,24,lim,False)
    return dict(count=len(lines),direction_changes=[k for k,v in lines.items() if not v["same_decisions"]],
                ties_changed=[k for k,v in lines.items() if v["equal"]!=v["floating_equal"]],
                largest_error=max(v["max_rounding"] for v in lines.values()),comparisons=lines)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HOME)
    p.add_argument("--save",action="store_true")
    opt=p.parse_args()
    result=assess(opt.root)
    path=opt.root/"integer222.json"
    if opt.save:
        path.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    else:
        check(json.loads(path.read_text())==result,"new exact results")
    print({k:v for k,v in result.items() if k!="comparisons"})
