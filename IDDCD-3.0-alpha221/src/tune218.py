"""Select only two scheduling constants on a small, separate development cohort."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

import foresight218 as timing
from bench217 import check, static_checks, check_cost
from mind218 import Individual218
from scenes217 import World217, SCENES

HERE=Path(__file__).resolve().parent
GRID=tuple((base,slope) for base in (.16,.24,.38) for slope in (60.,105.))
SEEDS=tuple(range(2180140,2180156))
STEPS=2048


def jobs():
    rng=Random(2180160)
    return [(seed,scene,rng.getrandbits(64)) for seed in SEEDS for scene in SCENES]


def one(seed,scene,stream,base,slope):
    with patch.multiple(timing,BASE=base,SLOPE=slope):
        a=Individual218(stream=stream)
        w=World217(seed,scene)
        loss=high=run=peak=0
        actions=bytearray()
        for t in range(STEPS):
            o,d,rates,old=w.public,w.gaps,w.rates,a.provisional
            cmd=a.decide(o,d)
            actions.append(cmd)
            static_checks(a,a.last,cmd,o,old)
            r=w.step(cmd,a.last["tokens"])
            gap,sev=check_cost(o,d,rates,cmd,a.last["tokens"],r)
            a.receive(r)
            loss+=gap
            high+=sev
            run=run+1 if sev else 0
            peak=max(peak,run)
        return dict(base=base,slope=slope,D=loss/STEPS,high=high,L=peak,
                    checks=a.progress218()["authorized"],actions=sha256(actions).hexdigest())


def trial(job):
    k,s,r=job
    return dict(seed=k,scene=s,stream=r,arms=[one(k,s,r,*pair) for pair in GRID])


def summarize(rows):
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"development seeds")
    table=[]
    for i,(b,v) in enumerate(GRID):
        cells=[r["arms"][i] for r in rows]
        check(all((c["base"],c["slope"])==(b,v) and 0<=c["D"]<=1 and
                  0<=c["L"]<=c["high"]<=STEPS for c in cells),"development grid")
        d=fmean(c["D"] for c in cells)
        s=fmean(c["high"] for c in cells)/STEPS
        l=fmean(c["L"] for c in cells)
        table.append(dict(base=b,slope=v,D=d,S=s,L=l,checks=fmean(c["checks"] for c in cells),
                          loss=d+.20*s+.00005*l))
    selected=min(table,key=lambda x:x["loss"])
    return dict(table=table,selection=[selected["base"],selected["slope"]],
                steps=STEPS*len(rows)*len(GRID))


def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for j,row in enumerate(pool.map(trial,jobs()),1):
            rows.append(row)
            if j%5==0:
                print("development",j,len(jobs()),flush=True)
    result=summarize(rows)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"tune218.json").write_text(json.dumps(dict(rows=rows,**result),indent=2,
                                                allow_nan=False,sort_keys=True)+"\n")
    print(result["selection"])


if __name__=="__main__":
    main()
