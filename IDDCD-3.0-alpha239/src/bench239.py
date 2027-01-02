"""Paired closed-loop study. The simulator is never an argument of the decision."""
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
from argparse import ArgumentParser
from base64 import b64encode,b64decode
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
from random import Random
from struct import Struct
from time import monotonic
import fcntl,json
import bench227 as prior
from kernel239 import FILES,study_id
from mind239 import Individual239
from choice228 import options,MODES
from lab225 import bind,contract,monitored,tick,require,clone,bitmask,counts,shard,SITE
from horizon224 import pack,unpack
from data219 import HERE,jsonline,save_rows,load_rows,digest,save_json

FULL="adaptive239"
CUT=1024
CASES=prior.CASES
BASE=("adaptive225","adaptive226","adaptive227","rule227","noupdate227","mute227",
      "anchor","timer","witness")
CONTROLS=(*BASE,"local","plain")
PARTS=("rule227","scope239",*("alpha"+str(x) for x in range(228,234)),
    "static239","naive239","shrink239","unbounded239","noemergency239",
    "nofilter239","flat239","nobudget239","single239","nolocal239","nogroup239")
ENDURE=("rule227","scope239","static239","noemergency239","flat239","nobudget239","single239","nolocal239")
GROUPS={"main":(33910000,224,2240,CASES,(FULL,*CONTROLS)),
        "long":(33911000,112,11200,CASES,(FULL,*CONTROLS)),
        "pulse":(33912000,256,3600,("pulses",),(FULL,*BASE)),
        "guard":(33913000,64,3600,("stable","single12","wide48"),(FULL,*BASE)),
        "parts":(33914000,128,2240,CASES,(FULL,*PARTS)),
        "endure":(33915000,48,11200,CASES,(FULL,*ENDURE))}
LONG=("long","endure")
CODE=Struct("<IBBB")
CHOICE=("reference","group","local")
REASONS=("reference","prior_gate","same_or_unavailable","identical","budget","no_preview",
         "no_contrast","limited","fallback","narrow")
PROGRAM="e1b6ce9757f187c80bf288a1201b5235fc2e388139587eb41e60929dadd5b01d"
WORK=HERE/".runtime"/"paired239"
BUNDLE=HERE/"trials239.jsonl.gz"
NAME="trials239"

def specs():
    for group,(start,count,length,cases,arms) in GROUPS.items():
        r=Random("IDDCD/239/whole/"+group)
        for i in range(count):
            stream=r.getrandbits(64)
            for case in ((cases[i%len(cases)],) if group in LONG else cases):
                yield start+i,case,stream,length,group

def family(m):
    if m in MODES:
        return FULL if options(m)["filter"] else "nofilter239"
    return prior.prefix(m)

def families(arms):
    return tuple(dict.fromkeys(map(family,arms)))

def size():
    total={}
    for group,(_,n,length,cases,arms) in GROUPS.items():
        z=n if group in LONG else n*len(cases)
        total[group]=dict(worlds=n,cases=z,arms=len(arms),prefixes=len(families(arms)),
            paths=z*len(arms),executed=z*(CUT*len(families(arms))+(length-CUT)*len(arms)),
            logical=z*len(arms)*length,scored=z*len(arms)*(length-CUT))
    return total

def check(freeze=False):
    require(study_id()==PROGRAM,"subject drift")
    files=(*FILES,"core239.json","road239.md","teach231_lock.json","teach231.json",
           "bench239.py","plan239.md","check239.py","stats239.py","bench225.py",
           "bench226.py","bench227.py","check225.py","check227.py","proof226.py",
           "factor_verify225.py","duration223.py","audit227_exact.py","exact227.py",
           "mass227.py","rival222.py","rival225.py","rival226.py","rival227.py",
           "test239.py","evidence227.py","lease227.py","gain227.py","mind227.py",
           "kernel227.py","mind226.py","kernel226.py","kernel225.py","mind225.py")
    settings=dict(study=PROGRAM,arms=GROUPS,size=size(),cut=CUT,code=CODE.format,
                  choices=CHOICE,reasons=REASONS)
    return bind(NAME,contract(files,settings),freeze)

def new(m,stream):
    if m in MODES:
        return Individual239(714,mode=m,stream=stream,teacher_steps=CUT)
    return prior.actor(m,stream)

def branch(m,history):
    if m not in MODES:
        return prior.from_prefix(m,history)
    a,w,_=history[family(m)]
    x,v=clone(a,w)
    x.configure239(m)
    return x,v

def observe(a,mark):
    q=a._report239
    r=a._report227
    require(q["actual"]==a._report222["mask"] and not q["forced"] and
            len(a.cal229.jobs)<=2 and len(a.cells232.leaves)<=24 and
            len(a.return231.events)<=20 and len(a.cal229.cells)<=16 and
            (not a.settings239["budget"] or a.cost233.peak<=24) and
            a.dialogue236.stats["asked"]==0,"state/charge")
    expect=tuple(s for s in r["proposed"] if not r["qualified"] or s not in r["offers"])
    require(set(q["rule"])==set(expect if r["eligible"] else r["baseline"]),"unfair reference")
    if q["choice"]=="reference":
        require(set(q["actual"])==set(q["rule"]),"missed baseline")
    else:
        require(set(q["actual"])!=set(q["rule"]),"fictitious adjustment")
        if q["choice"]=="local":
            require(set(q["rule"])<set(q["actual"])<=set(r["proposed"]),"increased authority")
        if a.mode239!="scope239":
            require(q["comparisons"][q["choice"]]["permit"] and q["verified_command"],
                    "wrong planning class")
    if q["scheduled"]:
        f=q["plans"][q["choice"]]
        require(q["verified_command"] and a.cal229.started==a.t-1,"timing")
        return (a.t,CHOICE.index(q["choice"]),f["key"],f["forecasts"],SITE[f["site"]],
            f["role"],f["current"],f["supply"],f["eta"],f["cmd"],f["lo"],f["hi"])

def follow(m,a,w,line,tools):
    subject=m in MODES
    rich=m==FULL
    records,gaps=[],[]
    if rich:
        extra,legacy,meta,labels=bytearray(),bytearray(),bytearray(),[]
        initial=a.network222.program.report()
    for part in line[CUT:]:
        mark=tick(a,w,part,tools)
        records.append(mark)
        gaps.append(w.gaps)
        if subject:
            prior.permissions(a,mark)
            label=observe(a,mark)
            if rich:
                q=a._report239
                flag=CHOICE.index(q["choice"])+4*int(q["scheduled"])+8*int(bool(q.get("comparisons")))
                flag+=16*int(q.get("verified_command",False))
                legacy.extend(prior.prev.wire(a))
                extra.extend(prior.details(a))
                meta.extend(CODE.pack(bitmask(q["rule"]),flag,q.get("scope",255),REASONS.index(q["reason"])))
                if label is not None:labels.append(label)
    prior.prev.allclear(a)
    row=dict(actions=pack(records),metrics=prior.prev.metrics(records,gaps))
    if subject:
        report=a.report239()
        c=report["counters"]
        require(c["steps"]==len(records) and (m=="scope239" or c["changed"]==c["effective"]),
                "decision totals")
        row["agent"]=report
    if rich:
        row.update(initial=initial,info=a.report227(),detail=b64encode(legacy).decode(),
            more=b64encode(extra).decode(),meta=b64encode(meta).decode(),labels=labels)
    if len(line)==11200:
        row["segments"]=[counts(gaps[max(0,i*2240-CUT):(i+1)*2240-CUT]) for i in range(5)]
    return row

def run(spec,share=True):
    seed,case,stream,n,group=spec
    arms=GROUPS[group][-1]
    factory=prior.prev.long_world if group in LONG else prior.prev.world
    with monitored() as tools:
        rows,history={},{}
        first=events=None
        for m in families(arms) if share else arms:
            a=new(m,stream)
            w,parts=factory(seed,case,n)
            line=[part for part in parts for _ in range(part.count)]
            require(len(line)==n,"calendar")
            path,paid=prior.prev.previous.warm(a,w,line,tools)
            prior.prev.allclear(a)
            if first is None:first,events=path,paid
            require(first==path and events==paid,"warm-up mismatch",m)
            if share:history[m]=a,w,paid
            else:rows[m]=follow(m,a,w,line,tools)
        if share:
            for m in arms:
                a,w=branch(m,history)
                rows[m]=follow(m,a,w,line,tools)
        expected=(len(history)*CUT+len(arms)*(n-CUT)) if share else len(arms)*n
        require(sum(tools[1].get(k,0) for k in ("normal","familiar","direct"))==expected,
                "missing three-layer or six-field check")
        if case=="stable":
            require(len({x["actions"] for x in rows.values()})==1,"stable mismatch")
        if group=="parts":
            require(rows["single239"]["actions"]==rows["alpha233"]["actions"],"inactive port changed path")
        return dict(prefix=pack(first),arms=rows,routes=dict(tools[1]))

def cold(spec,original):
    rerun=run(spec,False)
    require(original["prefix"]==rerun["prefix"] and jsonline(original["arms"])==jsonline(rerun["arms"]),
            "warm-start shortcut changed an outcome",spec)
    return spec[3]*len(original["arms"])

def path(spec):
    return WORK/("_".join(map(str,spec[:2]))+".jsonl.gz")

def job(pair):
    spec,seal=pair
    target=path(spec)
    with target.with_suffix(".guard").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        shard((NAME,WORK,seal,spec,run))
    return spec[:2]

def reports(seal,deck=None):
    if BUNDLE.is_file() and deck is None:
        source=load_rows(BUNDLE)
    else:
        def from_parts():
            for spec in specs() if deck is None else deck:
                row,=load_rows(path(spec))
                yield row
        source=from_parts()
    for spec,raw in zip(specs() if deck is None else deck,source,strict=True):
        require(raw["seal"]==seal and raw["spec"]==list(spec),"changed archive",spec)
        yield spec,raw["result"]

def main():
    parser=ArgumentParser()
    parser.add_argument("task",choices=("design","check","pilot","run","bundle","cold"))
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--groups",nargs="+",choices=GROUPS,default=list(GROUPS))
    args=parser.parse_args()
    if args.task=="pilot":
        from check239 import one
        for i,g in enumerate(args.groups):
            _,_,length,cases,_=GROUPS[g]
            spec=(33890801+i,cases[0],713+i,length,g)
            x=run(spec)
            print(g,one((spec,json.loads(jsonline(x))))[0],len(jsonline(x)),flush=True)
        return
    seal=check(args.task=="design")
    if args.task in ("check","design"):
        print(seal,size())
        return
    if args.task=="run":
        WORK.mkdir(parents=True,exist_ok=True)
        start=monotonic()
        jobs=[(s,seal) for s in specs() if s[-1] in args.groups]
        pool=ProcessPoolExecutor(args.workers)
        pending=[pool.submit(job,pair) for pair in jobs]
        try:
            for i,f in enumerate(as_completed(pending),1):
                loc=f.result()
                if i<=4 or i%8==0 or i==len(pending):
                    print(i,len(pending),loc,"elapsed",round(monotonic()-start,1),flush=True)
        finally:
            pool.shutdown(wait=True,cancel_futures=True)
        return
    if args.task=="bundle":
        if not BUNDLE.is_file():
            save_rows(BUNDLE,(dict(spec=s,result=r,seal=seal) for s,r in reports(seal,list(specs()))))
        print(digest(BUNDLE),sum(1 for _ in reports(seal)))
        return
    log={}
    for spec,row in reports(seal):
        group=spec[-1]
        if group not in log:
            log[group]=dict(spec=spec,steps=cold(spec,row))
            print("cold",spec,flush=True)
    require(set(log)==set(GROUPS),"cold coverage")
    out=HERE/"cold239.json"
    value=dict(seal=seal,groups=log)
    if not out.exists():save_json(out,value)
    require(jsonline(value)==jsonline(json.loads(out.read_bytes())),"cold results changed")

if __name__=="__main__":main()
