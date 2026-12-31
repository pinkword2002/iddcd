"""Separate replication of one selected mechanism, plus one discriminating comparison."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import bench223 as b
from data219 import HERE,digest,load_rows,save_json,save_rows
from stats220 import paired,resamples

SEEDS=range(32370000,32370096)
COIN,DRAW=32379001,32379002
REPS=50000
SCENES=("pair","cycle","split","relay")
ARMS=("adaptive223","nodevvalue223","nogrowth223")
LOCK="growth223_lock.json"
DATA="growth223.jsonl.gz"
REPORT="growth223.json"
FILES=("growth223.py","growth223_plan.md","stats220.py","bench216.py","data219.py")


def contract():
    key=b.lock()
    b.require(key=="6ada6d38897fba62904cc0e68bc26d908acb80c3b28432c08830dcb46fba63df","changed policy")
    return dict(primary=key,files={s:digest(HERE/s) for s in FILES},worlds=list(SEEDS),
                draw=DRAW,stream=COIN,reps=REPS,scenes=list(SCENES),arms=list(ARMS),steps=2240)


def check():
    b.require(json.loads((HERE/LOCK).read_bytes())==contract(),"growth experiment changed")
    return digest(HERE/LOCK)


def specs():
    rng=Random(COIN)
    for seed in SEEDS:
        stream=rng.getrandbits(64)
        for scene in SCENES:
            yield ("relation",seed,scene,stream,2240,ARMS)


def run(key,workers,folder,data):
    folder.mkdir(exist_ok=True,parents=True)
    jobs=[(folder,spec,key,None) for spec in specs()]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,_ in enumerate(pool.map(b.worker,jobs),1):
            if i==1 or i%16==0:
                print("checked scenes",i,len(jobs),flush=True)
    b.require(key==check(),"changed run")
    save_rows(data,(b.read(folder,spec,key) for spec in specs()))


def outcomes(archive,key):
    counts={i:dict.fromkeys(ARMS,0) for i in SEEDS}
    for spec,row in zip(specs(),load_rows(archive),strict=True):
        b.matches(row,spec,key)
        b.require(row["packets"] is None,"unexpected input")
        b.compare(spec,row["arms"],None)
        for m in ARMS:
            z=row["arms"][m]["post"]
            steps=round(z["S"]*1216)
            b.require(z["n"]==1216 and 0<=steps<=1216 and steps/1216==z["S"],"incorrect outcome")
            counts[spec[1]][m]+=steps
    return counts


def summary(values,draws):
    index=list(values.values())
    total=sum(index)
    n=len(index)
    z=paired(index,draws,2,strict=True)
    maximum=max(map(abs,index))
    biggest=max(abs(n*x-total) for x in index)
    return dict(mean=z["mean"]/4864,interval=[v/4864 for v in z["interval"]],passed=z["passed"],
                wins=z["lower"],ties=z["equal"],losses=z["higher"],delta_steps=total,
                peak_steps=maximum,largest=[dict(seed=i,steps=x) for i,x in values.items()
                                            if abs(x)==maximum],
                omitted=[(total-v)/((n-1)*4864) for v in (max(index),min(index))],
                max_change=biggest/(n*(n-1)*4864),
                influential=[i for i,x in values.items() if abs(n*x-total)==biggest])


def analyze(archive,key):
    data=outcomes(archive,key)
    draws=resamples(len(data),DRAW,REPS)
    tests={arm:summary({i:item[ARMS[0]]-item[arm] for i,item in data.items()},draws)
           for arm in ARMS[1:]}
    return dict(lock=key,archive=digest(archive),n=len(data),paths=1152,actions=2580480,
                denominator=96*4864,totals={m:sum(v[m] for v in data.values()) for m in ARMS},
                comparisons=tests,replicated=tests["nodevvalue223"]["passed"],
                beats_no_external_growth=tests["nogrowth223"]["passed"])


if __name__=="__main__":
    p=ArgumentParser()
    g=p.add_mutually_exclusive_group()
    g.add_argument("--lock",action="store_true")
    g.add_argument("--run",action="store_true")
    p.add_argument("--workers",type=int,choices=(1,2,3),default=3)
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--cache",type=Path,help="Opt into a resumable folder under .runtime")
    args=p.parse_args()
    if args.lock:
        b.require(not (HERE/LOCK).exists(),"lock already exists")
        save_json(HERE/LOCK,contract())
        print(check())
        raise SystemExit
    key=check()
    archive,report=args.root/DATA,args.root/REPORT
    if args.run:
        b.require(not archive.exists() and not report.exists(),"choose new output")
        temp=HERE/".runtime"
        temp.mkdir(exist_ok=True)
        if args.cache:
            b.require(temp.resolve() in args.cache.resolve().parents,"cache must be inside .runtime")
            run(key,args.workers,args.cache,archive)
        else:
            with TemporaryDirectory(prefix="growth223-",dir=temp) as d:
                run(key,args.workers,Path(d),archive)
    results=analyze(archive,key)
    if args.run:
        save_json(report,results)
    else:
        b.require(results==json.loads(report.read_bytes()),"summary changed")
    print(json.dumps(results))
