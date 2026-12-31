"""Precommitted paired analyses. The unit is a world (donor + recipients for transfer)."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from itertools import groupby
from math import fsum
from pathlib import Path
from statistics import fmean
import json

import bench223 as b
from data219 import HERE,digest,jsonline,save_json
from physical221 import decode
from rights223 import STAT
from stats220 import resamples,paired
from stats222 import FLOW

OUTPUT=HERE/"results223.json"
GUARD=dict(S=.010,C=.005,D=.005,L=25,Y=12)
FIELDS=(*GUARD,"late","fees","hits","paid")
OWN=b.OWN
require=b.require


def percentile(x,p):
    j,r=divmod((len(x)-1)*p.numerator,p.denominator)
    return x[j]+Fraction(r,p.denominator)*(x[j+1]-x[j])


def integer_pair(x,unit,draws,family,margin=0.,strict=True):
    require(x and all(type(v) is int for v in x) and unit>0 and family>0
            and len(draws[0])==len(x),"paired counts")
    n=len(x)
    boot=sorted(sum(map(x.__getitem__,idx)) for idx in draws)
    tail=Fraction(1,40*family)
    a,z=(percentile(boot,p)/(unit*n) for p in (tail,1-tail))
    target=Fraction(str(margin))
    return dict(mean=sum(x)/(unit*n),interval=[float(a),float(z)],margin=margin,strict=strict,
                passed=z<target if strict else z<=target,improved=z<0,worse=a>0,
                lower=sum(v<0 for v in x),equal=x.count(0),higher=sum(v>0 for v in x))


def differences(rows,first,second,metric):
    groups=[list(group) for _,group in groupby(rows,lambda r:r["seed"])]
    size=len(groups[0])
    n=rows[0]["arms"][first]["post"]["n"]
    require(len(groups)==len({r["seed"] for r in rows}) and
            all(len({r["case"] for r in group})==len(group)==size for group in groups),"unbalanced worlds")
    def value(post):
        require(post["n"]==n,"different horizons")
        if metric in ("L","Y","D"):
            return post[metric]
        require(metric in ("S","C"),"unregistered endpoint")
        z=post[metric]*n
        require(abs(z-round(z))<1e-9,"non-integral steps")
        return round(z)
    x=[]
    for group in groups:
        changes=[value(r["arms"][first]["post"])-value(r["arms"][second]["post"]) for r in group]
        x.append(fsum(changes)/size if metric=="D" else sum(changes))
    return x,size*(n if metric in ("S","C") else 1)


def compare(rows,first,second,metric,family,tol=0.,strict=True):
    x,unit=differences(rows,first,second,metric)
    n=len(x)
    draws=resamples(n,b.DRAWS+n,b.REPS)
    if metric=="D":
        result=paired(x,draws,family,tol,strict=strict)
        unit=1
    else:
        result=integer_pair(x,unit,draws,family,tol,strict)
    result.update(first=first,second=second,metric=metric,family=family,n=n,
                  worst=max(x)/unit,best=min(x)/unit)
    if metric=="S":
        result.update(above_one_point=sum(100*v>unit for v in x),
                      below_minus_one_point=sum(100*v<-unit for v in x))
    return result


def movement(rows,m,q):
    total=ties=cost=improved=worse=0
    seeds=set()
    no_shift=0
    for r in rows:
        n=r["steps"]
        start=0 if r["group"]=="transfer" else b.WARM
        a,b1=(r["arms"][j] for j in (m,q))
        first,second=(decode(s["actions"],n)[3*start:] for s in (a,b1))
        commands=sum((i&7)!=(j&7) for i,j in zip(first[::3],second[::3],strict=True))
        total+=commands
        if commands:
            seeds.add(r["seed"])
        ties+=not commands
        cost+=first!=second
        improved+=a["post"]["S"]<b1["post"]["S"]
        worse+=a["post"]["S"]>b1["post"]["S"]
        no_shift+=a.get("masks")==b1.get("masks")
    return dict(trajectories=len(rows),same_commands=ties,worlds_with_changed_commands=len(seeds),
                differing_commands=total,distinct_ledgers=cost,identical_mask_streams=no_shift,
                paths_lower_S=improved,paths_higher_S=worse)


def average(rows,m):
    return {key:fmean(r["arms"][m]["post"][key] for r in rows) for key in FIELDS}


def describe(rows,m):
    out=average(rows,m)
    values=[r["arms"][m] for r in rows]
    out.update(trajectories=len(rows),physical_steps=sum(r["steps"] for r in rows),
               total_tokens=sum(r["tokens"] for r in values),
               severe_steps=sum(round(r["post"]["S"]*r["post"]["n"]) for r in values),
               assessed_steps=sum(r["post"]["n"] for r in values))
    routes=Counter()
    for r in values:
        routes.update(r["routes"])
    out["routes"]=dict(routes)
    if "network" not in values[0]:
        return out
    out.update(max_nodes=max(v["network"]["peak"] for v in values),
               totals={k:sum(v["network"][k] for v in values) for k in FLOW},
               post_totals={k:sum(v["network"][k]-v["cut"][k] for v in values) for k in FLOW},
               valid_suspended=sum(v["masked_valid"] for v in values),
               stale_suspended=sum(v["masked_stale"] for v in values),
               pivotal_paths=sum(bool(v["network"]["external_pivotal"]) for v in values))
    require(out["valid_suspended"]+out["stale_suspended"]==out["totals"]["masked"],
            "mask sum disagreement")
    if "rival" in values[0]:
        out["selector"]={k:sum(v["rival"][k] for v in values)
                         for k in ("contests","accepted","opportunities","external_wins")}
    if "summary" in values[0]:
        windows=[q for v in values for q in v["windows"]]
        out.update(rights={k:sum(v["summary"][k] for v in values) for k in STAT},
                   after={k:sum(v["summary"][k]-(v["before"] or {}).get(k,0)
                                for v in values) for k in STAT},
                   paths_with={k:sum(v["summary"][k]>0 for v in values) for k in STAT},
                   cells=max(v["peak_cells"] for v in values),
                   filtered=sum(len(v["selected"]["rules"]) for v in values),
                   full=sum(len(v["all"]["rules"]) for v in values))
        if windows:
            prob=[p for q in windows for p in q[4]]
            out.update(assignment=dict(min=min(prob),max=max(prob),expected=sum(prob),
                       empirical=out["rights"]["slot_allow"],trials=len(prob),
                       unfinished=sum(q[-1] is None for q in windows)))
    return out


def calculate(rows):
    table={}
    blocks={}
    for name,(_,n,steps,scenes,arms) in b.STUDY.items():
        sample=[r for r in rows if r["group"]==name]
        require(len(sample)==n*len(scenes),"incomplete data")
        blocks[name]=sample
        table[name]=dict(worlds=n,actions=len(sample)*steps*len(arms),trajectories=len(sample)*len(arms),
                 means={m:describe(sample,m) for m in arms},
                 scenes={c:{m:average([r for r in sample if r["case"]==c],m) for m in arms}
                         for c in scenes})
    rel=blocks["relation"]
    move=blocks["transfer"]
    primary={m:compare(rel,OWN,m,"S",4) for m in b.MAIN[1:]}
    controls={m:compare(rel,OWN,m,"S",11) for m in b.CONTROLS}
    safety={}
    scope={"relation":rel}
    for part in ("guard","long"):
        for c in b.STUDY[part][3]:
            scope[c]=[r for r in blocks[part] if r["case"]==c]
    for ref in (b.OLD,b.NATIVE):
        safety[ref]={c:{metric:compare(sub,OWN,ref,metric,48,tol,False) for metric,tol in GUARD.items()
                        if (c,metric)!=("relation","S")} for c,sub in scope.items()}
    checks=[v for group in safety.values() for scene in group.values() for v in scene.values()]
    moved={q:compare(move,"tight" if q=="placebo" else "filtered",q,"S",4)
           for q in ("blank","legacy","sample","placebo")}
    require((len(primary),len(controls),len(checks),len(moved))==(4,11,48,4),"family sizes")
    donors=[r["packets"] for r in move if r["case"]==b.STUDY["transfer"][3][0]]
    transfer={m:dict(nonempty=sum(bool(row[m]["rules"]) for row in donors),
                     rules=sum(len(row[m]["rules"]) for row in donors),
                     same_as_filtered=sum(row[m]==row["filtered"] for row in donors),
                     same_as_tight=sum(row[m]==row["tight"] for row in donors)) for m in b.MOVE}
    comparisons={m:movement(rel,OWN,m) for m in (*primary,*controls)}
    transport={m:movement(move,x["first"],m) for m,x in moved.items()}
    return dict(groups=table,total=sum(q["actions"] for q in table.values()),
                trajectories=sum(q["trajectories"] for q in table.values()),
                primary=primary,controls=controls,safety=safety,transfer=moved,packets=transfer,
                path_changes=comparisons,transfer_changes=transport,
                claims=dict(better_222_and_native=primary[b.OLD]["passed"] and primary[b.NATIVE]["passed"],
                    leading=all(x["passed"] for x in primary.values()),
                    content=controls["native223"]["passed"] and controls["sham223"]["passed"],
                    action_credit=controls["noeffect223"]["passed"],
                    interaction=controls["nointeraction223"]["passed"],
                    selective=all(x["passed"] for x in moved.values()),
                    safety_passes=sum(x["passed"] for x in checks),safety=all(x["passed"] for x in checks)))


def study(path):
    return dict(lock=b.lock(),archive=digest(path),analysis=digest(HERE/"stats223.py"),
                **calculate([r for sp,r in b.valid(path)]))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--data",type=Path,default=b.DATA)
    p.add_argument("--save",type=Path)
    args=p.parse_args()
    report=study(args.data)
    if args.save:
        save_json(args.save,report)
    else:
        require(report==json.loads(OUTPUT.read_bytes()),"changed statistical results")
    print(report["total"],report["trajectories"],jsonline(report["claims"]))
    print(jsonline(report["primary"]))
