"""An offline one-decision counterfactual, never visible to an actor."""
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
from argparse import ArgumentParser
from collections import Counter,defaultdict
from base64 import b64decode
from concurrent.futures import ProcessPoolExecutor,as_completed
from hashlib import sha256
from itertools import chain
from math import fsum
from statistics import fmean
import fcntl,json

import bench239 as b
from lab225 import monitored,clone,tick,bind,bitmask,require
from check218 import physical
from check225 import replay
from calibrate221 import calendar
from duration223 import calendar as long_calendar
from horizon224 import pack,unpack
from data219 import HERE,digest,jsonline,load_rows,save_rows
from stats239 import test,verify_or_save

WINDOWS=(12,48,192)
STRATA=("all","high","group","local")
GROUPS=("main","long")
FAMILY=dict(severe=len(WINDOWS)*len(STRATA)*len(GROUPS),prediction=2*len(GROUPS))
WORK=HERE/".runtime"/"forks239"
ARCHIVE=HERE/"forks239.jsonl.gz"
RESULT=HERE/"forks239.json"
ROWS=HERE/"forks239_worlds.jsonl.gz"

def check(write=False):
    files=("fork239.py","fork239_plan.md")
    return bind("forks239",dict(subject=b.check(),groups=list(GROUPS),window=list(WINDOWS),
              strata=list(STRATA),family=FAMILY,files={f:digest(HERE/f) for f in files}),write)

def fingerprint(record):
    return sha256(jsonline(record).encode()).hexdigest()

def local(meta):
    return b.CODE.iter_unpack(b64decode(meta,validate=True))

def pick(spec,raw):
    return dict(prefix=raw["prefix"],**{k:raw["arms"][b.FULL][k] for k in ("actions","meta","labels")})

def question(info):
    if not info.get("comparisons"):return None
    return (info["intent"],info["plans"],info["comparisons"],info["alternatives"],info["rule"])

def execute(spec,raw):
    seed,case,stream,n,g=spec
    p=b.prior.prev
    a=b.new(b.FULL,stream)
    w,parts=(p.long_world if g=="long" else p.world)(seed,case,n)
    line=[x for x in parts for _ in range(x.count)]
    action=unpack(raw["actions"],n-b.CUT)
    events=[]
    tail=0
    with monitored() as tools:
        head,_=p.previous.warm(a,w,line,tools)
        require(pack(head)==raw["prefix"],"factual start")
        for t,(mark,(base,flag,scope,why)) in enumerate(zip(action,local(raw["meta"]),strict=True),b.CUT):
            changed=flag&3
            include=bool(changed and n-t>=WINDOWS[-1])
            if include:
                alt,v=clone(a,w)
            here=tick(a,w,line[t],tools)
            q=a._report239
            require(here==mark and q["choice"]==b.CHOICE[changed] and b.REASONS[why]==q["reason"]
                    and base==bitmask(q["rule"]),"natural reaction drift",t)
            if not include:
                tail+=int(bool(changed))
                continue
            alt.force_rule_once()
            opposite=tick(alt,v,line[t],tools)
            history=alt._report239
            require(question(history)==question(q) and history["forced"] and
                   opposite[2]==base and opposite[2]!=here[2] and (opposite[0]&7)!=(here[0]&7),
                   "different predecision alternatives or command class",t)
            counter=[opposite]
            for j in range(t+1,t+WINDOWS[-1]):
                counter.append(tick(alt,v,line[j],tools))
                require(not alt._report239["forced"],"intervention carried over")
            r=q["plans"]["reference"]
            s=q["plans"][q["choice"]]
            hurdle=q["comparisons"][q["choice"]]
            require(hurdle["permit"] and hurdle["floor"]>hurdle["margin"],"not authorized")
            events.append(dict(t=t+1,kind=q["choice"],high=q["high"],forecast=hurdle["point"],
                  floor=hurdle["floor"],raw=r["raw"]-s["raw"],reference=r["cmd"],chosen=s["cmd"],
                  mask=base,commands=pack(counter)))
        steps=sum(tools[1].get(k,0) for k in ("normal","familiar","direct"))
        require(steps==n+len(events)*WINDOWS[-1],"branch audit")
    return dict(natural=fingerprint(raw),events=events,steps=steps,censored=tail)

def task(item):
    spec,seal,lead=item
    name=WORK/(str(spec[0])+"_"+spec[1]+".jsonl.gz")
    with name.with_suffix(".guard").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        if not name.is_file():
            value=execute(spec,lead)
            save_rows(name,[dict(seal=seal,spec=spec,value=value)])
        row,=load_rows(name)
        require(row["seal"]==seal and row["spec"]==list(spec) and
                row["value"]["natural"]==fingerprint(lead),"altered parent")
    return name

def episodes(gaps):
    high=cap=run=longest=0
    for vector in gaps:
        peak=max(vector)
        high+=int(peak>=.75)
        cap+=int(peak>=1.)
        run=run+1 if peak>=.75 else 0
        longest=max(run,longest)
    return high,cap,longest

def amount(path):
    return sum((cmd>>3)&511 for cmd,f,m in path),sum((cmd&7)==6 for cmd,f,m in path)

def grade(spec,lead,record):
    seed,case,stream,n,g=spec
    require(fingerprint(lead)==record["natural"],"wrong parent")
    start,ticks,*_=(long_calendar if g=="long" else calendar)(seed,case,n)
    marks=unpack(lead["prefix"],b.CUT)+unpack(lead["actions"],n-b.CUT)
    origins=[]
    current=start
    for i,mark in enumerate(marks):
        origins.append(current)
        current=physical(current,ticks[i],i,mark[0]&7,(mark[0]>>3)&511)[0]
    origins.append(current)
    sample=Counter()
    for t,who,key,f,s,k,now,prob,h,cmd,lo,hi in lead["labels"]:
        i,at=t-1,t+h-2
        if k is None:
            sample["unspecified"]+=1
            continue
        if at>=n:
            sample["right_censored"]+=1
            continue
        role=ticks[i][2][s]==k
        later=ticks[at][2][s]==k
        ready=s not in ticks[at][3] and origins[at][2][s]<=at
        feasible=later and ready
        there=origins[at][0]==s
        hit=there and later and bool(marks[at][1]&32)
        require(not hit or feasible,"hit before availability")
        for key2,event in (("matched",role),("still",later),("feasible",feasible),("arrived",there),
                ("acquired",hit),("match_no_access",role and not feasible),
                ("feasible_unobtained",feasible and not hit),("hit_surprise",hit and not role)):
            sample[key2]+=int(event)
        sample["eligible"]+=1
        sample["role_error"]+=(role-now)**2
        sample["delivery_error"]+=(hit-prob)**2
        sample["role_score"]+=now
        sample["delivery_score"]+=prob
    windows=[]
    requested={t:(f&3,mask) for t,(mask,f,s,z) in enumerate(local(lead["meta"]),b.CUT) if f&3}
    for event in record["events"]:
        t=event["t"]-1
        cmd,name=requested.pop(t)
        a=marks[t:t+192]
        c=unpack(event["commands"],192)
        root=origins[t]
        require(t+192<=n and name==event["mask"]==c[0][2] and name!=a[0][2] and
                (a[0][0]&7)!=(c[0][0]&7) and event["kind"]==b.CHOICE[cmd] and
                event["high"]==(max(root[1])>=.75),"invalid contrast")
        for mark,expected in ((a[0],event["chosen"]),(c[0],event["reference"])):
            act=mark[0]&7
            require(act==expected or (expected==-1 and act in (4,5,6)),"wrong choice")
        actual=[state[1] for state in origins[t+1:t+193]]
        _,other,_=replay(c,root,ticks,t,marks[t-31:t])
        effects=[]
        for h in WINDOWS:
            pairs=(episodes(actual[:h])+amount(a[:h]),episodes(other[:h])+amount(c[:h]))
            differences=[x-y for x,y in zip(*pairs,strict=True)]
            effects.append(differences)
        gain=-effects[0][0]
        pts=event["forecast"]
        windows.append(dict(high=event["high"],kind=event["kind"],effects=effects,
               forecast=pts,raw=event["raw"],floor=event["floor"],
               shortfall=gain<event["floor"],err=(pts-gain)**2-gain**2,
               correction=(pts-gain)**2-(event["raw"]-gain)**2))
    require(len(requested)==record["censored"] and all(t+192>n for t in requested),
            "missing eligible case")
    return dict(seed=seed,scene=case,group=g,steps=record["steps"],tail=len(requested),
                arrivals=sample,windows=windows)

def world_average(paths,fn):
    return [fmean(fn(z) for z in events) for events in paths.values() if events]

def analyze(deck):
    results={}
    for g in GROUPS:
        rows=[d for d in deck if d["group"]==g]
        require(len(rows)==sum(s[-1]==g for s in b.specs()),"case count")
        arrive=Counter()
        all_events=[]
        for row in rows:
            arrive.update(row["arrivals"])
            all_events+=row["windows"]
        s=results[g]=dict(cases=len(rows),arrivals=arrive,steps=sum(r["steps"] for r in rows),
                tail=sum(r["tail"] for r in rows),effects={},prediction={})
        for name in STRATA:
            cells=defaultdict(list)
            for r in rows:
                cells[r["seed"]].extend(x for x in r["windows"] if name=="all" or name==x["kind"]
                                                or name=="high" and x["high"])
            samples=[y for events in cells.values() for y in events]
            z=s["effects"][name]=dict(n=len(samples),trials={})
            for j,h in enumerate(WINDOWS):
                x=world_average(cells,lambda y:y["effects"][j][0]/h)
                trial=test(x,1,FAMILY["severe"],precision=500)
                trial.update(descriptive=[fmean(vec) if vec else None for vec in
                        (world_average(cells,lambda y:y["effects"][j][k]) for k in range(1,5))])
                z["trials"][str(h)]=trial
            if name=="all":
                for metric in ("err","correction"):
                    vec=world_average(cells,lambda y:y[metric])
                    s["prediction"][metric]=test(vec,1,FAMILY["prediction"],precision=10)
                s.update(nonzero=sum(y["effects"][0][0]!=0 for y in samples),
                     floor_breaches=sum(y["shortfall"] for y in samples),
                     flipped=sum(min(v[0] for v in y["effects"])<0<max(v[0] for v in y["effects"])
                                 for y in samples))
    return results

def jobs(seal):
    deck=[s for s in b.specs() if s[-1] in GROUPS]
    if b.BUNDLE.is_file():
        for s,row in b.reports(b.check()):
            if s[-1] in GROUPS:yield s,seal,pick(s,row)
    else:
        for s,row in b.reports(b.check(),deck):
            yield s,seal,pick(s,row)

def run_all(seal,workers):
    WORK.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        for i,p in enumerate(pool.map(task,jobs(seal)),1):
            if i%32==0:print("replayed and branched",i,flush=True)
    def rows():
        for spec in b.specs():
            if spec[-1] not in GROUPS:continue
            row,=load_rows(WORK/(str(spec[0])+"_"+spec[1]+".jsonl.gz"))
            yield row
    if not ARCHIVE.is_file():save_rows(ARCHIVE,rows())

def readback(seal):
    for (s,_,lead),item in zip(jobs(seal),load_rows(ARCHIVE),strict=True):
        require(item["spec"]==list(s) and item["seal"]==seal,"unsealed fork")
        yield grade(s,lead,item["value"])

def main():
    parser=ArgumentParser()
    parser.add_argument("task",choices=("seal","pilot","run","read","score"))
    parser.add_argument("--workers",type=int,default=1)
    opt=parser.parse_args()
    if opt.task=="pilot":
        l,=load_rows(HERE/".runtime"/"dev"/"main239.gz")
        spec=l["spec"]
        lead=pick(spec,l["result"])
        rec=execute(spec,lead)
        detail=grade(spec,lead,rec)
        print(len(detail["windows"]),detail["steps"])
        return
    seal=check(opt.task=="seal")
    print(seal,flush=True)
    if opt.task=="run":run_all(seal,opt.workers)
    if opt.task=="read":
        if not ROWS.is_file():save_rows(ROWS,readback(seal))
        else:
            for a,c in zip(load_rows(ROWS),readback(seal),strict=True):
                require(a==c,"changed fork")
    if opt.task in ("read","score"):
        result=analyze(list(load_rows(ROWS)))
        verify_or_save(RESULT,dict(seal=seal,archive=digest(ARCHIVE) if ARCHIVE.is_file() else
             json.loads(RESULT.read_bytes())["archive"],worlds=digest(ROWS),groups=result))
        print([(g,r["effects"]["all"]["n"]) for g,r in result.items()])

if __name__=="__main__":main()
