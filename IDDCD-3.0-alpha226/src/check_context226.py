"""Cold replays, integer calendars and independent time-node rights after entry."""
from argparse import ArgumentParser
from collections import Counter
import json

from analysis225 import finalize
from calendar226 import numeric
from calibrate221 import calendar
from check218 import physical
from check225 import measured, replay
from check_duration226 import Reconstruction
from data219 import HERE, digest, jsonline
from horizon224 import unpack
from lab225 import require,readback
import proof226 as pr
import bench226 as b
import context226 as k


def calendar_of(seed,style,delta):
    initial,series,*_ = numeric(seed)
    ticks = series[:k.N]
    if style=="dense":
        first,prior,*_ = calendar(seed,"relay",2240)
        require(first==initial,"start")
        ticks[:k.CUT] = prior[:k.CUT]
    if delta:
        for t in range(k.CUT,k.N):
            g,buttons,labels,*rest = ticks[t]
            ticks[t] = (g,buttons,tuple((v+delta)%5 for v in labels),*rest)
    return initial,ticks


def events(root,steps,ticks,start=0,log=None):
    known = {}
    hits = []
    for t,(raw,mark,mask) in enumerate(steps,start):
        s = root[0]
        if log is not None:
            require(log[t-start]["high"]==(max(root[1])>=.75),"urgency")
        if mark&32:
            value = ticks[t][2][s]
            hits.append((t+1,s,known.get(s),value))
            known[s]=value
        root,_,high,hit,*_ = physical(root,ticks[t],t,raw&7,(raw>>3)&511)
        require(mark>>4==high+2*hit,"post-action flags")
    return hits


def observe_after(name,initial,entry,plans,receipts,final):
    active = None
    if initial["live"] and name!="reset":
        active = (2,0,24,6) if name=="fixed" else tuple(initial["expr"])
    cap = 23 if name=="mute" else 31
    pr._compare(entry,dict(expr=active,live=False,checked=0,correct=0,labels=0,positive=0,
                          confirm=0,sealed=True,rights=int(active is not None),cap=cap,
                          grants=0,revoked=0,confidence=.5,train=0.,valid=0.),"fresh")
    support = pr._Evidence()
    clock = pr._Clock(active) if active else None
    old = {}
    report = Counter(visible=0)
    last = -1000
    known = 0
    attempts = {t[0]:t for t in receipts}
    paid = {q.t:q for q in pr._hits(receipts,k.N)}
    book = Reconstruction()
    for i,plan in enumerate(plans,k.CUT+1):
        t = i-1
        proposal = rights = 0
        lens = plan["lens"]
        require(not lens & ~known,"unobserved local exclusion")
        if clock:
            rights = 17
            if t-last<64:
                rights |= 6
                proposal = clock.mask(t)&~lens
                if name!="mute" and support.live and (not plan["high"] or support.confidence>=.5):
                    rights |= 8
        horizon = sum(bit for bit,(_,end,_) in old.items() if end>t)&~lens
        pr._check_plan(plan,i,known,horizon,proposal,rights,"adaptive226",report)
        book.permissions(t,plan)
        book.at(i,attempts.get(i))
        if i in paid:
            event = paid[i]
            known |= event.bit
            if clock:
                support.observe(clock,event,True)
            pr._quarantine(old,event)
            if event.old is not None and event.old!=event.new:
                last=i
    pr._compare(final["program"],dict(expr=active,live=support.live,checked=support.checked,
                  correct=support.correct,labels=0,cap=cap,grants=support.grants,revoked=support.revoked,
                  confidence=support.confidence,counts={"used":report["right_count"]}),"relearned")
    require(final["release"]==report,"release totals")


def inspect(spec,row):
    seed,style,key,delta = spec
    prefix = unpack(row["prefix"],k.CUT)
    initial,ticks = calendar_of(seed,style,0)
    origin,_,_ = replay(prefix,initial,ticks)
    paid = events(initial,prefix,ticks)
    tape = {q.t:q for q in pr._hits(paid,k.CUT)}
    clock,_,evidence,program,_,_ = pr._training(tape,k.CUT,"adaptive226",key)
    program.update(live=evidence.live,grants=evidence.grants,revoked=evidence.revoked,
                   checked=evidence.checked,correct=evidence.correct,
                   rights=int(clock is not None),confidence=evidence.confidence)
    pr._compare(row["origin"],program,"cut")
    require(set(row["futures"])==set(k.FUTURES),"futures")
    records={}
    for key in k.FUTURES:
        group = row["futures"][key]
        require(set(group)==set(k.ARMS),"membership")
        _,ticks = calendar_of(seed,style,delta if key=="rotate" else 0)
        require(group["reset"]["actions"]==group["mute"]["actions"],"mute path")
        if not evidence.live or clock.rule==(2,0,24,6):
            require(group["carry"]["actions"]==group["fixed"]["actions"],"fixed equivalence")
        if not evidence.live:
            require(group["reset"]["actions"]==group["carry"]["actions"],"unearned influence")
        records[key]={}
        witness = None
        for name in k.ARMS:
            cls = group[name]
            path = unpack(cls["actions"],k.POST)
            gaps = measured(cls,path,prefix,k.CUT,ticks,origin)
            plans = list(b.plans(cls,path))
            if name=="continuous":
                history = events(initial,prefix+path,ticks)
                pr.verify(history,plans,steps=k.N,final=cls["new"],teacher=cls["teacher"])
                require(cls["start"]==row["origin"],"unannounced change")
            else:
                require(not any(cls["teacher"].values()),"teacher signal after reset")
                receipts = events(origin,path,ticks,k.CUT,plans)
                observe_after(name,program,cls["start"],plans,receipts,cls["new"])
            first = next((i for i,p in enumerate(plans,1) if p["rights"]&8),None)
            if name=="reset":
                witness = path
            if name in ("carry","mute","fixed"):
                end = first-1 if first else k.POST
                require(witness[:end]==path[:end],"influence before authority")
            n=sum(max(v)>=.75 for v in gaps)
            summary=cls["new"]["program"]
            records[key][name]=dict(n=n, authority=bool(first), first=first,
                                    granted=summary["grants"]>0, withdrawn=summary["revoked"]>0,
                                    recovered=summary["grants"]>1)
        require(not records[key]["mute"]["authority"],"mute control")
    return records


def sample(jobs,data):
    count=0
    for spec,record in zip(jobs,data,strict=True):
        if count<4:
            require(jsonline(k.simulate(spec,False))==jsonline(record),"replication",spec)
            count+=1
    return dict(lock=k.check(),archive=digest(HERE/(k.NAME+".jsonl.gz")),
                worlds=count,executed=count*k.N*len(k.ARMS)*len(k.FUTURES))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--dev",action="store_true")
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    if args.dev:
        for spec in k.pilot():
            source = HERE/".runtime"/f"context{spec[0]}.json"
            if source.exists():
                q,a = json.loads(source.read_bytes())
                print(q[0],inspect(q,a)["same"]["carry"],flush=True)
    else:
        jobs=list(k.specs())
        finalize("sample_context226.json",sample(jobs,readback(k.NAME,k.check(),jobs)),args.write)
