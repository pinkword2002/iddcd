"""Choose activation sharpness and need protections strictly on development worlds."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import fmean

from bench217 import check,static_checks,check_cost
from data219 import HERE,save_json
from mind219 import Individual219
from scenes217 import World217,SCENES

GRID=tuple((cost,weight,slope) for cost in (.001,.006)
           for weight,slope in ((0.,400.),(.25,350.),(.65,300.)))
SEEDS=tuple(range(2190400,2190424))
STEPS=2048

def jobs():
    rng=Random(2190930)
    return [(k,s,rng.getrandbits(64)) for k in SEEDS for s in SCENES]

def trial(task):
    k,s,stream=task
    data=[]
    for schedule in GRID:
        a=Individual219(stream=stream)
        a.schedule=schedule
        w=World217(k,s)
        loss=high=run=peak=0
        cmds=bytearray()
        for _ in range(STEPS):
            o,d,rates,old=w.public,w.gaps,w.rates,a.provisional
            cmd=a.decide(o,d)
            cmds.append(cmd)
            static_checks(a,a.last,cmd,o,old)
            r=w.step(cmd,a.last["tokens"])
            gap,sev=check_cost(o,d,rates,cmd,a.last["tokens"],r)
            a.receive(r)
            loss+=gap
            high+=sev
            run=run+1 if sev else 0
            peak=max(peak,run)
        data.append(dict(gap=loss/STEPS,high=high,longest=peak,profile=a.progress219(),
                         actions=sha256(cmds).hexdigest()))
    return dict(seed=k,scene=s,stream=stream,arms=data)

def summarize(rows):
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"gate dev sample")
    table=[]
    for i,schedule in enumerate(GRID):
        q=[r["arms"][i] for r in rows]
        d=fmean(v["gap"] for v in q)
        s=fmean(v["high"] for v in q)/STEPS
        l=fmean(v["longest"] for v in q)
        table.append(dict(schedule=list(schedule),D=d,S=s,L=l,loss=d+.2*s+.00005*l,
                     cross=sum(v["profile"]["authorized"] for v in q)))
    return dict(table=table,selected=min(table,key=lambda v:v["loss"])["schedule"],
                steps=len(rows)*len(GRID)*STEPS)

def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i,r in enumerate(pool.map(trial,jobs()),1):
            rows.append(r)
            if i%5==0:
                print("gates",i,len(jobs()),flush=True)
    q=summarize(rows)
    save_json(args.out/"tune219.json",dict(**q,rows=rows))
    print(q)

if __name__=="__main__":
    main()
