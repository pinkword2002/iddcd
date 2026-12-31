"""Independent supplementary cohorts. Study IDs, resampling and restart handling."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
import json

from bench221 import frozen
from check218 import require
from data219 import HERE,load_rows,save_rows,digest,save_json,jsonline
from stats220 import paired,resamples

PLAN={"observer":(32140000,96,32149001),"fork":(32150000,96,32159001),
      "opening":(32160000,64,32169001)}
N=3600
REPS=100_000


def assignments(tag):
    start,n,_=PLAN[tag]
    rand=Random("221/extra/"+tag)
    return [(k,rand.getrandbits(64)) for k in range(start,start+n)]


def contrast(tag,values,size):
    x=list(values)
    if len(x)<2:
        return dict(n=len(x),mean=x[0] if x else None,interval=None)
    result=paired(x,resamples(len(x),PLAN[tag][2],REPS),size,strict=True)
    return dict(n=len(x),**result)


def mean(it):
    seq=[x for x in it if x is not None]
    return fmean(seq) if seq else None


def rate(x,n):
    return x/n if n else None


def seal(tag):
    return dict(tag=tag,main=frozen(),
                inputs={f:digest(HERE/f) for f in
                        ("mechanism_plan221.md","extra221.py","physical221.py",tag+"221.py")},
                subjects=assignments(tag),draw=PLAN[tag][2],resamples=REPS)


def read_one(path,build,task):
    lines=load_rows(path)
    x=next(lines)
    require(x["build"]==build and (x["seed"],x["stream"])==task
            and next(lines,None) is None,"bad continuation",path)
    return x


def work(info):
    run,task,build,path=info
    if not path.exists():
        row=run(*task)
        save_rows(path,[dict(seed=task[0],stream=task[1],build=build,**row)])
    return digest(path),read_one(path,build,task)["actions"]


def check_source(tag):
    lock=HERE/(tag+"_lock221.json")
    require(jsonline(json.loads(lock.read_bytes()))==jsonline(seal(tag)),"input changed",tag)
    return digest(lock)


def execute(tag,run,aggregate,demo):
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=1)
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--scratch",type=Path,default=HERE/".runtime")
    ctl=p.add_mutually_exclusive_group()
    ctl.add_argument("--freeze",action="store_true")
    ctl.add_argument("--check",action="store_true")
    ctl.add_argument("--demo",action="store_true")
    ctl.add_argument("--rerun",type=int,help="repeat one complete paired seed")
    args=p.parse_args()
    lock=HERE/(tag+"_lock221.json")
    if args.freeze:
        require(not lock.exists(),"already frozen")
        save_json(lock,seal(tag))
        print(tag,digest(lock))
        return
    if args.demo:
        demo()
        return
    build=check_source(tag)
    specs=assignments(tag)
    archive=args.data/(tag+"221.jsonl.gz")
    summary=args.out/(tag+"221.json")
    if args.rerun is not None:
        k=args.rerun
        stream=dict(specs)[k]
        before=next(row for row in load_rows(archive) if row['seed']==k)
        require(jsonline(before)==jsonline(dict(seed=k,stream=stream,build=build,**run(k,stream))),
                "individual replay differs",k)
        print(tag,k,before["actions"],"reproduced")
        return
    if not args.check:
        folder=args.scratch/(tag+"-seeds")
        folder.mkdir(exist_ok=True,parents=True)
        paths=[folder/(str(k)+".jsonl.gz") for k,q in specs]
        with ProcessPoolExecutor(max_workers=args.jobs) as workers:
            tasks=[(run,spec,build,path) for spec,path in zip(specs,paths,strict=True)]
            for i,(identity,steps) in enumerate(workers.map(work,tasks),1):
                print(tag,i,len(specs),steps,identity[:8],flush=True)
        save_rows(archive,(read_one(path,build,task) for task,path in zip(specs,paths,strict=True)))
    records=list(load_rows(archive))
    require([(q["seed"],q["stream"]) for q in records]==specs and
          all(row["build"]==build for row in records),"cohort changed")
    answer=dict(n=len(records),actions=sum(row["actions"] for row in records),
              draw=PLAN[tag][2],resamples=REPS,build=build,source=digest(archive),**aggregate(records))
    if args.check:
        require(jsonline(json.loads(summary.read_bytes()))==jsonline(answer),"summary changed",tag)
    else:
        save_json(summary,answer)
    print(tag,answer["actions"],digest(summary),flush=True)

