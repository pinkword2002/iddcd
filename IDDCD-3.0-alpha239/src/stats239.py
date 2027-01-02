"""Predefined paired-world families. The controller never imports this module."""
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import defaultdict,Counter
from argparse import ArgumentParser
from itertools import groupby
from fractions import Fraction
from statistics import fmean
from concurrent.futures import ProcessPoolExecutor
from math import fsum
import json
from data219 import digest,HERE,load_rows,save_json,save_rows,jsonline
from lab225 import require
from mass227 import ranks
from exact227 import limits,selfcheck
import bench239 as b

COHORT=HERE/"worlds239.jsonl.gz"
SUMMARY=HERE/"results239.json"
CHECK=HERE/"paired239.json"
LIMITS=dict(S=.010,C=.005,D=.005,L=25,Y=12)
PROTECT=("main","long","pulses","stable","single12","wide48")
FAMILIES=dict(primary=2*len(b.CONTROLS),risk=len(b.BASE)*len(PROTECT)*5,
              ablation=len(b.PARTS)+len(b.ENDURE),calibration=6)
F=b.FULL

def verify_or_save(path,value):
    if not path.is_file():save_json(path,value)
    require(jsonline(value)==jsonline(json.loads(path.read_bytes())),"summary drift",path)

def reduce_one(spec,row):
    seed,scene,_,n,group=spec
    arms={}
    for m,item in row["arms"].items():
        record={k:item[k] for k in ("metrics","segments","agent") if k in item}
        record["identical"]=item["actions"]==row["arms"][F]["actions"]
        if m==F:
            expression=item["initial"]
            ex=expression["exception"]
            record["induced"]=(expression["expr"]==[2,0,24,6] and
                               ex["expr"]==["mode",12,False] and ex["validated"])
        arms[m]=record
    return dict(seed=seed,scene=scene,n=n-b.CUT,group=group,arms=arms)

def compact():
    seal=b.check()
    read=json.loads((HERE/"checked239.json").read_bytes())
    require(read["seal"]==seal and read["archive"]==digest(b.BUNDLE),"stale physical verification")
    if not COHORT.exists():
        save_rows(COHORT,(reduce_one(spec,row) for spec,row in b.reports(seal)))
    for (spec,row),archived in zip(b.reports(seal),load_rows(COHORT),strict=True):
        require(reduce_one(spec,row)==archived,"compact mismatch",spec)

def groups():
    out=defaultdict(list)
    for (i,case,r,length,g),x in zip(b.specs(),load_rows(COHORT),strict=True):
        require((i,case,length,g)==(x["seed"],x["scene"],x["n"]+b.CUT,x["group"])
              and set(x["arms"])==set(b.GROUPS[g][-1]),"incomplete set")
        out[case if g in ("guard","pulse") else g].append(x)
    return out

def mean(items):
    return {k:fmean(r[k] for r in items) for k in items[0]}

def total(rows,key,cols):
    return {col:sum(row[key][col] for row in rows) for col in cols}

def overview(rows):
    table={}
    for m in rows[0]["arms"]:
        q=[x["arms"][m] for x in rows]
        table[m]=s=dict(paths=len(q),means=mean([e["metrics"] for e in q]),
                        identical=sum(x["identical"] for x in q))
        if "segments" in q[0]:
            s["periods"]=[mean([a["segments"][i] for a in q]) for i in range(5)]
        else:
            s["scenes"]={k:mean([v["metrics"] for x,v in zip(rows,q,strict=True) if x["scene"]==k])
                         for k in sorted({x["scene"] for x in rows})}
        if "agent" in q[0]:
            a=[v["agent"] for v in q]
            s["counts"]=total(a,"counters",a[0]["counters"])
            s["cost"]=total(a,"cost",("attempts","abstain","reads","requests","denied"))
            s["cost"]["peak"]=max(e["cost"]["peak"] for e in a)
            s["growth"]=total(a,"growth",("birth","split","grant","withdraw","merge","recycle",
                       "expire","consult","cautions","active","graded","parent_sse","special_sse"))
            s["growth"]["peak"]=max(e["growth"]["peak"] for e in a)
            s["growth"]["ever_delegated"]=sum(bool(e["growth"]["grant"]) for e in a)
            count=sum(e["calibration"]["graded"] for e in a)
            s["forecast"]=dict(graded=count,applied=sum(e["calibration"]["applied"] for e in a),
                     pooled_mse=[fsum(e["calibration"]["sse"][j] for e in a)/count if count else None
                                 for j in range(4)])
            if m==F:s["exact_joint"]=sum(e["induced"] for e in q)
    return table

def test(xs,den,family,cap=0,strict=True,precision=None):
    """xs are per-world sums. Round only continuous means, with outward padding."""
    n=len(xs)
    if not n:return dict(n=0,passed=False,reason="no scored worlds")
    for grid in ([precision,4*precision] if precision else [0]):
        units=[round(x*grid/den) for x in xs] if grid else list(xs)
        proof=ranks(units,family)
        l,r=proof["order"]
        divisor=n*(grid or den)
        pad=Fraction(1,2*grid)+Fraction(1,10**12) if grid and any(xs) else Fraction(0)
        a,c=Fraction(l,divisor),Fraction(r,divisor)
        goal=Fraction(str(cap))
        if not pad or min(abs(a),abs(c),abs(a-goal),abs(c-goal))>pad:
            break
    low,high=a-pad,c+pad
    return dict(n=n,mean=fsum(xs)/(n*den),interval=[float(low),float(high)],
                passed=high<goal if strict else high<=goal,
                improved=high<0,worse=low>0,excess=low>goal,margin=cap,
                family=family,strict=strict,world_sums=xs,denominator=den,resolution=grid,
                pad=float(pad),proof=proof,wins=sum(x<0 for x in xs),ties=xs.count(0))

def groups_of(rows):
    for _,samples in groupby(rows,key=lambda x:x["seed"]):
        yield list(samples)

def contrasts(rows,baseline,metric):
    n=rows[0]["n"]
    def read(r,name):
        x=r["arms"][name]["metrics"][metric]
        return round(x*n) if metric in ("S","C") else x
    x=[]
    width=0
    for panel in groups_of(rows):
        width=width or len(panel)
        require(width==len(panel)==len({v["scene"] for v in panel}),"pairing")
        x.append(sum(read(r,F)-read(r,baseline) for r in panel))
    return x,width*(n if metric in ("S","C") else 1)

def errors(rows,channel):
    x=[]
    for panel in groups_of(rows):
        agents=[r["arms"][F]["agent"]["calibration"] for r in panel]
        n=sum(e["graded"] for e in agents)
        if n:x.append(fsum(e["sse"][channel]-e["sse"][0] for e in agents)/n)
    return x

def jobs(deck):
    for group in ("main","long"):
        for arm in b.CONTROLS:
            yield ("primary",group,arm,"S",*contrasts(deck[group],arm,"S"))
    for group in PROTECT:
        for arm in b.BASE:
            for k in LIMITS:
                yield ("risk",group,arm,k,*contrasts(deck[group],arm,k))
    for group,arms in (("parts",b.PARTS),("endure",b.ENDURE)):
        for arm in arms:
            yield ("ablation",group,arm,"S",*contrasts(deck[group],arm,"S"))
    for group in ("main","long"):
        for j,key in enumerate(("naive","shrink","adaptive"),1):
            yield ("calibration",group,key,"MSE",errors(deck[group],j),1)

def score(task):
    family,group,arm,m,x,den=task
    risk=family=="risk"
    rec=test(x,den,FAMILIES[family],LIMITS[m] if risk else 0,not risk,
             4000 if m=="D" else 100 if m=="MSE" else None)
    return family,".".join((group,arm,m)),rec

def check_one(task):
    family,group,arm,m,x,den,entry=task
    require(len(x)==entry["n"],"wrong units")
    if not x:return 0
    q=entry["resolution"]
    terms=[round(u*q/den) for u in x] if q else x
    a,c=limits(tuple(sorted(terms)),FAMILIES[family])
    require(entry["proof"]["order"]==[a,c],"rank mismatch",family,group,arm,m)
    scaler=(q or den)*len(x)
    pad=entry["pad"]
    iv=entry["interval"]
    require(abs(iv[0]-(a/scaler-pad))<1e-12 and abs(iv[1]-(c/scaler+pad))<1e-12,
            "interval mismatch")
    return 1

def analyze(workers,second):
    selfcheck()
    deck=groups()
    todo=list(jobs(deck))
    require(Counter(v[0] for v in todo)==FAMILIES,"family size")
    if second:
        r=json.loads(SUMMARY.read_bytes())
        inputs=[(*t,r["tests"][t[0]][".".join(t[1:4])]) for t in todo]
        out=0
        with ProcessPoolExecutor(workers) as pool:
            for i,value in enumerate(pool.map(check_one,inputs),1):
                out+=value
                if i%20==0:print("integer",i,flush=True)
        verify_or_save(CHECK,dict(subject=b.PROGRAM,study=b.check(),cohort=digest(COHORT),
                         results=digest(SUMMARY),number=out,total=len(todo)))
        print("independent integer ranks",out)
        return
    stats={k:{} for k in FAMILIES}
    with ProcessPoolExecutor(workers) as pool:
        for i,(family,key,result) in enumerate(pool.map(score,todo),1):
            stats[family][key]=result
            if i%20==0:print("certified",i,flush=True)
    passed={k:sum(test["passed"] for test in table.values()) for k,table in stats.items()}
    core=all(passed[k]==FAMILIES[k] for k in ("primary","risk"))
    data=dict(study=b.check(),cohort=digest(COHORT),core_gate=core,families=FAMILIES,
              passed=passed,totals=b.size(),groups={k:overview(v) for k,v in deck.items()},tests=stats)
    verify_or_save(SUMMARY,data)
    print("passed",passed,"core",core)

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("task",choices=("compact","score","cross"))
    p.add_argument("--workers",type=int,default=1)
    a=p.parse_args()
    if a.task=="compact":compact()
    else:analyze(a.workers,a.task=="cross")
