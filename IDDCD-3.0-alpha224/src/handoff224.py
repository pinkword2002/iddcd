"""Post-primary, fresh-world intervention. Switch only at a common receipt boundary."""
from argparse import ArgumentParser
from base64 import b64encode,b64decode
from collections import Counter
from copy import deepcopy
from itertools import zip_longest
import json
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct
from types import MethodType
from unittest.mock import patch

from audit218 import record_calls
from audit220 import NoWorld
from calibrate221 import calendar,world
from check218 import require,physical
from data219 import HERE,digest,load_rows,save_json,save_rows,jsonline
from fork223 import step
import horizon224 as h
from horizon224_check import physics
from mind221 import Individual221
from prev212 import Habitat212
from rival222 import Teacher222
from scenarios221 import SITE
from signals221 import cached
from stats223 import integer_pair

SEED,N,BOOT=32480000,96,32480971
SCENES=("pair","cycle","split","relay")
ARMS=("adaptive","plain","guarded","always")
COMPS=(("guarded","adaptive"),("guarded","plain"),("always","adaptive"),("always","guarded"))
CUT,LEN=1024,1216
LOCK=HERE/"handoff224_lock.json"
DATA=HERE/"handoff224.jsonl.gz"
OUT=HERE/"handoff224.json"
DIR=HERE/".runtime"/"handoff224"
WORD=Struct("<I")


def check(freeze=False):
    files=("handoff224.py","handoff224_plan.md","rival222.py","mind221.py","mind220.py",
           "check218.py","stats223.py","calibrate221.py","horizon224_check.py")
    cfg=dict(standard=h.check(224),files={x:digest(HERE/x) for x in files},start=SEED,n=N,boot=BOOT)
    if freeze and not LOCK.exists():
        save_json(LOCK,cfg)
    require(cfg==json.loads(LOCK.read_bytes()),"changed matched-history intervention")
    return digest(LOCK)


def specs():
    rng=Random("224/matched-receipts")
    for j in range(N):
        yield SEED+j,SCENES[j%4],rng.getrandbits(64)


def alternative(a,o,d):
    """Disable downstream votes, keep the existing local lens and neighbour repair."""
    t,book=a.t,a.wm.service
    g=a.network222
    require(t>=CUT and g.disabled and g.block is None and a.teacher222 is None,
            "non-quiescent intervention")
    lens=a.planning_view()
    # No graph decisions in this comparison arm.
    g.prepare(t,book,lens,d,t+1)
    hide=()
    if a.branch=="always" or (a.branch=="guarded" and max(d)<.75):
        timed=a.rule.mask(t,book)
        hide=tuple(s for s in book if s in timed and s not in lens)
    a._before222=None
    a._report222=dict(start=t+1,decisions=(),mask=hide)
    a._book224=book
    if hide:
        a.wm.service=book.copy()
        for s in hide:
            a.wm.service[s]=(None,*book[s][1:])
    try:
        action=Individual221._navigate(a,o,d)
        require(a._lens221==lens and g.opened is None,"interference with existing local inference")
        return action
    finally:
        a.wm.service=book
        a._book224=None


def walk(a,w,line,calls,tally,m,rule):
    entries,lenses=[],bytearray()
    if m in ("guarded","always"):
        a.rule=rule
    if m in ("plain","guarded","always"):
        a.network222.disabled=True
        a.branch=m
        a._navigate=MethodType(alternative,a)
    while a.t<(CUT if m=="prefix" else CUT+LEN):
        site=w.public.site
        last=a.wm.service.get(site)
        old=last[0] if last else None
        log=step(a,w,line[a.t],calls,tally)
        entries.append(log)
        lenses.extend(WORD.pack(sum(1<<SITE[s] for s,v in a._report221["lens"])))
        if rule is not None and log[1]&32:
            rule.observe(a.t,site,old,a.wm.service[site][0])
        if m!="prefix":
            require(a.teacher222 is None and not a.network222.examples,"demonstration persisted")
    return [h.pack(entries),b64encode(lenses).decode("ascii")]


def run(spec):
    seed,scene,stream=spec
    tally=Counter()
    with cached(),record_calls() as calls,patch.object(Habitat212,"__getattribute__",NoWorld.read):
        act=h.make(224,stream)
        world0,parts=world(seed,scene,CUT+LEN)
        NoWorld.test(world0)
        line=[p for p in parts for _ in range(p.count)]
        outside=Teacher222()
        prior=walk(act,world0,line,calls,tally,"prefix",outside)
        require(act.t==CUT and act.teacher222 is None and not act.network222.examples and
                act.network222.block is None and not act.network222.delayed and not act.pending,
                "bad handoff boundary")
        paths={}
        for m in ARMS:
            agent,env=deepcopy((act,world0),{id(act.port.bank):act.port.bank})
            require(agent is not act and agent.network222 is not act.network222,"unisolated arms")
            rule=deepcopy(outside) if m in ("guarded","always") else None
            paths[m]=walk(agent,env,line,calls,tally,m,rule)
    return dict(spec=list(spec),prefix=prior,arms=paths,routes=dict(tally))


class Book:
    """Separate role expiry reconstruction from actual public intakes only."""
    def __init__(self):
        self.last={}
        self.alarms={}

    def observe(self,clock,site,kind):
        before,stamp=self.last.get(site,(None,-1))
        if before==kind:
            start,end=self.alarms.get(kind,(0,0))
            if stamp<start and clock<end:
                self.alarms[kind]=(start,min(end,clock+6))
        elif before is not None:
            for role in (kind,before):
                left,right=self.alarms.get(role,(0,0))
                if not (clock<right and stamp<left):
                    left=clock
                self.alarms[role]=(left,clock+24)
        self.last[site]=(kind,clock)

    def targets(self,t):
        return sum(1<<s for s,(k,stamp) in self.last.items()
                  if k in self.alarms and t<self.alarms[k][1] and stamp<self.alarms[k][0])


def verify_log(raw,start,initial,ticks,history,book,m):
    size=LEN if start else CUT
    log=h.unpack(raw[0],size)
    scopes=[x for x, in WORD.iter_unpack(b64decode(raw[1],validate=True))]
    require(len(scopes)==len(log)==size,"missing local scope")
    states,_=physics(log,initial,ticks,start,history[-31:])
    S=C=uses=stops=unique=0
    burden=[]
    for j,((entry,flag,mask),lens) in enumerate(zip(log,scopes,strict=True)):
        time=start+j
        state=states[j]
        require(0<=lens<(1<<20) and not mask&lens,"overrode the protected local view")
        if m!="adaptive":
            proposed=book.targets(time)&~lens
            blocked=m=="guarded" and max(state[1])>=.75
            stops+=int(blocked and bool(proposed))
            applied=0 if m in ("prefix","plain") or blocked else proposed
            require(applied==mask,"teacher mask",m,time,mask,applied)
        uses+=bool(mask)
        unique+=mask.bit_count()
        if flag&32:
            amounts=physical(state,ticks[time],time,entry&7,(entry>>3)&511)[6]
            book.observe(time+1,state[0],amounts.index(max(amounts)))
        gaps=states[j+1][1]
        S+=max(gaps)>=.75
        C+=max(gaps)>=1.
        burden.append(fmean(gaps))
    return log,states[-1],dict(S=S,C=C,D=fmean(burden),uses=uses,stops=stops,records=unique)


def inspect(spec,row):
    require(tuple(row["spec"])==spec and set(row["arms"])==set(ARMS),"world or intervention")
    require(sum(row["routes"].get(x,0) for x in ("normal","direct","familiar"))==CUT+LEN*4,
            "missing route")
    seed,scene,_=spec
    initial,ticks,*_=calendar(seed,scene,CUT+LEN)
    book=Book()
    past,state,_=verify_log(row["prefix"],0,initial,ticks,[],book,"prefix")
    detail,logs={},{}
    for m in ARMS:
        log,_,detail[m]=verify_log(row["arms"][m],CUT,state,ticks,past,deepcopy(book),m)
        logs[m]=log
    moved={a+"-"+b:sum(x[0]&7!=y[0]&7 for x,y in zip(logs[a],logs[b],strict=True))
           for a,b in COMPS}
    return dict(seed=seed,scene=scene,metrics=detail,different=moved)


def summary(rows):
    require(len(rows)==N and all(x["scene"]==SCENES[i%4] for i,x in enumerate(rows)),
            "imbalanced handoffs")
    rng=Random(BOOT)
    samples=[bytes(k+4*rng.randrange(24) for k in range(4) for j in range(24)) for i in range(50000)]
    metrics={}
    for arm in ARMS:
        raw=[row["metrics"][arm] for row in rows]
        metrics[arm]={k:sum(x[k] for x in raw)/(N*LEN) for k in ("S","C")}
        metrics[arm]["D"]=fmean(x["D"] for x in raw)
        metrics[arm].update({k:sum(x[k] for x in raw) for k in ("uses","stops","records")})
    effects={}
    for a,b in COMPS:
        name=a+"-"+b
        diffs=[x["metrics"][a]["S"]-x["metrics"][b]["S"] for x in rows]
        cmds=[r["different"][name] for r in rows]
        effects[name]=dict(integer_pair(diffs,LEN,samples,len(COMPS)),changes=sum(cmds),
                           unchanged=sum(x==0 for x in cmds))
    return dict(rates=metrics,tests=effects,supported=all(effects["guarded-"+x]["passed"]
                 for x in ("adaptive","plain")),steps=N*(CUT+4*LEN),worlds=N)


def verify(path):
    lock=check()
    result=[]
    for spec,record in zip_longest(specs(),load_rows(path)):
        require(spec and record and record["lock"]==lock,"missing or surplus world")
        result.append(inspect(spec,record))
    return dict(archive=digest(path),lock=lock,by_world=result,**summary(result))


def execute(path,directory):
    lock=check()
    directory.mkdir(exist_ok=True,parents=True)
    parts=[]
    for i,spec in enumerate(specs(),1):
        item=directory/(lock[:12]+"-"+str(spec[0])+".gz")
        if not item.exists():
            save_rows(item,[dict(run(spec),lock=lock)])
        row,=load_rows(item)
        require(row["lock"]==lock and tuple(row["spec"])==spec,"resume condition")
        parts.append(item)
        if i%8==0:
            print(i,N,flush=True)
    require(check()==lock,"source changed")
    save_rows(path,(next(load_rows(f)) for f in parts))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("task",choices=("freeze","run","check","replay"))
    p.add_argument("--source",type=Path,default=DATA)
    p.add_argument("--folder",type=Path,default=DIR)
    p.add_argument("--out",type=Path,default=OUT)
    args=p.parse_args()
    if args.task=="freeze":
        print(check(True))
    elif args.task=="replay":
        x=next(specs())
        require(dict(run(x),lock=check())==next(load_rows(args.source)),"failed rerun")
        print(x,"matched")
    else:
        if args.task=="run":
            require(not args.source.exists() and not args.out.exists(),"use new files")
            execute(args.source,args.folder)
        report=verify(args.source)
        if args.task=="run":
            save_json(args.out,report)
        else:
            require(json.loads(args.out.read_bytes())==report,"changed results")
        print(jsonline({k:v for k,v in report.items() if k!="by_world"}))
