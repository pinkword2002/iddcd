"""Final development sample only. Lock scoring and candidate order before running this script."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean

from data219 import HERE,save_json
from mind220 import Individual220
from scenes217 import SCENES,World217

SEEDS=tuple(range(2200120,2200152))
H=1536
# Immediate opportunity, risk increment, search, survival time, competing
# small local gain discount, neighbourhood cue, three post-failure holds.
OPTIONS=(
    (1.00,.80,.35,.50,0.,0.,4,10,16),
    (1.40,1.,.20,.50,0.,0.,4,10,16),
    (1.40,.75,.25,.50,.62,1.,4,10,16),
    (1.35,.6,.30,.45,.80,1.,4,10,16),
    (1.35,.6,.30,.45,.60,.6,6,14,24),
    (1.50,.6,.30,.45,.35,.6,4,10,16),
    (1.70,.5,.40,.25,.35,.5,6,14,24),
    (1.40,.6,.30,.50,.62,.8,0,9,15),
    (1.50,1.,.25,.75,.25,.8,0,9,15),
    (1.50,.75,.25,.50,.50,1.,6,14,24),
    (1.60,.4,.50,.75,.50,1.,4,10,16),
    (1.40,.6,.55,.50,.65,.6,4,10,16),
    (1.40,1.,.15,.25,.50,.6,6,14,24),
    (1.50,.6,.25,.50,.75,1.,12,12,12),
    (1.25,1.3,.15,.50,.10,.6,4,10,16),
    (1.50,1.,.35,.50,.50,.8,4,10,16))
FIELDS=("gap","severe","cap","longest","single")
COEFF=(1.,.45,.20,.00008,.00005)

def jobs():
    rng=Random(2209500)
    return [(k,s,rng.getrandbits(64)) for k in SEEDS for s in SCENES]

def trial(job):
    seed,scene,stream=job
    results=[]
    for params in OPTIONS:
        a=Individual220(714,stream=stream)
        a.params220=params
        w=World217(seed,scene)
        loss=high=cap=run=peak=single=0
        path=bytearray()
        for _ in range(H):
            act=a.decide(w.public,w.gaps)
            path.append(act)
            r=w.step(act,a.last["tokens"])
            a.receive(r)
            mx=max(r.gaps)
            loss+=sum(r.gaps)/5.
            high+=mx>=.75
            cap+=mx==1.
            run=run+1 if mx>=.75 else 0
            peak=max(peak,run)
            single=max(single,*a.age220)
        results.append([loss/H,high/H,cap/H,peak,single,sha256(path).hexdigest()])
    return [seed,scene,stream,results]

def summarize(rows):
    if [tuple(r[:3]) for r in rows]!=jobs() or any(len(r[3])!=len(OPTIONS) for r in rows):
        raise ValueError("development sample")
    table=[]
    for ix,params in enumerate(OPTIONS):
        means=[fmean(r[3][ix][k] for r in rows) for k in range(len(FIELDS))]
        for r in rows:
            d,s,c,L,Y,trace=r[3][ix]
            if not (0<=d<=1 and 0<=c<=s<=1 and 0<=Y<=L<=H*s+1.e-9 and len(trace)==64):
                raise ValueError("development metrics")
        table.append(dict(index=ix,params=list(params),score=sum(x*y for x,y in zip(means,COEFF)),
                          **dict(zip(FIELDS,means))))
    best=min(range(len(table)),key=lambda j:table[j]["score"])
    return dict(actions=len(rows)*H*len(OPTIONS),weights=dict(zip(FIELDS,COEFF)),
                winner=best,params=list(OPTIONS[best]),table=table)

def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    path=args.out/"tune220.json"
    if args.check:
        obj=json.loads(path.read_text())
        rows=obj.pop("rows")
        if obj!=summarize(rows):
            raise ValueError("tuning summary does not match records")
    else:
        rows=[]
        with ProcessPoolExecutor(args.jobs) as pool:
            for row in pool.map(trial,jobs()):
                rows.append(row)
                if len(rows)%5==0:
                    print(len(rows),len(jobs()),flush=True)
        obj=summarize(rows)
        save_json(path,dict(obj,rows=rows))
    for metric in sorted(obj["table"],key=lambda r:r["score"]):
        print(metric)
    print("winner",obj["winner"],obj["params"])

if __name__=="__main__":
    main()
