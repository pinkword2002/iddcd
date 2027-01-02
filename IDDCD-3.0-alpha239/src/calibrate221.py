"""Post-diagnostic held-out competition. See calibrate_plan221.md for scope."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

import audit221
import audit_check221 as reader
import bench221 as bench
from calibration221 import CALIBRATE,CONDITIONAL,POOLED,PRIMARY,Calibrated221
from check218 import require
from data219 import HERE,digest,load_rows,save_json,save_rows,jsonline
from physical221 import reconstruct,replay
from prev212 import Habitat212
from scenarios221 import setup,signature,Segment,FACTOR,EXTRA
from stats220 import paired,resamples

ARM=(CONDITIONAL,POOLED,PRIMARY,"local","rival221")
GROUPS={"factor":FACTOR,"other":EXTRA+("unmarked","patch"),"relation":reader.SCENES}
FIRST=32171000
N=64
RESAMPLES=100000
DRAW=32171902
MARGINS={"D":.005,"S":0.,"Y":12,"L":25,"C":.005}
LOCK=HERE/"calibrate_lock221.json"
NAME="calibrate221"


def specs():
    r=Random("221/calibration/holdout")
    for k in range(FIRST,FIRST+N):
        stream=r.getrandbits(64)
        for group,cases in GROUPS.items():
            for scene in cases:
                yield k,stream,scene,2240 if group=="relation" else 10000


def world(seed,scene,steps):
    if scene not in reader.SCENES:
        return setup(seed,scene,steps)
    w=Habitat212(seed,"pristine")
    base=w.law.copy()
    periods=[Segment(192,base)]
    for phase in audit221.phases(seed,base):
        periods.extend([Segment(18,base,phase.closed),Segment(12,phase.lead,phase.hidden)])
        periods.extend(Segment(16,law) for law in phase.halves(scene))
        periods.append(Segment(34,base))
    periods.append(Segment(128,base))
    require(sum(s.count for s in periods)==steps,"different horizon")
    return w,periods


def calendar(seed,scene,n):
    if scene not in reader.SCENES:
        return reconstruct(seed,scene,n)
    cal=reader.Calendar(seed)
    ticks=[]
    for (law,mask,extra),(growth,w,h,c,bad) in zip(cal.schedules[scene],cal.draw,strict=True):
        drift=tuple(v+.02 if i==extra else v for i,v in enumerate(growth))
        off=frozenset(i for i in range(20) if (mask>>i)&1)
        ticks.append((cal.graph,cal.button,law,off,drift,w,h,c,bad))
    return cal.root,ticks,{},cal.signature[scene]


def generate(spec,test=False):
    seed,stream,scene,n=spec
    clock=calendar(seed,scene,n)
    if clock[-1]:
        require(signature(world(seed,scene,n)[1])==clock[-1],"changed environment")
    outcomes={}
    heads={}
    with patch.object(bench,"setup",world):
        for variant in ARM:
            if variant in CALIBRATE:
                a=Calibrated221(variant,stream)
                with patch.object(bench,"agent",return_value=a):
                    result=bench.trajectory(seed,scene,stream,n,PRIMARY)
                if variant==PRIMARY and test:
                    before=bench.trajectory(seed,scene,stream,n,PRIMARY)
                    require(jsonline(before)==jsonline(result),"monitor perturbed trajectory")
                result["calibration"]=a.frequencies.results()
            else:
                result=bench.trajectory(seed,scene,stream,n,variant)
            heads[variant]=replay(variant,result,*clock[:3])
            outcomes[variant]=result
    prefix=(outcomes[PRIMARY]["first"] or n)*3
    require(len({codes[:prefix] for codes in heads.values()})==1,"unearned adjustment")
    return dict(seed=seed,stream=stream,scene=scene,steps=n,calendar=clock[-1],arms=outcomes)


def validate(row,spec,build,all_steps=False):
    k,stream,scene,n=spec
    require((row["seed"],row["stream"],row["scene"],row["steps"],row["build"])==
             (k,stream,scene,n,build) and set(row["arms"])==set(ARM),"changed study")
    if all_steps:
        numeric=calendar(k,scene,n)
        require(numeric[-1]==row["calendar"],"wrong clock")
    for v,item in row["arms"].items():
        if v in CALIBRATE:
            pred=item["calibration"]
            require(0<=pred["third"]<=pred["n"]<=item["hits"] and pred["slots"]<=60 and
                    all(0.<=x<=pred["n"]+1e-9 for x in pred["loss"]),"excess feedback")
        if all_steps:
            replay(v,item,*numeric[:3])


def worker(args):
    folder,build,spec=args
    f=folder/f"{spec[0]}-{spec[2]}.jsonl.gz"
    if not f.exists():
        row=dict(generate(spec),build=build)
        save_rows(f,[row])
    else:
        row,=load_rows(f)
    validate(row,spec,build)
    return digest(f)


def summary(path,build,all_steps=False):
    rows={}
    actions=0
    for row,spec in zip(load_rows(path),specs(),strict=True):
        validate(row,spec,build,all_steps)
        for rec in row["arms"].values():
            rec.pop("actions")
        rows.setdefault(row["seed"],{})[row["scene"]]=row["arms"]
        actions+=row["steps"]*len(row["arms"])
    require(actions==44_467_200,"missing actions")
    groups={}
    for name,scenes in GROUPS.items():
        sets=[[p[s] for s in scenes] for p in rows.values()]
        averages={}
        counts={}
        for v in ARM:
            averages[v]={m:fmean(row[v][m] for block in sets for row in block)
                         for m in (*MARGINS,"fees","cross","reads","role_checks")}
            if v in CALIBRATE:
                records=[r[v]["calibration"] for block in sets for r in block]
                counts[v]={k:sum(x[k] for x in records) for k in ("n","third","forecasts","adjusted")}
        decision={}
        for v in ARM[1:]:
            decision[v]={}
            for m,limit in MARGINS.items():
                if m in ("S","C"):
                    key="high" if m=="S" else "cap"
                    d=[sum(r[CONDITIONAL][key]-r[v][key] for r in block) for block in sets]
                    norm=len(scenes)*(2240 if name=="relation" else 10000)
                else:
                    d=[sum(r[CONDITIONAL][m]-r[v][m] for r in block) for block in sets]
                    norm=len(scenes)
                test=paired(d,resamples(N,DRAW,RESAMPLES),60,limit*norm,strict=m=="S")
                test.update(mean=test["mean"]/norm,interval=[x/norm for x in test["interval"]],margin=limit)
                test["passed"]=test["interval"][1]<0 if m=="S" else test["interval"][1]<=limit
                decision[v][m]=test
        forecasts=[]
        for block in sets:
            items=[r[PRIMARY]["calibration"] for r in block]
            n=sum(x["n"] for x in items)
            if n:
                forecasts.append([sum(x["loss"][i] for x in items)/n for i in range(3)])
        n=len(forecasts)
        require(n>=2,"insufficient scored forecasts")
        check={}
        for left,right in ((2,0),(1,0),(2,1)):
            key=CALIBRATE[left]+"-"+CALIBRATE[right]
            check[key]=paired((p[left]-p[right] for p in forecasts),
                              resamples(n,DRAW,RESAMPLES),9,strict=True)
        groups[name]=dict(outcomes=averages,counters=counts,decisions=decision,coverage=n,
                          brier={v:fmean(r[i] for r in forecasts) for i,v in enumerate(CALIBRATE)},
                          forecasts=check)
        print(name,"done",flush=True)
    return dict(n=N,draw=DRAW,steps=actions,groups=groups,
            passed=sum(r["passed"] for g in groups.values() for vs in g["decisions"].values()
                           for r in vs.values()),tests=60,raw=digest(path),build=build)


def lockinfo():
    return dict(main=bench.frozen(),files={k:digest(HERE/k) for k in
                 ("calibrate_plan221.md","calibration221.py","calibrate221.py","physical221.py",
                  "audit221.py","audit_check221.py","source221.json","decompose221.json")})


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--scratch",type=Path,default=HERE/".runtime"/"calibrate-seeds")
    p.add_argument("--jobs",type=int,default=1)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--freeze",action="store_true")
    group.add_argument("--demo",action="store_true")
    group.add_argument("--check",action="store_true")
    group.add_argument("--physical",action="store_true")
    group.add_argument("--example",action="store_true")
    args=p.parse_args()
    if args.demo:
        for s,n in (("wide48",3600),("patch",3600),("relay",2240)):
            trial=generate((32100093,10076,s,n),True)
            print(s,trial["arms"][CONDITIONAL]["calibration"],flush=True)
        return
    if args.freeze:
        require(not LOCK.exists(),"already frozen")
        save_json(LOCK,lockinfo())
        print(digest(LOCK))
        return
    require(lockinfo()==json.loads(LOCK.read_bytes()),"changed experiment")
    build=digest(LOCK)
    raw=args.out/(NAME+".jsonl.gz")
    report=args.out/(NAME+".json")
    if args.example:
        spec=next(x for x in specs() if x[0]==FIRST+9 and x[2]=="cycle")
        stored=next(r for r in load_rows(raw) if r["seed"]==spec[0] and r["scene"]==spec[2])
        require(jsonline(stored)==jsonline(dict(generate(spec,True),build=build)),"reproduction")
        print(spec,"reproduced")
        return
    if not (args.check or args.physical):
        folder=args.scratch
        folder.mkdir(parents=True,exist_ok=True)
        jobs=[(folder,build,spec) for spec in specs()]
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for i,h in enumerate(pool.map(worker,jobs),1):
                if i%4==0 or i in (1,len(jobs)):
                    print(i,len(jobs),h[:10],flush=True)
        def retrieve():
            for spec in specs():
                row,=load_rows(folder/f"{spec[0]}-{spec[2]}.jsonl.gz")
                validate(row,spec,build)
                yield row
        save_rows(raw,retrieve())
    result=summary(raw,build,args.physical)
    if args.check or args.physical:
        require(json.loads(report.read_bytes())==result,"discrepancy")
    else:
        save_json(report,result)
    print(digest(report),flush=True)

if __name__=="__main__":
    main()

