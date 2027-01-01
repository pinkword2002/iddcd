"""Frozen 225 two-switch contrasts and descriptive histories, world paired."""
from argparse import ArgumentParser
from collections import defaultdict
from statistics import fmean
from calibrate221 import calendar
from data219 import HERE,digest,save_json,jsonline
from lab225 import readback,require
from factor225 import ARMS,FAMILIES,NAME,SIZE,H,INTERVAL,specs,check
from horizon224 import unpack
from horizon224_check import physics
from stats220 import resamples
from stats223 import integer_pair

EDGES = (("H0","R0"),("H1","R1"),("H1","H0"),("R1","R0"))


def first(a,b,f):
    return next((i for i,(x,y) in enumerate(zip(a,b,strict=True),1) if f(x)!=f(y)),None)


def extract(spec,data):
    at = data["start"]
    if at is None:
        return None
    state,ticks,*_ = calendar(spec[0],spec[1],SIZE)
    prefix = unpack(data["prior"],at)
    last = physics(prefix,state,ticks,0,[])[0][-1]
    require(max(last[1])>=.75,"mistimed trigger")
    paths,scores,edges = {},{},{}
    for arm,branch in data["arms"].items():
        path = paths[arm] = unpack(branch["path"],H)
        states,costs = physics(path,last,ticks,at,prefix[-31:])
        dangerous = [int(max(s[1])>=.75) for s in states[1:]]
        scores[arm] = dict(a=sum(dangerous[:12]),b=sum(dangerous[:48]),c=sum(dangerous),
                    tail=sum(dangerous[48:]),loss=fmean(costs),
                    additional=next((k for k,z in enumerate(dangerous) if not z),H),
                    unrecovered=int(all(dangerous)))
    for i,j in EDGES:
        x,y = paths[i],paths[j]
        change = first(x,y,lambda r:r[2])
        command = first(x,y,lambda r:r[0]&7)
        edges[i+"-"+j] = (change or H+1,command or H+1)
    return dict(at=at,scores=scores,edges=edges,versions=len(data["versions"]),
                offer=int(data["arms"]["H0"]["offer"] is not None))


def compare(rows,seed):
    n = len(rows)
    result = dict(triggered=n)
    if not n:
        return result
    result.update(offer=sum(r["offer"] for r in rows),versions=sum(r["versions"] for r in rows))
    result["arms"] = {a:{k:fmean(r["scores"][a][k] for r in rows)/unit for k,unit in
        dict(a=12,b=48,c=H,tail=144,loss=1,additional=1,unrecovered=1).items()} for a in ARMS}
    draws = resamples(n,seed,50000)
    diffs = {}
    for a,b in EDGES:
        diffs[a+"-"+b] = [r["scores"][a]["c"]-r["scores"][b]["c"] for r in rows]
    diffs["interaction"] = [x-y for x,y in zip(diffs["H1-R1"],diffs["H0-R0"],strict=True)]
    result["effects"] = effects = {}
    for label,values in diffs.items():
        e = integer_pair(values,H,draws,10)
        e["constant"] = len(set(values))==1
        if e["constant"]:
            e.update(passed=False,improved=False,worse=False)
        if label!="interaction":
            x,y = zip(*(r["edges"][label] for r in rows),strict=True)
            e.update(input1=x.count(1),action1=y.count(1),input12=sum(i<=12 for i in x),
                     action12=sum(i<=12 for i in y),action192=sum(i<=H for i in y),
                     later_only=sum(i>12 and j<=H for i,j in zip(x,y)),
                     first_input=fmean(i for i in x if i<=12) if min(x)<=12 else None,
                     first_command=fmean(i for i in y if i<=H) if min(y)<=H else None)
        effects[label] = e
    return result


def result():
    seal = check()
    ss = specs()
    groups = defaultdict(list)
    total = 0
    for spec,data in zip(ss,readback(NAME,seal,ss),strict=True):
        e = extract(spec,data)
        if e:
            groups[spec[-1]].append(e)
        total += (data["start"]+len(ARMS)*H) if e else SIZE-H+1
    return dict(seal=seal,source=digest(HERE/"factor225.jsonl.gz"),steps=total,
                groups={k:dict(compare(groups[k],32512891+j),designed=n)
                        for j,(k,_,n) in enumerate(FAMILIES)})


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    data=result()
    path=HERE/"factor_stats225.json"
    if args.write:
        save_json(path,data)
    else:
        import json
        require(json.loads(path.read_bytes())==data,"different intervention result")
    for name,g in data["groups"].items():
        print(name,g["triggered"],g.get("offer"),[round(100*z["c"],3) for z in g.get("arms",{}).values()])
        for k,r in g.get("effects",{}).items():
            print(k,*[round(100*x,3) for x in (r["mean"],*r["interval"])],
                  r.get("input12"),r.get("action12"),r.get("action192"))
