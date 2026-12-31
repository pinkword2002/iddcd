"""Simulator-only fitting data. Generate no labels inside the deployed policy."""
from argparse import ArgumentParser
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from bench217 import check,static_checks,check_cost
from data219 import HERE,save_rows
from offer219 import Offers219,FIELDS
from scenes217 import World217,SCENES

FIT=tuple(range(2190200,2190328))
STEPS=1536
H=12

def jobs():
    rng=Random(2190920)
    return [(k,s,rng.getrandbits(64),rng.getrandbits(64)) for k in FIT for s in SCENES]


class Sampler219(Offers219):
    """Choose either candidate uniformly, then sample commitment independently."""
    def __init__(self,stream,assign,route):
        super().__init__(714,stream=stream)
        self.settings=tuple(route)
        self.select=Random(assign)

    def _select219(self,options):
        index=int(self.select.random()<.5 and len(options)==2)
        z,x=options[index]
        return index,dict(start=z["start"],index=index,features=x,p=.45,p0=.45,
                          options=len(options))

def step(a,w,force=None):
    o,d,rates,old=w.public,w.gaps,w.rates,a.provisional
    cmd=a.decide(o,d,force217=force)
    static_checks(a,a.last,cmd,o,old)
    r=w.step(cmd,a.last["tokens"])
    gap,high=check_cost(o,d,rates,cmd,a.last["tokens"],r)
    a.receive(r)
    return cmd,gap,high,r.gaps,r.site,bool(a._judgment217)

def measure(window,f):
    src=window[0][4]
    ready=next((j+1 for j,v in enumerate(window) if v[5] and v[4]!=src),H+1)
    return ["".join(str(c[0]) for c in window),sum(c[1] for c in window)/H,
            sum(c[2] for c in window),sum(c[3][f] for c in window)/H,ready]

def trial(args):
    (k,scene,stream,assign),route=args
    a,w=Sampler219(stream,assign,route),World217(k,scene)
    output=[]; pending=deque(); trace=deque(maxlen=H); actions=bytearray()
    for n in range(1,STEPS+1):
        ready=(n+H-1<=STEPS and a._recent217==(n-1,w.site) and w.public.ready
               and n>a.timing218.until)
        if ready:
            anchor=max(range(5),key=w.gaps.__getitem__)
            x,y=deepcopy((a,w),{id(a.port.bank):a.port.bank})
        row=step(a,w)
        trace.append(row)
        actions.append(row[0])
        if a._choice219 and n+H-1<=STEPS:
            check(ready,"training preflight",n)
            v=a._choice219
            alt=[step(x,y,not v["chosen"])]
            check(x._choice219==dict(v,chosen=not v["chosen"]),"counterfactual coin leak")
            alt.extend(step(x,y) for _ in range(H-1))
            check(x.benefit.last["start"]==n,"missing paired label")
            pending.append((v,anchor,measure(alt,anchor)))
        if pending and pending[0][0]["start"]==n-H+1:
            v,f,other=pending.popleft()
            observed=measure(trace,f)
            no,yes=(other,observed) if v["chosen"] else (observed,other)
            check(a.benefit.last["start"]==v["start"] and
                  abs(a.benefit.last["total"]/H-observed[1])<1.e-12,"factual label")
            output.append([v["start"],v["index"],v["options"],v["chosen"],v["features"],no,yes])
    check(not pending,"truncated fitting sample")
    return dict(seed=k,scene=scene,stream=stream,assign=assign,route=route,
                events=output,actions=sha256(actions).hexdigest())

def validate(rows,route):
    check([(r["seed"],r["scene"],r["stream"],r["assign"]) for r in rows]==jobs(),"fit group")
    for r in rows:
        check(list(r["route"])==list(route),"unregistered routing")
        prev=-6
        choose=Random(r["assign"])
        for n,j,count,t,x,no,yes in r["events"]:
            check(6<=n-prev and n+H-1<=STEPS and j==int(choose.random()<.5 and count==2)
                  and type(t) is bool and len(x)==len(FIELDS),"invalid development row")
            for act,v,sev,fc,et in (no,yes):
                check(len(act)==H and 0<=v<=1 and 0<=fc<=1 and 0<=sev<=H and 2<=et<=H+1,"labels")
            prev=n

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--route",type=Path,default=HERE/"tune_route219.json")
    a=p.parse_args()
    r=json.loads(a.route.read_bytes())["selected"]
    rows=[]
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        for i,y in enumerate(pool.map(trial,[(j,r) for j in jobs()]),1):
            rows.append(y)
            if i%10==0:
                print(i,"/",len(jobs()),sum(len(q["events"]) for q in rows),flush=True)
    validate(rows,r)
    save_rows(a.out/"develop219.jsonl.gz",rows)
