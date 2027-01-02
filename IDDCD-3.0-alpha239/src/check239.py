"""Rebuild all physical consequences and receipts from action codes, independently."""
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import chain
from math import isclose,isfinite
import json

from calibrate221 import calendar
from duration223 import calendar as long_calendar
from factor_verify225 import Reader,mask
from check225 import replay,measured
from check227 import Clocks
from lab225 import require
from horizon224 import unpack
from data219 import HERE,digest,save_json,jsonline,load_rows
import bench239 as b

def bound(x,lo=0.,hi=12.):
    return min(hi,max(lo,x))

def score_fields(path,actor,ticks):
    """Rebuild the grade clock with a different update loop. No fabricated
    grades for the censored tail. Flag mask-to-command-class changes.
    """
    labels=actor["labels"]
    stats=Counter()
    stamps={}
    totals=[0.]*4
    graded=0
    last=-100
    queued=[]
    all_started={}
    counts=actor["agent"]["calibration"]
    for entry in labels:
        t,idx,features,f,site,k,now,supply,eta,command,lo,hi=entry
        key=tuple(features)
        require(t-last>=6 and b.CUT<t<=len(ticks) and 0<=idx<=2 and
                len(f)==4 and len(key)==4 and all(type(x)==bool for x in key)
                and all(0<=x<=12 and isfinite(x) for x in f) and 0<=lo<=f[3]+1e-10 and
                f[3]<=hi+1e-10 and hi<=12 and 0<=site<20 and 1<=eta<=12,
                "bad factual window")
        last=t
        while queued and queued[0][0]+12<=t:
            prev,cell,values,y=queued.pop(0)
            n,s,g=stamps.get(cell,(0.,0.,0.))
            errors=[(j-y)**2 for j in values]
            stamps[cell]=(.946*n+1,.946*s+bound(y-values[0],-4.,4.),
                    .946*g+bound(errors[0]-errors[2],-4.,4.))
        u,v,z=stamps.get(key,(0.,0.,0.))
        full=bound(f[0]+v/u) if u else f[0]
        shrink=bound(f[0]+bound(v/(u+12),-1.2,1.2))
        selected=shrink if u>=3.5 and z>.035*u else f[0]
        require(f[1:]==[full,shrink,selected],"residual look-ahead or wrong selector",t)
        actual=path[t-b.CUT-1][0]&7
        require(command==actual or command==-1 and actual in (4,5,6),"wrong projected class")
        stats["enrolled"]+=1
        stats["meter_at_local"]+=int(actual==6)
        stats["adaptive_active"]+=int(f[0]!=f[3])
        all_started[t]=idx
        if t+11>len(ticks):
            stats["censored"]+=1
        else:
            grades=sum(int(bool(code&16)) for _,code,_ in path[t-b.CUT-1:t-b.CUT+11])
            queued.append((t,key,f,grades))
            for i,x in enumerate(f):totals[i]+=(x-grades)**2
            graded+=1
    require(counts["started"]==len(labels) and counts["graded"]==graded and
            counts["pending"]==len(labels)-graded and counts["applied"]==stats["adaptive_active"]
            and all(isclose(x,y,abs_tol=1e-9) for x,y in zip(totals,counts["sse"],strict=True)),
            "prequential scores")
    stats["graded"]=graded
    return all_started,stats

def inspect(initial,ticks,head,path,row):
    reader=Reader(initial)
    plan=iter(b.prior.plans(row,path))
    extra=b.CODE.iter_unpack(b64decode(row["meta"],validate=True))
    clocks=Clocks(row)
    tags,stats=score_fields(path,row,ticks)
    consumed=used=0
    # Independent receipt timestamps for the clause discovered offline.
    returned={}
    cutoff=0
    first_eligible=-1
    for t,(mark,tick) in enumerate(zip(chain(head,path),ticks,strict=True)):
        s=reader.state[0]
        law=tick[2]
        if t>=b.CUT:
            v=next(plan)
            rule,flag,roles,reason=next(extra)
            actual=v["mask"]
            high=reader.high()
            lens=mask(reader.scope())
            require(flag<32 and reason<len(b.REASONS) and (flag&3)<3 and
                    high==v["high"] and lens==v["lens"] and not lens&(rule|actual),
                    "lens/high")
            legacy=mask(i for i in reader.versions.active if not lens>>i&1)
            timing,allows=clocks.view(t,lens)
            require(v["legacy"]==legacy and legacy&~v["baseline"]==0 and
                    v["proposed"]==(timing if v["rights"]&4 else 0) and
                    v["offers"]==(allows if v["local"]&4 else 0),"proposal drift",t)
            served=v["source"]=="program"
            lift=v["released"]
            expected=(v["proposed"]&~v["offers"] if v["qualified"] else v["proposed"])
            if not v["eligible"]:expected=v["baseline"]
            possible=mask(reader.eligible())
            require(rule==expected and
                    not (actual|rule|v["offers"]|v["baseline"])&~possible and
                    (not lift or served and v["qualified"] and not lift&~v["offers"])
                    and bool(lift)==bool(v["local"]&8)
                    and v["before"]==(v["proposed"] if served else legacy)
                    and v["hold"]==v["before"]&~lift and actual==v["hold"]|v["voted"]
                    and (v["eligible"] and not v["voted"] if served else actual==v["baseline"]),
                    "unaccounted vote",t)
            if roles!=255:
                recent=[(x,y) for u,x,y in returned.values() if u>cutoff and t-u<12]
                k=31 if len({y for _,y in recent})>=2 else mask({x for pair in recent for x in pair})
                require(roles==k,"derived context drift",t,k,roles)
                stats["scopes"]+=1
            require((roles!=255)==v["eligible"],"scope requested before eligibility")
            who=flag&3
            tag=b.CHOICE[who]
            moved=actual!=rule
            require(moved==bool(who) and (not moved or flag&8 and flag&16) and
                    (not who or tag=="group" and not served or
                     tag=="local" and served and not rule&~actual) and
                    (not flag&4 or flag&8 and flag&16) and
                    tags.get(t+1,-1)==(who if flag&4 else -1),"bad decision",t)
            stats[tag]+=1
            stats["steps"]+=1
            stats["comparisons"]+=int(bool(flag&8))
            stats["urgent_changed"]+=int(moved and high)
            stats["local_entries"]+=(actual^rule).bit_count() if who==2 else 0
            stats["batch_local"]+=int(who==2 and (actual^rule).bit_count()>1)
            stats["pressure"]+=int(high)
            if served:
                consumed+=actual.bit_count()
                used+=1
            if flag&8:
                if first_eligible<0 or t-first_eligible>=6:
                    require(flag&4,"omitted eligible prequential opportunity")
                    first_eligible=t
                else:
                    require(not flag&4,"overlapping window entry")
            if moved:
                for name,bits in (("covered",actual&~rule),("displayed",rule&~actual)):
                    stats[name]+=bits.bit_count()
                    stats[name+"_wrong"]+=sum(1 for i,(r,*_) in reader.versions.book.items()
                                                 if bits>>i&1 and law[i]!=r)
        if mark[1]&32:
            new=law[s]
            old=clocks.stamps.get(s,(None,None))[0]
            if old is not None and old!=new:
                if clocks.modal[s]==new:returned[s]=(t+1,old,new)
                else:cutoff=t+1
            clocks.intake(t+1,s,new)
        reader.advance(mark,tick)
    require(next(plan,None) is None and next(extra,None) is None,"extra frames")
    d=row["info"]["expression"]["counts"]
    z=row["agent"]["counters"]
    require((used,consumed)==(d["used"],d["held"]) and stats["steps"]==z["steps"] and
            stats["local"]==z["local"] and stats["group"]==z["group"] and
            stats["comparisons"]==z["roles_checked"] and stats["urgent_changed"]==z["high_changed"],
            "route accounting")
    return stats

def one(job):
    spec,row=job
    seed,case,_,n,group=spec
    arms=b.GROUPS[group][-1]
    require(set(arms)==set(row["arms"]),"incomplete comparison")
    root,ticks,*_=(long_calendar if group in b.LONG else calendar)(seed,case,n)
    pre=unpack(row["prefix"],b.CUT)
    state,_,_=replay(pre,root,ticks)
    for m in arms:
        item=row["arms"][m]
        path=unpack(item["actions"],n-b.CUT)
        measured(item,path,pre,b.CUT,ticks,state)
        if m==b.FULL:stats=inspect(root,ticks,pre,path,item)
    paid=len(b.families(arms))*b.CUT+len(arms)*(n-b.CUT)
    total=sum(row["routes"].get(key,0) for key in ("normal","familiar","direct"))
    require(paid==total,"three-layer reads")
    return group,paid,stats,row["routes"]

def main():
    p=ArgumentParser()
    p.add_argument("--pilot",nargs="+")
    p.add_argument("--workers",type=int,default=1)
    opt=p.parse_args()
    if opt.pilot:
        for group in opt.pilot:
            data,=load_rows(HERE/".runtime"/"dev"/(group+"239.gz"))
            print(group,one((data["spec"],data["result"]))[:3],flush=True)
        return
    seal=b.check()
    totals=defaultdict(Counter)
    routes=Counter()
    execution=cases=0
    with ProcessPoolExecutor(opt.workers) as pool:
        for g,n,d,r in pool.map(one,b.reports(seal)):
            totals[g].update(d);routes.update(r);execution+=n;cases+=1
            if cases%80==0:print(cases,"replayed",flush=True)
    require(execution==sum(s["executed"] for s in b.size().values()) and
            cases==sum(s["cases"] for s in b.size().values()),"incomplete cohort")
    result=dict(seal=seal,archive=digest(b.BUNDLE),cases=cases,steps=execution,
                routes=dict(routes),verified={k:dict(v) for k,v in totals.items()})
    path=HERE/"checked239.json"
    if not path.exists():save_json(path,result)
    require(jsonline(result)==jsonline(json.loads(path.read_bytes())),"readback drift")
    print("checked",cases,execution)
if __name__=="__main__":main()
