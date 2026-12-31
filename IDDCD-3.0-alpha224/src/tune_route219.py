"""Ordinary service choice first. The 218 gate is frozen during development."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from bench217 import check, static_checks, check_cost
from routing219 import Route219
from scenes217 import World217, SCENES

HERE=Path(__file__).resolve().parent
SEEDS=tuple(range(2190110,2190126))
STEPS=1536
GRID=((1.,0.,0.,0.),(1.45,0.,0.,0.),(1.,1.,0.,0.),(1.,0.,.9,0.),
      (1.,0.,0.,.45),(1.,1.,.9,0.),(1.45,1.,.9,0.),(1.35,1.,.9,.45),
      (1.45,1.8,.9,0.),(1.1,1.8,.55,.45),(1.35,.6,.55,.2),(1.7,1.,.9,.45))

def jobs():
    rng=Random(2190910)
    return [(k,s,rng.getrandbits(64)) for k in SEEDS for s in SCENES]

def trial(task):
    k,s,stream=task
    data=[]
    for settings in GRID:
        a=Route219(stream=stream)
        a.settings=settings
        w=World217(k,s)
        loss=high=run=peak=0
        moves=bytearray()
        for _ in range(STEPS):
            o,d,rates,old=w.public,w.gaps,w.rates,a.provisional
            cmd=a.decide(o,d)
            moves.append(cmd)
            static_checks(a,a.last,cmd,o,old)
            r=w.step(cmd,a.last["tokens"])
            gap,sev=check_cost(o,d,rates,cmd,a.last["tokens"],r)
            a.receive(r)
            loss+=gap
            high+=sev
            run=run+1 if sev else 0
            peak=max(peak,run)
        data.append(dict(gap=loss/STEPS,high=high,longest=peak,
                         cross=a.progress218()["authorized"],actions=sha256(moves).hexdigest()))
    return dict(seed=k,scene=s,stream=stream,arms=data)

def summarize(rows):
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"route dev sample")
    table=[]
    for ix,settings in enumerate(GRID):
        parts=[r["arms"][ix] for r in rows]
        d=fmean(x["gap"] for x in parts)
        s=fmean(x["high"] for x in parts)/STEPS
        l=fmean(x["longest"] for x in parts)
        table.append(dict(settings=list(settings),D=d,S=s,L=l,loss=d+.2*s+.00005*l))
    return dict(table=table,selected=min(table,key=lambda x:x["loss"])["settings"],
                steps=STEPS*len(rows)*len(GRID))

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i,r in enumerate(pool.map(trial,jobs()),1):
            rows.append(r)
            if i%5==0:
                print("routes",i,len(jobs()),flush=True)
    q=summarize(rows)
    args.out.mkdir(exist_ok=True,parents=True)
    (args.out/"tune_route219.json").write_text(json.dumps(dict(rows=rows,**q),sort_keys=True,indent=2)+"\n")
    print(q)
