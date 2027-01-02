"""Readback from actions, integer-site physics and receipt-level clocks."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import chain
from math import isclose
import json
from analysis225 import finalize
from data219 import HERE,digest,load_rows
from lab225 import require,readback
from horizon224 import unpack
from factor_verify225 import Reader,mask
from proof226 import _hits,_Clock
from calibrate221 import calendar
from duration223 import calendar as long_calendar
from check225 import measured,replay
import bench227 as b


def verify_draws(head,path,plans,data):
    """Recompute each mature outcome from actual assignments without a twin."""
    known = {}
    cuts=Counter()
    end=len(head)+len(path)
    seq=head+path
    prior=-1
    for t,scope,tag,p,y,ref,raw,forecast in data["trials"]:
        rel=t-b.CUT-1
        require(b.CUT<t<=end and t-prior>=12 and p in (.2,.8) and y in (0,1)
                and scope in ("local","group") and abs(forecast)<=1.,
                "invalid assignment",t)
        prior=t
        x=plans[rel]
        expected=(sum(bool(o[1]&16) for o in seq[t-193:t-1])+8.)/232.
        require(x["eligible"] and not x["high"]
                and expected==ref,"inconsistent assignment origin")
        if scope=="local":
            require(x["qualified"] and x["source"]=="program" and
                    x["cue"]=="different" and y==int(bool(x["released"])),
                    "wrong local outcome")
        else:
            require(x["group"]=="different" and not x["released"]
                    and y==int(x["source"]=="program")
                    and tag==("hold" if x["proposed"] else "empty"),"wrong group outcome")
        cuts[scope+"_assignments"]+=1
        for h in (12,48):
            if t+h-1>end:
                cuts[scope+"_censored_"+str(h)]+=1
                continue
            trail=seq[t-1:t-1+h]
            count=sum(bool(q[1]&16) for q in trail)
            tokens=sum((q[0]>>3)&511 for q in trail)
            paid=sum((q[0]&7)==6 for q in trail)
            gain=((h*ref-count)*12/h)*(1/p if y else -1/(1-p))
            known[(t,h)]=([scope,tag],p,bool(y),count,tokens,paid,forecast,gain)
    for t,key,h,p,y,count,tokens,paid,forecast,gain in data["finished"]:
        fact=known.pop((t,h))
        require(fact[:-1]==(key,p,y,count,tokens,paid,forecast) and
                isclose(fact[-1],gain,abs_tol=1e-11),"mature outcome drift",t,h)
        cuts[key[0]+"_mature_"+str(h)]+=1
    require(not known and len(data["finished"])==data["info"]["permission"]["mature"],
            "missing window")
    return cuts


class Clocks:
    """Independent integer reconstruction. No learned actor is imported here."""
    def __init__(self,row):
        expr=row["initial"]["expr"]
        self.timer=_Clock(tuple(expr)) if expr else None
        ex=row["initial"]["exception"]
        self.kind,self.span,self.match=ex["expr"]
        self.valid=ex["validated"]
        self.deleted=0
        self.streak={}
        self.modal={}
        self.counts=defaultdict(Counter)
        self.first={}
        self.latest=None
        self.history=[]
        self.roles=[0]*5
        self.stamps={}

    def intake(self,t,s,new):
        old,when=self.stamps.get(s,(None,0))
        bit=1<<s
        if old is not None:
            self.roles[old]&=~bit
        if self.timer:
            from proof226 import _Hit
            self.timer.update(_Hit(t,bit,old,new,when,tuple(self.roles)))
        self.roles[new]|=bit
        if old is not None and old!=new:
            previous,count=self.streak[s]
            ok={"mode":self.modal[s]==new,"first":self.first[s]==new,
                "last2":previous==new,"none":False}[self.kind]
            self.latest=(t,old,new,ok)
        self.stamps[s]=new,t
        self.first.setdefault(s,new)
        self.counts[s][new]+=1
        top=self.counts[s].most_common(2)
        self.modal[s]=top[0][0] if len(top)==1 or top[0][1]>top[1][1] else None
        if old==new:
            past,length=self.streak[s]
            self.streak[s]=(past,length+1)
        else:
            self.streak[s]=(old,1)

    def view(self,t,lens):
        hold=self.timer.mask(t)&~lens if self.timer else 0
        if not self.valid or not self.latest or not self.latest[3] or self.latest[0]+self.span<=t:
            return hold,0
        def grant(s,k):
            if self.match and k not in self.latest[1:3]:
                return False
            if self.kind=="mode":return self.modal[s]==k
            if self.kind=="first":return self.first[s]==k
            return self.streak[s][1]>=2
        return hold,hold&mask(s for s,(k,_) in self.stamps.items() if grant(s,k))


def inspect(initial,ticks,head,path,full):
    reader=Reader(initial)
    plan=list(b.plans(full,path))
    clocks=Clocks(full)
    stats=Counter()
    ever=seen=0
    used=chosen=0
    for t,(mark,tick) in enumerate(zip(chain(head,path),ticks,strict=True)):
        book,s,law=reader.versions.book,reader.state[0],tick[2]
        wrong=mask(i for i,v in book.items() if v[0]!=law[i])
        ever|=wrong
        if t>=b.CUT:
            q=plan[t-b.CUT]
            high=reader.high()
            lens=mask(reader.scope())
            q["true_peak"]=max(reader.state[1])
            require(lens==q["lens"] and high==q["high"] and not lens&q["mask"],
                    "local inference or high-state drift",t)
            legacy=mask(i for i in reader.versions.active if not lens>>i&1)
            require(q["legacy"]==legacy and not legacy&~q["baseline"],"older hold drift",t)
            time,offers=clocks.view(t,lens)
            require(q["proposed"]==(time if q["rights"]&4 else 0) and
                    q["offers"]==(offers if q["local"]&4 else 0),"proposal drift",t)
            group=q["source"]=="program"
            lift=q["released"]
            require((not lift or group and q["qualified"] and lift.bit_count()==1)
                    and bool(lift)==bool(q["local"]&8) and not lift&~q["offers"]
                    and q["before"]==(q["proposed"] if group else legacy)
                    and q["hold"]==q["before"]&~lift
                    and q["mask"]==q["hold"]|q["voted"]
                    and (q["eligible"] and not q["voted"] if group else q["mask"]==q["baseline"]),
                    "unauthorized decision",t)
            if group:
                used+=1
                chosen+=q["mask"].bit_count()
            scope=mask(reader.eligible())
            require(not (q["mask"]|q["baseline"]|q["offers"])&~scope,"inadmissible version",t)
            stats["urgent"]+=int(high)
            stats["steps"]+=1
            stats["opportunities"]+=int(q["eligible"])
            for tag,bits in (("held",q["mask"]),("baseline",q["baseline"]),
                    ("visible",scope&~q["mask"]),("exception",q["offers"]),
                    ("release",lift),("first",lift&~seen),("urgent_release",lift if high else 0),
                    ("removed",q["baseline"]&~q["mask"]),("added",q["mask"]&~q["baseline"])):
                if not bits: continue
                stats[tag]+=bits.bit_count()
                stats[tag+"_wrong"]+=(bits&wrong).bit_count()
                stats[tag+"_unchanged"]+=(bits&~ever).bit_count()
                stats[tag+"_restored"]+=(bits&ever&~wrong).bit_count()
            seen|=lift
        if mark[1]&32:
            clocks.intake(t+1,s,law[s])
            ever&=~(1<<s)
            seen&=~(1<<s)
        reader.advance(mark,tick)
    p=full["info"]["expression"]["counts"]
    require((used,chosen)==(p["used"],p["held"]),"incorrect decision mask count")
    for tag in ("held","baseline","visible","exception","release","first","urgent_release",
                "removed","added"):
        require(stats[tag]==sum(stats[tag+"_"+k] for k in ("wrong","unchanged","restored")),
                "classification totals")
    for t,*_ in full["trials"]:
        require(plan[t-1-b.CUT]["true_peak"]<.70,"unsafe randomization")
    stats.update(verify_draws(head,path,plan,full))
    return stats


def one(item):
    spec,row=item
    seed,scene,stream,n,group=spec
    arms=b.STUDY[group][-1]
    require(set(row["arms"])==set(arms),"incomplete policy set")
    initial,ticks,*_=(long_calendar if group=="long" else calendar)(seed,scene,n)
    prefix=unpack(row["prefix"],b.CUT)
    state,_,_=replay(prefix,initial,ticks)
    stats=Counter()
    for name in arms:
        obj=row["arms"][name]
        path=unpack(obj["actions"],n-b.CUT)
        measured(obj,path,prefix,b.CUT,ticks,state)
        if name==b.FULL:
            stats=inspect(initial,ticks,prefix,path,obj)
    expected=len(b.families(arms))*b.CUT+len(arms)*(n-b.CUT)
    require(sum(row["routes"].get(k,0) for k in ("normal","direct","familiar"))==expected,
            "unaccounted path")
    return group,scene,stats,expected,row["routes"]


def archive(workers):
    specs=list(b.specs())
    seal=b.check()
    totals=defaultdict(Counter)
    calls=Counter()
    decisions=0
    with ProcessPoolExecutor(workers) as pool:
        for i,(group,scene,stats,n,counts) in enumerate(pool.map(one,
                zip(specs,readback(b.NAME,seal,specs),strict=True)),1):
            totals[group].update(stats)
            totals[group+"."+scene].update(stats)
            calls.update(counts)
            decisions+=n
            if i%80==0:print(i,len(specs),"replayed",flush=True)
    require(decisions==sum(v["executed"] for v in b.size().values()),"incorrect budget")
    return dict(seal=seal,data=digest(HERE/(b.NAME+".jsonl.gz")),executed=decisions,
                verified_cases=len(specs),totals=totals,routes=calls)


def samples():
    seal=b.check()
    tasks=list(b.specs())
    steps=paths=cases=0
    for job,data in zip(tasks,readback(b.NAME,seal,tasks),strict=True):
        if job[0]==b.STUDY[job[-1]][0]:
            steps+=b.cold(job,data)
            cases+=1
            paths+=len(data["arms"])
            print(job,"cold verified",flush=True)
    return dict(lock=seal,data=digest(HERE/(b.NAME+".jsonl.gz")),cases=cases,steps=steps,paths=paths)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    p.add_argument("--workers",type=int,default=1)
    p.add_argument("--sample",action="store_true")
    p.add_argument("--dev",action="store_true")
    args=p.parse_args()
    if args.dev:
        for group in b.STUDY:
            source=HERE/".runtime"/(group+"227.jsonl.gz")
            if source.exists():
                row,=load_rows(source)
                here=one((row["spec"],row["result"]))
                print(group,here[2]["steps"],here[2]["release"],"replayed")
    elif args.sample:
        finalize("sample227.json",samples(),args.write)
    else:
        finalize("check227.json",archive(args.workers),args.write)
