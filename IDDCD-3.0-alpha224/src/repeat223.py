"""Locked independent replication of only the reversal experiment, excluding ablations."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import json
from math import comb
from pathlib import Path
from random import Random
from unittest.mock import patch

import audit223 as a
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind223 import Individual223

SEEDS=range(32360000,32360128)
COIN,DRAW=32369001,32369002
ARMS=("11","222","native")
LOCK="repeat223_lock.json"
DATA="repeat223.jsonl.gz"
REPORT="repeat223.json"
FILES=("repeat223_plan.md","repeat223.py","repeat223_check.py","repeat223_test.py",
       "audit223.json","audit223.jsonl.gz","audit_protocol223.json")


def protocol():
    prior=json.loads((HERE/"audit223.json").read_bytes())
    a.require(a.stamp()==prior["meta"] and digest(HERE/a.DATA)==prior["sha256"],
              "different initial candidate or dataset")
    return dict(files={name:digest(HERE/name) for name in FILES},initial=prior["meta"],
                seeds=list(SEEDS),coin=COIN,draw=DRAW,reps=50000,scene="flip",arms=list(ARMS))


def check():
    a.require(protocol()==json.loads((HERE/LOCK).read_bytes()),"replication lock mismatch")
    return digest(HERE/LOCK)


def jobs():
    rng=Random(COIN)
    for seed in SEEDS:
        yield seed,rng.getrandbits(64)


def trial(inputs):
    seed,stream=inputs
    arms={}
    first=None
    with a.cached(),patch.object(a.Habitat212,"__getattribute__",a.NoWorld.read),a.record_calls() as calls:
        for name in ARMS:
            if name=="11":
                person=Individual223(714,mode="adaptive223",stream=stream,teacher_steps=1024)
            else:
                person=a.Individual222(714,mode=("native222" if name=="native" else "adaptive222"),
                                       stream=stream,teacher_steps=1024)
            state=person,a.Habitat212(seed,"pristine"),a.Witness()
            a.NoWorld.test(state[1])
            train,tests,urgent=a.calendar(seed,state[1].law.copy())
            prefix,frames=a.path(state,name,train,calls)
            a.require(not prefix["meter"]["external_votes"],"vote in warm-up")
            if first is None:
                first=frames
            else:
                a.require(first==frames,"unequal actions, charges or outcomes",seed,name)
            result,frames=a.path(state,name,tests["flip"],calls,prefix["meter"],urgent)
            severe=sum(max(frame.gaps)>=.75 for frame in frames)
            a.require(severe/1216==result["metrics"]["S"],"inconsistent outcome")
            arms[name]=dict(train=prefix,flip=result,severe=severe)
    return dict(seed=seed,stream=stream,arms=arms)


def records(workers):
    def progress(data):
        for k,row in enumerate(data,1):
            yield row
            if k==1 or k%8==0:
                print("replicated",k,flush=True)
    if workers==1:
        yield from progress(map(trial,jobs()))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            yield from progress(pool.map(trial,jobs(),chunksize=1))


def fresh(data):
    for (seed,stream),row in zip(jobs(),load_rows(data),strict=True):
        a.require((row["seed"],row["stream"])==(seed,stream) and set(row["arms"])==set(ARMS),
                  "invalid pairing")
        values={arm:r["severe"] for arm,r in row["arms"].items()}
        a.require(all(type(x) is int and 0<=x<=1216 and x/1216==row["arms"][k]["flip"]["metrics"]["S"]
                      for k,x in values.items()),"invalid severity")
        yield seed,values


def original():
    rows=load_rows(HERE/"audit223.jsonl.gz")
    for seed in a.SEEDS:
        values={}
        for arm in ARMS:
            row=next(rows)
            a.require((row["seed"],row["arm"])==(seed,arm),"wrong initial row")
            values[arm]=round(row["forks"][arm]["scene"]["flip"]["metrics"]["S"]*1216)
        yield seed,values
    a.require(next(rows,None) is None,"excess original rows")


def signs(wins,losses):
    n=wins+losses
    den=1<<n
    top=min(den,2*sum(comb(n,i) for i in range(1+min(wins,losses))))
    return dict(non_ties=n,numerator=top,denominator=den,p=top/den,
                corrected=min(den,2*top)/den)


def influence(seeds,difference):
    n=len(difference)
    total=sum(difference)
    maximum=max(map(abs,difference))
    omitted=[total-x for x in difference]
    shift=[abs(total-n*x) for x in difference]
    gap=max(shift)
    return dict(peak_steps=maximum,
        largest=[dict(seed=s,steps=x) for s,x in zip(seeds,difference,strict=True) if abs(x)==maximum],
        leave_one_out=[min(omitted)/((n-1)*1216),max(omitted)/((n-1)*1216)],
        max_change=gap/(n*(n-1)*1216),
        influential=[s for s,x in zip(seeds,shift,strict=True) if x==gap])


def stats(items,coin):
    seeds,rows=zip(*items,strict=True)
    draws=a.resamples(len(rows),coin,50000)
    count={k:sum(x[k] for x in rows) for k in ARMS}
    primary={}
    for name in ARMS[1:]:
        values=[x["11"]-x[name] for x in rows]
        result=a.contrast(values,draws,2,scale=1216)
        primary[name]=dict(summary=result,delta_steps=sum(values),tie_rate=result["equal"]/len(rows),
                           sign=signs(result["lower"],result["higher"]),
                           influence=influence(seeds,values))
    return dict(n=len(rows),denominator=len(rows)*1216,total_severe=count,primary=primary,
                both=all(r["summary"]["passed"] for r in primary.values()))


def main():
    p=ArgumentParser()
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--lock",action="store_true")
    modes.add_argument("--run",action="store_true")
    p.add_argument("--workers",choices=(1,2),type=int,default=1)
    p.add_argument("--root",type=Path,default=HERE)
    args=p.parse_args()
    if args.lock:
        a.require(not (HERE/LOCK).exists(),"lock already exists")
        save_json(HERE/LOCK,protocol())
        return
    stamp=check()
    archive,record=args.root/DATA,args.root/REPORT
    if args.run:
        a.require(not archive.exists() and not record.exists(),"new output required")
        save_rows(archive,records(args.workers))
    prior=stats(original(),a.DRAW)
    a.require({k:v["summary"] for k,v in prior["primary"].items()}==
              json.loads((HERE/"audit223.json").read_bytes())["results"]["primary"],
              "initial result changed")
    replication=stats(fresh(archive),DRAW)
    report=dict(lock=stamp,archive=digest(archive),new_actions=len(SEEDS)*3*2240,
                initial=prior,replication=replication)
    a.require(check()==stamp,"version changed")
    if args.run:
        save_json(record,report)
    else:
        a.require(report==json.loads(record.read_bytes()),"summary mismatch")
    print(json.dumps(replication))


if __name__=="__main__":
    main()
