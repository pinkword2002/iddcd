"""Changed here or elsewhere? Balanced per-site score under paired external histories."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

from audit218 import clone
from audit220 import NoWorld
from bench221 import frozen
from check218 import require
from data219 import HERE,load_rows,save_rows,save_json,digest,jsonline
from extra221 import N,work,read_one
from mind221 import Individual221
from observer221 import predict
from opening221 import switches,step
from prev212 import Habitat212,SITES212
from scenarios221 import setup,SITE
from stats220 import paired,resamples

LOCK=HERE/"location_lock221.json"
FIRST=32173000
SIZE=96
DRAW=32173902
B=100_000
PLACES=("near48","split48","near12")
PAIRS=(("location",0,1,0),("persistence",0,2,12))
OFFSETS=(17,31)
HORIZON=32
LEVEL=("all","unvisited","other_witness","no_witness","visited")


def assignments():
    rng=Random("221/placement/paired")
    return [(k,rng.getrandbits(64)) for k in range(FIRST,FIRST+SIZE)]


def inputs():
    return dict(main=frozen(),files={f:digest(HERE/f) for f in (
       "observer221.json","observer221.py","opening221.py","location_plan221.md",
       "location221.py","extra221.py")})


def projection(a,reference):
    """Evaluate after the decision boundary has been chosen, before taking action."""
    ledger=a.wm.service
    risk=predict(a.field221,"adaptive221",a.t,1,ledger)
    wide=predict(a.field221,"fixedscope221",a.t,1,ledger)
    out={}
    for site,j in reference.items():
        last=int(ledger[site][0]!=j)
        x=risk.get(site,0.)
        y=wide.get(site,0.)
        out[site]=(1.-x if last else x,last,1.-y if last else y)
    return out


def rollout(subject,world,parts,book):
    a,w,_=clone(subject,world,None)
    values=[]
    path=[]
    require(len(parts)==HORIZON,"truncated calendar")
    for k,part in enumerate(parts):
        values.append(projection(a,book))
        entry,_=step(w,a,part)
        path.append(entry)
    return values,path


def first_witness(one,two):
    for j,(x,y) in enumerate(zip(one,two,strict=True)):
        if x!=y:
            require(x.mark==y.mark and x.intake!=y.intake and any(x.intake) and any(y.intake),
                   "foreknowledge or different actions before the first receipt",j)
            return j
    return HORIZON


def compare(name,book,a,b,parts,origin):
    x,px=a
    y,py=b
    witness=first_witness(px,py)
    require(witness>=origin and x[:witness+1]==y[:witness+1],
            "information prior to feedback",name,witness)
    records=[]
    for age in OFFSETS:
        left,right=[v[age].law for v in parts]
        different=[s for s in SITES212 if left[s][0]!=right[s][0]]
        require(len(different)==4,"unbalanced difference",name)
        seen={v.mark[0] for path in (px,py) for v in path[origin:age] if any(v.intake)}
        for site in different:
            if site not in book:
                continue
            original=book[site]
            side=int(left[site][0]==original)
            require((right[site][0]!=original)==bool(side),"not a matched pair")
            high,low=(y[age][site],x[age][site]) if side else (x[age][site],y[age][site])
            require(all(0<=p<=1 for p in high+low),"out of range")
            if witness>=age:
                require(high==low,"unexplained discrimination")
            records.append((SITE[site],age,side,int(SITE[site] in seen),int(witness<age),high,low))
    return dict(witness=witness if witness<HORIZON else None,records=records)


def run(seed,stream,limit=20):
    a=Individual221(714,stream=stream)
    w,_=setup(seed,"stable",N)
    order,calendar=switches(seed)
    cases=[]
    log=sha256()
    actions=0
    with patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for t,period in enumerate(calendar["stable"]):
            if t in order:
                require(w.t==a.t==t and not a.field221.changes,"contaminated starting point")
                book={s:info[0] for s,info in a.wm.service.items()}
                require(all(j==w.law[s][0] for s,j in book.items()),"incorrect initial role")
                parts=[calendar[k][t:t+HORIZON] for k in PLACES]
                trials=[rollout(a,w,v,book) for v in parts]
                for values,trace in trials:
                    actions+=len(trace)
                    log.update(jsonline(trace).encode())
                cases.append({name:compare(name,book,trials[i],trials[j],(parts[i],parts[j]),origin)
                                for name,i,j,origin in PAIRS})
                if len(cases)==limit<20:
                    break
            entry,hit=step(w,a,period)
            require(not hit,"stable parent changed")
            actions+=1
            log.update(jsonline(entry).encode())
    require(len(cases)==limit and (limit<20 or actions==N+20*3*32),"incomplete history")
    return dict(actions=actions,windows=cases,trace=log.hexdigest())


def group(records,level):
    subset=[]
    for s,age,side,seen,witness,p,q in records:
        if level=="all" or level=="unvisited" and not seen or (
             level=="other_witness" and not seen and witness) or (
             level=="no_witness" and not seen and not witness) or level=="visited" and seen:
            subset.append((p,q))
    if not subset:
        return None
    def brier(j):
        return fmean(((1.-p[j])**2+q[j]**2)*.5 for p,q in subset)
    return dict(n=len(subset),positive=fmean(p[0] for p,q in subset),
          negative=fmean(q[0] for p,q in subset),gap=fmean(p[0]-q[0] for p,q in subset),
          loss=brier(0),receipt=brier(1),wide=brier(2))


def describe(records,level):
    values=[g for cells in records if (g:=group(cells,level))]
    n=len(values)
    if not n:
        return dict(n=0,paired=0)
    out=dict(n=n,paired=sum(x["n"] for x in values))
    for k in ("positive","negative","gap","loss","receipt","wide"):
        out[k]=fmean(x[k] for x in values)
    if level in ("all","unvisited"):
        require(n>=2,"insufficient sample")
        def test(delta):
            item=paired(delta,resamples(n,DRAW,B),16,strict=True)
            return {k:item[k] for k in ("interval","mean","lower","higher","equal")}
        out["tests"]=dict(gap=test(x["gap"] for x in values),
               half=test(x["loss"]-.25 for x in values),
               receipt=test(x["loss"]-x["receipt"] for x in values),
               wide=test(x["loss"]-x["wide"] for x in values))
    return out


def summarize(rows):
    results={}
    for name,i,j,origin in PAIRS:
        visits=[[e for w in r["windows"] for e in w[name]["records"]] for r in rows]
        result={level:describe(visits,level) for level in LEVEL}
        hits=[w[name]["witness"] for r in rows for w in r["windows"]]
        m=result["unvisited"]["paired"]
        require(result["all"]["paired"]==result["visited"]["paired"]+m and
             m==result["other_witness"]["paired"]+result["no_witness"]["paired"] and
             result["no_witness"].get("gap",0)==0,"partition error")
        results[name]=dict(groups=result,possible=SIZE*20*len(OFFSETS)*4,windows=len(hits),
             discriminating=sum(x is not None for x in hits))
    return dict(comparisons=results,actions=sum(r["actions"] for r in rows),
                draw=DRAW,n=len(rows),resamples=B)


def main():
    p=ArgumentParser()
    g=p.add_mutually_exclusive_group()
    for k in ("demo","check","sample","freeze"):
        g.add_argument("--"+k,action="store_true")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--scratch",type=Path,default=HERE/".runtime"/"location")
    p.add_argument("--jobs",type=int,default=1)
    o=p.parse_args()
    if o.demo:
        d=run(32100089,7701)
        print(d["actions"],d["trace"])
        return
    if o.freeze:
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,inputs())
        print(digest(LOCK))
        return
    require(inputs()==json.loads(LOCK.read_bytes()),"changed sources")
    build=digest(LOCK)
    raw=o.out/"location221.jsonl.gz"
    dest=o.out/"location221.json"
    jobs=assignments()
    if o.sample:
        seed,stream=jobs[0]
        require(jsonline(next(load_rows(raw)))==jsonline(dict(seed=seed,stream=stream,build=build,
                   **run(seed,stream))),"different subjects")
        print(seed,"matched forecast histories")
        return
    if not o.check:
        o.scratch.mkdir(parents=True,exist_ok=True)
        paths=[o.scratch/f"{k}.jsonl.gz" for k,s in jobs]
        with ProcessPoolExecutor(max_workers=o.jobs) as pool:
            for index,(digest0,n) in enumerate(pool.map(work,[(run,spec,build,path)
                                  for path,spec in zip(paths,jobs,strict=True)]),1):
                print(index,len(jobs),digest0[:8],n,flush=True)
        save_rows(raw,(read_one(p,build,t) for p,t in zip(paths,jobs,strict=True)))
    rows=list(load_rows(raw))
    require([(r["seed"],r["stream"]) for r in rows]==jobs and
             all(r["build"]==build for r in rows),"unexpected history")
    result=dict(source=digest(raw),build=build,**summarize(rows))
    if o.check:
        require(json.loads(dest.read_bytes())==result,"different summary")
    else:
        save_json(dest,result)
    print(digest(dest),flush=True)


if __name__=="__main__":
    main()
