"""Do the assigned odds favor the right finalist when the vote budget is held fixed?"""
from argparse import ArgumentParser
from collections import Counter
from itertools import zip_longest
from math import fsum,isclose
from pathlib import Path
from random import Random
from statistics import fmean
import json

from check218 import require
from data219 import HERE,digest,save_json,load_rows,save_rows,jsonline
import horizon224 as h
from horizon224_check import row_checks
from stats220 import resamples,pct

START,SIZE,SEED,REPS=32460000,48,32460951,50000
LOCK=HERE/"priority224_lock.json"
DATA=HERE/"priority224.jsonl.gz"
RESULT=HERE/"priority224.json"
FOLDER=HERE/".runtime"/"priority224"


def specs():
    rng=Random("224/matched-priority")
    for k in range(START,START+SIZE):
        stream=rng.getrandbits(64)
        for scene in ("pair","relay"):
            yield k,scene,stream


def contract():
    return dict(intervention=h.check(224),first=START,size=SIZE,seed=SEED,reps=REPS,
        files={name:digest(HERE/name) for name in ("priority224.py","priority224_plan.md",
               "horizon224_check.py","stats220.py","check218.py","calibrate221.py")})


def check():
    require(contract()==json.loads(LOCK.read_bytes()),"priority diagnostic changed")
    return digest(LOCK)


def value(p,q,means):
    require(0<p<1 and 0<q<1 and set(means)=={"00","01","10","11"},"wrong slate")
    r,s=p*(1-q),(1-p)*q
    gap=means["01"]-means["10"]
    common=(1-p)*(1-q)*means["00"]+p*q*means["11"]
    original=common+r*means["10"]+s*means["01"]
    balanced=common+.5*(r+s)*(means["10"]+means["01"])
    gain=(p-q)*gap/2
    oracle=.5*(r+s)*abs(gap)
    first=.5*(r+s)*gap
    require(isclose(balanced-original,gain,abs_tol=2e-15,rel_tol=0.) and
            abs(gain)<=oracle+1e-15,"inconsistent priorities")
    return dict(advantage=gain,swapped=-gain,first=first,oracle_order=abs(gain),
                oracle=oracle,single=r+s,control=balanced,assigned=original)


def measure(row,stat):
    after=[]
    actual={e[0]:e for e in row["path"]["events"]}
    for window in row["forks"]:
        if "pair" not in window["tags"]:
            continue
        t=window["at"]
        _,ids,probs,_,_=actual[t]
        p,q=probs
        require(len(ids)==2 and len(window["paths"])==4,"unmatched slate")
        stat["paired"]+=1
        stat["first_has_higher_probability"]+=p>q
        paths=window["paths"]
        logs={key:h.unpack(trial["log"],192) for key,trial in paths.items()}
        for j,k in enumerate(h.HORIZONS):
            means={key:a["means"][j] for key,a in paths.items()}
            severe={key:sum(1 for _,flag,_ in log[:k] if flag&16)/k for key,log in logs.items()}
            v=value(p,q,means)
            v["severe"]=value(p,q,severe)["advantage"]
            v.update(horizon=k,step=t+1,scene=row["scene"],ids=ids,p=probs)
            after.append(v)
    require(len(after)<=6,"excess windows")
    return after


def summarize(people):
    blocks=list(people.values())
    draws=resamples(len(blocks),SEED,REPS)
    out={}
    for k in h.HORIZONS:
        members=[[item for item in block if item["horizon"]==k] for block in blocks]
        delta=[fsum(v["advantage"] for v in b)/4 for b in members]
        require(len(delta)==SIZE,"independent worlds")
        values=sorted(fsum(map(delta.__getitem__,r))/SIZE for r in draws)
        lo,hi=pct(values,.025/3),pct(values,1-.025/3)
        active=[x for b in members for x in b]
        detail={}
        for name in ("swapped","first","oracle_order","oracle","single","severe"):
            detail[name]=fsum(item[name] for item in active)/(SIZE*4)
        pos=sum(v["advantage"]>1e-10 for v in active)
        neg=sum(v["advantage"]< -1e-10 for v in active)
        out[str(k)]=dict(mean=fmean(delta),interval=[lo,hi],passed=lo>0,
            better=pos,worse=neg,ties=len(active)-pos-neg,worlds=SIZE,
            worlds_with_opportunity=sum(bool(b) for b in members),per_world=delta,**detail)
    return out


def analyze(source):
    tag=check()
    people={}
    statistics=Counter()
    for spec,r in zip_longest(specs(),load_rows(source)):
        require(spec and r and r["lock"]==tag,"extra or missing record")
        items,count,d= row_checks(r,spec,224)
        statistics.update(branches=count,records=1,choices=d)
        adding=measure(r,statistics)
        require(sum("pair" in x["tags"] for x in items)*3==len(adding),"window eligibility")
        people.setdefault(str(r["seed"]),[]).extend(adding)
    statistics["opportunities"]=SIZE*4
    statistics["physical_steps"]=statistics["records"]*2240+statistics["branches"]*192
    scores=summarize(people)
    return dict(archive=digest(source),lock=tag,coverage=dict(statistics),results=scores,
                supported=all(x["passed"] for x in scores.values()),windows=people)


def generate(base,dest):
    tag=check()
    base.mkdir(parents=True,exist_ok=True)
    names=[]
    for i,spec in enumerate(specs(),1):
        seed,name,stream=spec
        item=base/(tag[:12]+"-"+str(seed)+"-"+name+".gz")
        if not item.exists():
            save_rows(item,[dict(h.run(spec,224),lock=tag)])
        trial,=load_rows(item)
        require(trial["lock"]==tag and tuple(trial[x] for x in ("seed","scene","stream"))==spec,
                "wrong shard")
        names.append(item)
        if i%8==0:
            print(i,SIZE*2,flush=True)
    require(tag==check(),"protocol drift")
    save_rows(dest,(next(load_rows(x)) for x in names))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("mode",choices=("freeze","run","check"))
    cli.add_argument("--folder",type=Path,default=FOLDER)
    cli.add_argument("--source",type=Path,default=DATA)
    cli.add_argument("--out",type=Path,default=RESULT)
    opt=cli.parse_args()
    if opt.mode=="freeze":
        if not LOCK.exists():
            save_json(LOCK,contract())
        print(check())
    else:
        if opt.mode=="run":
            require(not opt.source.exists() and not opt.out.exists(),"use different outputs")
            generate(opt.folder,opt.source)
        result=analyze(opt.source)
        if opt.mode=="run":
            save_json(opt.out,result)
        else:
            require(result==json.loads(opt.out.read_bytes()),"different priority results")
        print(jsonline(result["coverage"]),result["supported"])
