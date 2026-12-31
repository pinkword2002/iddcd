"""Exploratory decomposition of the two permissions using stored branch actions only."""
from argparse import ArgumentParser
from collections import Counter
import gzip
import json
from pathlib import Path
from random import Random
from statistics import fmean

from audit_check221 import ensure, intervals, signature, step
from audit_check223 import HOME, TESTS, WORLD, rebuild


def credit(s):
    """Amounts are twice the reduction in severe steps. Preserve exact half-steps."""
    v=s["00"]-s["10"]+s["01"]-s["11"]
    g=s["00"]-s["01"]+s["10"]-s["11"]
    r=2*(s["native"]-s["00"])
    ensure(v+g+r==2*(s["native"]-s["11"]),"unallocated exposure")
    return {"V":v,"G":g,"R":r}


def bound(seed,item):
    c=rebuild(seed)
    state=c.root
    for i,k in enumerate(item["train"]["actions"]):
        state=step(c,"prefix",i,state,k%8,k//8%512)[0]
    streams=[item["forks"]["11"]["scene"][tag]["actions"] for tag in TESTS]
    fresh={}
    for j in range(34):
        p,q=(actions[j] for actions in streams)
        ensure(p==q,"distinct early plan")
        outcomes=[step(c,tag,1024+j,state,p%8,p//8%512) for tag in TESTS]
        ensure(outcomes[0]==outcomes[1],"early evidence")
        pos=state[0]
        state,role,_,_=outcomes[0]
        if j>=18 and role>=0:
            fresh[pos]=role
    retained,changed=[c.schedules[k][1058][0] for k in TESTS]
    first=c.schedules["hold"][1024][1]
    at_risk=[s for s in fresh if (first>>s)&1]
    ensure(all(fresh[s]==retained[s] and fresh[s]!=changed[s] for s in at_risk),
           "paired validity did not reverse")
    ensure(set(at_risk)=={s for s in fresh if retained[s]!=changed[s]},"wrong family")
    return dict(first=item["forks"]["11"]["first"],fresh=len(fresh),ambiguous=len(at_risk))


def statistics(rows):
    rng=Random(32399803)
    weights=[]
    for _ in range(50000):
        freq=bytearray(len(rows))
        for i in rows:
            freq[rng.randrange(len(rows))]+=1
        weights.append(bytes(freq))
    answer={}
    for tag in TESTS:
        groups={}
        for name in ("V","G","R"):
            amounts=[r[tag][name] for r in rows]
            a,b=intervals(amounts,weights,6)
            groups[name]=dict(mean=fmean(amounts)/2432,interval=[a/2432,b/2432],
                              positive=sum(z>0 for z in amounts),negative=sum(z<0 for z in amounts),
                              tied=amounts.count(0))
        answer[tag]=groups
    opportunities=[r["bound"]["ambiguous"] for r in rows]
    return dict(credit=answer,worlds=sum(i>0 for i in opportunities),
                ambiguous=sum(opportunities),fresh=sum(r["bound"]["fresh"] for r in rows),
                delays={str(i):n for i,n in Counter(r["bound"]["first"]-34 for r in rows).items()})


def analyze(root):
    data=root/"audit223.jsonl.gz"
    audit=json.loads((root/"audit223.json").read_bytes())
    ensure(signature(data)==audit["sha256"],"archive")
    rows=[]
    with gzip.open(data,"rt") as log:
        for seed in WORLD:
            p,n,b=[json.loads(next(log)) for i in range(3)]
            ensure([a["arm"] for a in (p,n,b)]==["11","222","native"] and
                   all(a["seed"]==seed for a in (p,n,b)),"incomplete cohort")
            record=dict(seed=seed,bound=bound(seed,p))
            for t in TESTS:
                amounts={name:r["scene"][t]["metrics"]["S"]*1216 for name,r in
                         (p["forks"] | b["forks"]).items()}
                ensure(all(abs(q-round(q))<1.e-9 for q in amounts.values()),"bad count")
                record[t]=credit({k:round(v) for k,v in amounts.items()})
            rows.append(record)
        ensure(next(log,None) is None,"tail")
    return dict(archive=signature(data),source=signature(HOME/"audit_value223.py"),
                plan=signature(HOME/"audit_value_plan223.md"),rows=rows,report=statistics(rows))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HOME)
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    output=args.root/"audit_value223.json"
    result=analyze(args.root)
    if args.write:
        with output.open("x",encoding="utf8") as f:
            json.dump(result,f,indent=2,sort_keys=True)
            f.write("\n")
    else:
        ensure(result==json.loads(output.read_bytes()),"exploratory results changed")
    print(json.dumps(result["report"],sort_keys=True))
