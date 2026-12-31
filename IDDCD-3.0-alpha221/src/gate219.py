"""Separate occasion-matched and single-gate controls. No change to the main arms."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import fmean
from math import fsum
import json

from bench219 import Observer,bounds,draws
from bench218 import trajectory,validate
from bench216 import check
from data219 import HERE,save_json,load_rows,save_rows
from mind219 import Individual219,chance,SCHEDULE
from scenes217 import SCENES

ARMS=("full","single","rate")
BATCH=(tuple(range(2198100,2198164)),tuple(range(2198300,2198332)))

def rate():
    d=json.loads((HERE/"tune219.json").read_bytes())
    check(tuple(d["selected"])==SCHEDULE,"development lock")
    ix=next(i for i,r in enumerate(d["table"]) if r["schedule"]==d["selected"])
    ps=[r["arms"][ix]["profile"] for r in d["rows"]]
    x=sum(v["authorized"] for v in ps)/sum(v["invited"] for v in ps)
    check(.1<=x<=.9,"overlap")
    return x

class Comparison(Individual219):
    def __init__(self,name,stream,fixed):
        super().__init__(stream=stream)
        self.rule=name
        self.fixed=fixed
    def _select219(self,options):
        ix,v=super()._select219(options)
        if self.rule=="single":
            v.update(p=chance(v["score"],1.,self.schedule),
                     p0=chance(v["score"]-v["correction"],1.,self.schedule))
        elif self.rule=="rate":
            v.update(p=self.fixed,p0=self.fixed)
        else:
            raise ValueError("unknown comparison")
        return ix,v

def jobs():
    p=rate()
    out=[]
    for j,seeds in enumerate(BATCH):
        rng=Random(2198511+j)
        out.extend((k,s,rng.getrandbits(64),10000 if j else 2048,p) for k in seeds for s in SCENES)
    return out

def trial(job):
    seed,scene,stream,n,p=job
    data={}; logs={}
    for mode in ARMS:
        def make(_,stream):
            return Individual219(stream=stream) if mode=="full" else Comparison(mode,stream,p)
        log=Observer("adaptive219")
        r=trajectory(seed,scene,"adaptive219",stream,n,factory=make,observer=log)
        logs[mode]=log.finish(r)
        data[mode]=r
    return dict(task=list(job),arms=data,ledger=logs)

def summary(rows):
    p=rate()
    check([tuple(r["task"]) for r in rows]==jobs(),"supplementary sample")
    out=dict(rate=p)
    for j,seeds in enumerate(BATCH):
        n=10000 if j else 2048
        group=[r for r in rows if r["task"][3]==n]
        table={}; tests={}
        for r in group:
            check(set(r["arms"])==set(r["ledger"])==set(ARMS),"missing strategy")
            for m,v in r["arms"].items():
                validate("adaptive218",v,n)
                check(v["progress219"]["invited"]==v["timing"]["invited"],"clock")
        values={}
        for m in ARMS:
            facts={}
            for k in ("gap","severe","longest","cross"):
                key="high" if k=="severe" else k
                factor={"severe":1./n,"cross":1000./n}.get(k,1.)
                a=[r["arms"][m][key] for r in group]
                facts[k]=[factor*fmean(a[i:i+5]) for i in range(0,len(a),5)]
            values[m]=facts
            table[m]={key:fmean(v) for key,v in facts.items()}
        boot=draws(len(seeds),2198991+j)
        for m in ("single","rate"):
            tests[m]={}
            for key,own in values["full"].items():
                v=[x-y for x,y in zip(own,values[m][key],strict=True)]
                ci=bounds(v,boot,16)
                tests[m][key]=dict(mean=fmean(v),interval=ci)
            t=tests[m]
            t["met"]=(t["gap"]["interval"][1]<0 and t["severe"]["interval"][1]<=.01
                      and t["longest"]["interval"][1]<=25)
        out[str(n)]=dict(actions=n*len(group)*len(ARMS),worlds=len(group),means=table,tests=tests)
    return out

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=args.out/"gate219.jsonl.gz"; report=args.out/"gate219.json"
    if args.check:
        rows=list(load_rows(data))
        check(summary(rows)==json.loads(report.read_bytes()),"gate statistics")
    else:
        rows=[]
        tasks=jobs()
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for i,v in enumerate(pool.map(trial,tasks),1):
                rows.append(v)
                if i%5==0: print("gate",i,len(tasks),flush=True)
        save_rows(data,rows)
        save_json(report,summary(rows))
