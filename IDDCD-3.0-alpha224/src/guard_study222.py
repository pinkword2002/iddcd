"""Exploratory restoration of per-branch limits & duplicate-support filtering."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

import bench222 as b
from calibrate221 import calendar
from check218 import physical,require
from data219 import HERE,digest,save_json,load_rows,save_rows,jsonline
from guard222 import Guarded222, ARMS
import physical221
from signals221 import cached
from stats220 import paired,resamples

N = 16
FIRST = 32240000
CASES = ("pair","relay","wide48")
LOCK = HERE/"guard_lock222.json"
DATA = HERE/"guard222.jsonl.gz"
REPORT = HERE/"guard222.json"


def jobs(start=FIRST,n=N):
    rng=Random("222/new worlds/guard")
    for i in range(n):
        stream=rng.getrandbits(64)
        for case in CASES:
            yield start+i,case,stream,3600 if case=="wide48" else 2240


def stamp():
    return dict(lock=b.verify_lock(),files={n:digest(HERE/n) for n in
                ("guard222.py","guard_study222.py","guard_plan222.md","test_guard222.py")})


def play(job):
    k,case,stream,n=job
    rows={}
    with cached():
        for mode in ARMS:
            person=Guarded222(stream=stream,treatment=mode)
            with patch.object(b,"make",return_value=person):
                row=b.trial(k,case,stream,n,b.OWN)
            row["details"]=dict(person.network222.audit)
            rows[mode]=row
    code=[physical221.decode(row["actions"],n) for row in rows.values()]
    require(len({c[:b.WARM*3] for c in code})==1,"early contamination")
    return dict(seed=k,scene=case,stream=stream,n=n,arms=rows,lock=digest(LOCK) if LOCK.exists() else None)


def replay(row):
    k,case,n=row["seed"],row["scene"],row["n"]
    start,ticks,op,_=calendar(k,case,n)
    for m,r in row["arms"].items():
        high=0
        def track(state,tick,i,cmd,tokens):
            nonlocal high
            q=physical(state,tick,i,cmd,tokens)
            if i>=b.WARM:
                high+=q[2]
            return q
        with patch.object(physical221,"physical",track):
            physical221.replay(m,r,start,ticks,op)
        require(high/(n-b.WARM)==r["post"]["S"],"post S")
        require(sum(i.bit_count() for i in physical221.decode(r["masks"],n))==
                r["network"]["masked"],"mask accounting")
    return n*len(row["arms"])


def compare(rows):
    out={}
    for group,scenes in (("relation",CASES[:2]),("wide",CASES[2:])):
        series={m:Counter() for m in ARMS}
        details={m:Counter() for m in ARMS}
        changes=Counter()
        for r in rows:
            if r["scene"] not in scenes:
                continue
            first=physical221.decode(r["arms"][ARMS[0]]["actions"],r["n"])[::3]
            for m,row in r["arms"].items():
                series[m][r["seed"]]+=round(row["post"]["S"]*(r["n"]-b.WARM))
                details[m].update(row["details"])
                details[m].update({k:row["network"][k] for k in ("cooperative","considered","masked")})
                current=physical221.decode(row["actions"],r["n"])[::3]
                changes[m]+=any((i&7)!=(j&7) for i,j in zip(first,current,strict=True))
        den=len(scenes)*((2240 if group=="relation" else 3600)-b.WARM)
        draws=resamples(N,32249008,50000)
        def contrast(m):
            score=paired([(series[m][k]-series["instrumented"][k])/den for k in range(FIRST,FIRST+N)],
                         draws,6,strict=True)
            return dict(**score,changed=changes[m])
        out[group]=dict(S={m:fmean(series[m].values())/den for m in ARMS},
                        outcomes={m:contrast(m) for m in ARMS[1:]},counts=details)
    return out


def validate(data,workers):
    require(stamp()==json.loads(LOCK.read_text()),"guard stamp mismatch")
    rows=list(load_rows(data))
    for job,row in zip(jobs(),rows,strict=True):
        require(tuple(row[k] for k in ("seed","scene","stream","n"))==job and
                set(row["arms"])==set(ARMS) and row["lock"]==digest(LOCK),"missing run")
    with ProcessPoolExecutor(workers) as pool:
        steps=sum(pool.map(replay,rows))
    return dict(steps=steps,lock=digest(LOCK),file=digest(data),worlds=N,groups=compare(rows))


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("job",choices=("freeze","run","verify","test"))
    parser.add_argument("--root",type=Path,default=HERE)
    parser.add_argument("--workers",type=int,default=1)
    args=parser.parse_args()
    path=args.root/DATA.name
    report=args.root/REPORT.name
    if args.job=="test":
        job=next(jobs(32200125,1))
        row=play(job)
        with cached():
            original=b.trial(*job,b.OWN)
        copy=row["arms"]["instrumented"].copy()
        copy.pop("details")
        require(original==copy,"instrumentation changed output")
        print("smoke",replay(row))
    elif args.job=="freeze":
        require(not LOCK.exists(),"already frozen")
        save_json(LOCK,stamp())
        print(digest(LOCK))
    else:
        require(stamp()==json.loads(LOCK.read_text()),"guard protocol changed")
        if args.job=="run":
            def generate(pool):
                for i,row in enumerate(pool.map(play,jobs()),1):
                    if i%6==0:
                        print(i,N*len(CASES),flush=True)
                    yield row
            with ProcessPoolExecutor(args.workers) as pool:
                save_rows(path,generate(pool))
        result=validate(path,args.workers)
        if args.job=="run":
            save_json(report,result)
        else:
            require(json.loads(report.read_text())==result,"guard figures")
        print(result["steps"],jsonline({g:q["S"] for g,q in result["groups"].items()}))
