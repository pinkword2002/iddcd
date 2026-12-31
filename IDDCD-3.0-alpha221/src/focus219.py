"""Protection of the initial, fixed highest-gap dimension on independent histories."""
from argparse import ArgumentParser
from math import fsum, isclose
from statistics import fmean
from pathlib import Path
import json

from bench216 import check
from bench219 import draws, bounds
from check218 import calendar, physical
from data219 import HERE, load_rows, save_json, digest
from gate219 import rate
from logic219 import ALPHA, STEPS, design

HORIZONS=(12,32)
SCALARS=("D","F","S")
FAMILY=18


def benefits(a,b):
    # A is the active branch. B is postponement. Each row is five post-step gaps.
    check(len(a)==len(b)==32,"window")
    def reduction(t,f):
        return fmean(f(y)-f(x) for x,y in zip(a[:t],b[:t],strict=True))
    return reduction


def impacts(a,b,gaps):
    j=max(range(5),key=gaps.__getitem__)
    gain=benefits(a,b)
    return {t:dict(D=gain(t,fmean),F=gain(t,lambda x:x[j]),
                   S=gain(t,lambda x:int(max(x)>=.75))) for t in HORIZONS}


def extract(row):
    history=row["history"]
    initial,ticks=calendar(row["seed"],row["scene"],STEPS)
    def walk(trace,root,at,n):
        seen=[]
        check(len(trace["cmd"])==len(trace["tok"])==n,"trace size")
        for i in range(n):
            site=root[0]
            root,_,_,hit,closed,*_=physical(root,ticks[at+i],at+i,int(trace["cmd"][i]),trace["tok"][i])
            check(ALPHA[site]==trace["site"][i] and int(trace["close"][i])==hit+closed,"receipt identity")
            seen.append(root)
        return seen
    states=[initial]+walk(history,initial,0,STEPS)
    agenda=[j+1 for j,c in enumerate(history["calls"]) if c in "34" and j+32<=STEPS]
    check(agenda==[r["n"] for r in row["pairs"]],"selection or censoring")
    events=[]
    for trial in row["pairs"]:
        offset=trial["n"]-1
        root=states[offset]
        check(.1<=trial["p"]<=.9 and trial["chosen"]==(history["calls"][offset]=="4"),"assignment")
        paths=[]
        for b,key in ((True,"A+"),(False,"S+")):
            part=trial["branches"][key]
            check(part["calls"][0]==("4" if b else "3"),"wrong fork")
            raw=walk(part,root,offset,32)
            if b==trial["chosen"]:
                check(raw==states[offset+1:offset+33],"original outcomes")
            path=[x[1] for x in raw]
            for h in HORIZONS:
                check(isclose(fmean(map(fmean,path[:h])),part[str(h)]["D"],abs_tol=1.e-13),
                      "archived average")
            paths.append(path)
        events.append((trial["p"],impacts(*paths,root[1])))
    return events


def summarize(path):
    population=(r for r in load_rows(path) if r["version"]==219)
    cohorts={}
    for row,task in zip(population,design(219),strict=True):
        check(tuple(row[k] for k in ("version","seed","scene","stream"))==task,"cohort")
        cohorts.setdefault(row["seed"],[]).extend(extract(row))
    check(len(cohorts)==64,"seed count")
    sizes=list(map(len,cohorts.values()))
    total=sum(sizes)
    pooled=[q for group in cohorts.values() for q in group]
    boot=draws(len(sizes),2196991)
    den=[sum(sizes[i] for i in s) for s in boot]
    check(min(den)>0,"empty bootstrap")
    fixed=rate()
    report=dict(n=total,seeds=len(cohorts),fixed=fixed,p=fmean(p for p,x in pooled),
                source=digest(path),family=FAMILY)
    for h in HORIZONS:
        tests={}
        for name,f in (("always",lambda p:1.),("current",lambda p:p),("timing",lambda p:p-fixed)):
            out=tests[name]={}
            for metric in SCALARS:
                values=[fsum(f(p)*x[h][metric] for p,x in group) for group in cohorts.values()]
                ci=bounds(values,boot,FAMILY,den)
                out[metric]=dict(mean=fsum(values)/total,interval=ci,
                                 direction="lower_gap" if ci[0]>0 else "higher_gap" if ci[1]<0 else "open")
        traded=[p for p,x in pooled if x[h]["D"]>.01 and x[h]["F"]<-.01]
        report[str(h)]=dict(tests=tests,tradeoff=len(traded),expected_selected=fsum(traded))
    return report


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    results=summarize(a.data/"logic219.jsonl.gz")
    dest=a.out/"focus219.json"
    if a.check:
        check(json.loads(dest.read_bytes())==results,"urgency comparison")
    else:
        save_json(dest,results)
    print("focus",results["n"],"complete histories",results["12"]["tradeoff"],"tradeoffs")
