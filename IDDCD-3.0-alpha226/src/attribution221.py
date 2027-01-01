"""Follow-up to the reverse audit. Decompose a policy gap in matched whole trajectories."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from itertools import product,permutations
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

import bench221 as bench
from calibrate221 import world,calendar
from audit_check221 import SCENES
from check218 import require
from data219 import HERE,save_json,save_rows,load_rows,jsonline,digest
from mind220 import Individual220
from mind221 import Individual221
from physical221 import replay
from scenarios221 import signature
from stats220 import paired,resamples
from warning220 import WarningProbe,H

LOCK=HERE/"attribution_lock221.json"
START=32174000
COUNT=96
DRAW=32174902
B=100_000
ORDER=("replace","verify","brake")
CUBE=tuple("".join(k) for k in product("01",repeat=3))
ARMS=("local","one",*CUBE)
ANCHORS={"111":"adaptive221","011":"blank221","101":"passive221","110":"undamped221"}
TRIALS={"relation":(SCENES,2240),"one_pair":(("wide48",),3600)}


class LastPair(WarningProbe):
    def __init__(self,stream):
        super().__init__("local",stream)
        self.removed=0
        self.alerts=0

    def receive(self,r):
        super().receive(r)
        if self.t in self.warn:
            self.alerts+=1
            if any(mark>=0 and mark!=self.t and self.t<mark+H for mark in self.warn):
                self.removed+=1
            self.warn=[mark if mark==self.t else -1 for mark in self.warn]


class Factors(Individual221):
    def __init__(self,tag,stream):
        require(tag in CUBE,"invalid factor")
        super().__init__(714,mode="adaptive221" if tag[0]=="1" else "blank221",stream=stream)
        self.verify_role=tag[1]=="1"
        if tag[2]=="0":
            self.params221=(*self.params221[:2],0.,*self.params221[3:])

    def _redirect217(self,*args):
        if not self.verify_role:
            return Individual220._redirect217(self,*args)
        return super()._redirect217(*args)


def specs():
    rng=Random("221/attribution/five")
    for k in range(START,START+COUNT):
        stream=rng.getrandbits(64)
        for scenes,n in TRIALS.values():
            for s in scenes:
                yield k,stream,s,n


def run(spec,test=False):
    seed,stream,scene,n=spec
    initial,ticks,opens,key=calendar(seed,scene,n)
    require(signature(world(seed,scene,n)[1])==key,"calendar drift")
    outcomes={}
    heads={}
    with patch.object(bench,"setup",world):
        for tag in ARMS:
            if tag=="local":
                item=bench.trajectory(seed,scene,stream,n,"local")
            else:
                person=LastPair(stream) if tag=="one" else Factors(tag,stream)
                with patch.object(bench,"agent",return_value=person):
                    item=bench.trajectory(seed,scene,stream,n,"local" if tag=="one" else "adaptive221")
                if test and tag in ANCHORS:
                    reference=bench.trajectory(seed,scene,stream,n,ANCHORS[tag])
                    require(jsonline(reference)==jsonline(item),"ablation drift",tag)
                if tag=="one":
                    item.update(alerts=person.alerts,removed=person.removed)
                else:
                    if tag[0]=="0":
                        require(item["evidence"]["correct"]==item["evidence"]["wrong"]==0,"role override")
                    if tag[1]=="0":
                        require(item["role_checks"]==item["role_offers"]==0,"new invitation")
                    if tag[2]=="0":
                        require(item["progress"]["damped"]==item["progress"]["reranked"]==0,"brake")
            heads[tag]=replay(tag,item,initial,ticks,opens)
            outcomes[tag]=item
    prefix=(outcomes["111"]["first"] or n)*3
    require(len({codes[:prefix] for codes in heads.values()})==1,"action change before evidence")
    return dict(seed=seed,stream=stream,scene=scene,steps=n,calendar=key,arms=outcomes)


def identity():
    return dict(main=bench.frozen(),files={k:digest(HERE/k) for k in (
        "attribution_plan221.md","attribution221.py","calibrate221.py","calibrate_lock221.json",
        "audit221.py","audit_check221.py","audit221.json","warning220.py","physical221.py")})


def values(row,metric):
    y={m:x["high" if metric=="S" else metric] for m,x in row.items()}
    parts={k:[] for k in ORDER}
    for perm in permutations(range(3)):
        mode=["0"]*3
        for i in perm:
            prev="".join(mode)
            mode[i]="1"
            edge="".join(mode)
            parts[ORDER[i]].append(y[edge]-y[prev])
    add=sum if metric=="S" else fsum
    # Keep integer risks in units of one sixth of a severe tick until the end.
    result={k:add(v) for k,v in parts.items()}
    result.update(retain=6*(y["one"]-y["local"]),residual=6*(y["000"]-y["one"]))
    total=6*(y["111"]-y["local"])
    require(abs(add(result.values())-total)<1.e-11,"unassigned policy gap")
    result["total"]=total
    for i,k in enumerate(ORDER):
        result[k+"_alone"]=6*(y["111"]-y["111"[:i]+"0"+"111"[i+1:]])
    return result


def check_row(row,spec,lock,physical=False):
    seed,stream,s,n=spec
    require((row["seed"],row["stream"],row["scene"],row["steps"],row["build"])==(*spec,lock)
            and set(row["arms"])==set(ARMS),"bad metadata")
    one=row["arms"]["one"]
    require(0<=one["removed"]<=one["alerts"]<=n,"counts")
    if physical:
        a,b,c,h=calendar(seed,s,n)
        require(h==row["calendar"],"different clock")
        for mode,item in row["arms"].items():
            replay(mode,item,a,b,c)


def worker(job):
    folder,version,spec=job
    file=folder/f"{spec[0]}-{spec[2]}.jsonl.gz"
    if not file.exists():
        save_rows(file,[dict(run(spec),build=version)])
    record,=load_rows(file)
    check_row(record,spec,version)
    return digest(file)


def summary(raw,version,physical):
    buckets={}
    actions=0
    for r,spec in zip(load_rows(raw),specs(),strict=True):
        check_row(r,spec,version,physical)
        arms=r["arms"]
        actions+=len(arms)*r["steps"]
        buckets.setdefault(r["scene"],[]).append(arms)
    require(actions==12057600,"incomplete")
    figures={}
    for key,values0 in buckets.items():
        fields=("D","S","L","Y","C","cross","reads","fees","paid","role_checks")
        performance={m:{x:fmean(r[m][x] for r in values0) for x in fields} for m in ARMS}
        figures[key]=dict(performance=performance,alerts=sum(r["one"]["alerts"] for r in values0),
              removed=sum(r["one"]["removed"] for r in values0))
    comparisons={}
    for group,(episodes,n) in TRIALS.items():
        results={}
        for m in ("S","D"):
            blocks=[[values(r,m) for r in batch]
                    for batch in zip(*(buckets[k] for k in episodes),strict=True)]
            require(len(blocks)==COUNT,"unmatched pairing")
            estimates={}
            for label in blocks[0][0]:
                x=[sum(z[label] for z in line) for line in blocks]
                d=6*len(episodes)*(n if m=="S" else 1)
                test=paired(x,resamples(COUNT,DRAW,B),36,strict=True)
                estimates[label]=dict(mean=test["mean"]/d,interval=[v/d for v in test["interval"]],
                     lower=test["lower"],equal=test["equal"],higher=test["higher"])
            results[m]=estimates
        comparisons[group]=results
    return dict(scenes=figures,groups=comparisons,actions=actions,n=COUNT,source=digest(raw),
               build=version,draw=DRAW,resamples=B)


def main():
    p=ArgumentParser()
    q=p.add_mutually_exclusive_group()
    for name in ("demo","freeze","check","physical","sample"):
        q.add_argument("--"+name,action="store_true")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--scratch",type=Path,default=HERE/".runtime"/"attribution")
    p.add_argument("--jobs",type=int,default=1)
    o=p.parse_args()
    if o.demo:
        for scene,n in (("cycle",2240),("wide48",3600)):
            row=run((32100095,91034,scene,n),True)
            print(scene,"matched four anchors",row["arms"]["one"]["removed"],flush=True)
        return
    if o.freeze:
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,identity())
        print(digest(LOCK))
        return
    require(json.loads(LOCK.read_bytes())==identity(),"changed source")
    version=digest(LOCK)
    raw=o.out/"attribution221.jsonl.gz"
    result=o.out/"attribution221.json"
    if o.sample:
        spec=next(spec for spec in specs() if spec[2]=="cycle")
        row=next(r for r in load_rows(raw) if (r["seed"],r["scene"])==(spec[0],spec[2]))
        require(jsonline(row)==jsonline(dict(run(spec,True),build=version)),"different sample")
        print(spec,"and anchors matched")
        return
    if not (o.physical or o.check):
        folder=o.scratch
        folder.mkdir(exist_ok=True,parents=True)
        todo=list(specs())
        with ProcessPoolExecutor(max_workers=o.jobs) as pool:
            for i,h in enumerate(pool.map(worker,[(folder,version,t) for t in todo]),1):
                if i==1 or i%5==0:
                    print(i,len(todo),h[:8],flush=True)
        def data():
            for k,stream,s,n in todo:
                row,=load_rows(folder/f"{k}-{s}.jsonl.gz")
                check_row(row,(k,stream,s,n),version)
                yield row
        save_rows(raw,data())
    report=summary(raw,version,o.physical)
    if o.physical or o.check:
        require(json.loads(result.read_bytes())==report,"different comparisons")
    else:
        save_json(result,report)
    print(report["actions"],digest(result),flush=True)


if __name__=="__main__":
    main()
