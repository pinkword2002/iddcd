"""Same initial subject and history. Vary extent and persistence independently."""
from collections import Counter, namedtuple
from hashlib import sha256
from statistics import fmean
from unittest.mock import patch

from audit218 import clone
from audit220 import NoWorld
from bench217 import static_checks
from check218 import require
from data219 import jsonline
from extra221 import N,contrast,execute,mean,rate
from mind221 import Individual221
from prev212 import Habitat212
from scenarios221 import CASES,FACTOR,SITE,setup,enter,advance

TAG="opening"
H=(12,24,32,96)
METRICS=("D","S","focus","others","expense","T")
MODES=("adaptive221","nochange221")
Tick=namedtuple("Tick","mark gaps intake")
WIDTH=96


def step(w,a,part,observe=None):
    enter(w,part)
    o,d=w.public,w.gaps
    previous=a.wm.service.get(o.site)
    count=a.queries215
    trial=a.provisional
    cmd=NoWorld.call(a.decide,o,d)
    static_checks(a,a.last,cmd,o,trial)
    reads=a.queries215-count
    mark=(SITE[o.site],cmd,a.last["tokens"],reads,int(a._view["started"]),
          SITE.get(a.destination,-1))
    require(reads in (0,1) and len(a.refs)<=4 and a.t==w.t,"action cost")
    if observe is not None:
        observe(a,part)
    r=advance(w,cmd,mark[2],part)
    mismatch=bool(previous and any(r.intake) and previous[0]!=r.intake.index(max(r.intake)))
    NoWorld.call(a.receive,r)
    return Tick(mark,r.gaps,r.intake),mismatch


def switches(seed):
    """Evaluation-only windows. The subject and the RNGs come from the stable parent."""
    order={}
    calendars={}
    for scene in CASES:
        _,parts=setup(seed,scene,N)
        sequence=[]
        at={}
        for part in parts:
            if part.opening:
                at[len(sequence)]=part.opening
            sequence.extend([part]*part.count)
        if order:
            require(order==at,"unbalanced pair")
        order=at
        calendars[scene]=sequence
    require(len(order)==20,"wrong opportunities")
    return order,calendars


class Scorer:
    def __init__(self,original):
        self.original=original
        self.last=original
        self.counts=Counter()
        self.wait={}
        self.j=0

    def __call__(self,a,part):
        # Evaluation after deciding and before receiving. No values returned.
        current=part.law
        ledger=a.wm.service
        for s,(code,_) in self.original.items():
            back=current[s][0]==code
            old=ledger.get(s)
            last=old[0] if old else None
            plan=a._lens221[s][3] if s in a._lens221 else last
            known=last==code
            if self.last[s][0]!=code and back:
                self.counts['restored']+=1
                if known:
                    self.counts['true_in_book']+=1
                    if plan!=code:
                        self.counts['still_denied']+=1
                        self.wait[s]=self.j
                elif last is not None:
                    self.counts["observed_alternative"]+=1
                else:
                    self.counts["unknown"]+=1
            if s in self.wait:
                if not back:
                    self.finish_site(s,False)
                elif known and plan==code:
                    self.finish_site(s,True)
            if last is not None and plan!=last:
                self.counts["revised"]+=1
                self.counts["false"]+=current[s][0]==last
                self.counts["wrong_assertion"]+=plan is not None and current[s][0]!=plan
                self.counts["assertion"]+=plan is not None
        self.last=current
        self.j+=1

    def finish_site(self,site,restored):
        elapsed=self.j-self.wait.pop(site)
        require(elapsed>0,"invalid delay")
        self.counts["delay"]+=elapsed
        self.counts["released" if restored else "censored"]+=1

    def outcome(self):
        for site in list(self.wait):
            self.finish_site(site,False)
        c=self.counts
        require(c["restored"]==c["true_in_book"]+c["observed_alternative"]+c["unknown"]
            and c["still_denied"]==c["released"]+c["censored"],"restoration denominator")
        return dict(c)


def measures(path,focus):
    values=[]
    for n in H:
        short=path[:n]
        loss=fmean(sum(s.gaps)/5. for s in short)
        u=fmean(s.gaps[focus] for s in short)
        delay=next((i for i,s in enumerate(short) if s.intake[focus]),n)
        fees=sum(.0013*(s.mark[1] in (1,2,3))+.003*(s.mark[1] in (4,5))+
                 .009*(s.mark[1]==6)+.000012*s.mark[2] for s in short)
        values.append([loss,sum(max(s.gaps)>=.75 for s in short)/n,u,(5*loss-u)/4,fees,delay])
    return values


def run_pair(source,world,periods,focus):
    require(source.t==world.t and source.field221.changes==0,"prior change leaked in")
    left=[]
    hits=[]
    base=world.law
    count=Scorer(base)
    for mode in MODES:
        a,w,_=clone(source,world,None)
        a.arm=mode
        original=w.t
        path=[]
        first=0
        for i,part in enumerate(periods):
            q,hit=step(w,a,part,count if mode==MODES[0] else None)
            path.append(q)
            if hit and not first:
                first=i+1
        require(len(path)==WIDTH and source.t==world.t==original and a.t==w.t==original+WIDTH,
                "chronology")
        left.append(path)
        hits.append(first)
    x,y=left
    n=hits[0] or WIDTH
    require(hits[0]==hits[1] and x[:n]==y[:n],"candidate changed an action without evidence")
    when="none"
    if hits[0]:
        from prev212 import SITES212
        here=SITES212[x[n-1].mark[0]]
        when="swapped" if periods[n-1].law[here][0]!=base[here][0] else "returned"
    different=next((j+1 for j,(a,b) in enumerate(zip(x,y)) if a.mark[1]!=b.mark[1]),0)
    new_goal=sum(a.mark[-1]!=b.mark[-1] for a,b in zip(x,y))
    return dict(first=hits[0],observed_phase=when,changed=different,targets=new_goal,
                counts=count.outcome(),pair=[measures(p,focus) for p in left],
                digest=sha256(jsonline(left).encode()).hexdigest()),left


def run(seed,stream,*,limit=20):
    order,calendar=switches(seed)
    w,_=setup(seed,"stable",N)
    a=Individual221(714,stream=stream)
    records=[]
    reference=[]
    steps=0
    with patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for i,period in enumerate(calendar["stable"]):
            if i in order and len(records)<limit:
                cases={}
                heads={}
                u,v=order[i]
                for s in CASES:
                    cases[s],paths=run_pair(a,w,calendar[s][i:i+WIDTH],u)
                    heads[s]=[p[:12] for p in paths]
                    if s=="stable":
                        require(paths[0]==paths[1] and not cases[s]["first"],"negative control")
                        reference=paths[0].copy()[::-1]
                    steps+=2*WIDTH
                for name in ("single","near","split","wide"):
                    require(heads[name+"12"]==heads[name+"48"],"foresight leak",name)
                require(heads["near12"]==heads["near96"] and heads["wide12"]==heads["pulses"],
                        "calendar leak")
                records.append(dict(t=i+1,focus=u,other=v,cases=cases))
            tick,signal=step(w,a,period)
            require(not signal and (not reference or reference.pop()==tick),"parent diverged",i)
            steps+=1
            if len(records)==limit<20 and not reference:
                break
    require(len(records)==limit and not reference,"incomplete forward branches")
    return dict(actions=steps,windows=records)


def summary(records,name):
    groups=[[row["cases"][name] for row in r["windows"]] for r in records]
    entries=[row for block in groups for row in block]
    out={}
    for h,width in enumerate(H):
        data={}
        for j,k in enumerate(METRICS):
            def avg(z):
                return fmean(row["pair"][z][h][j] for row in entries)
            if k=="S":
                x=[sum(round(e["pair"][0][h][j]*width)-round(e["pair"][1][h][j]*width)
                      for e in v) for v in groups]
                divisor=20*width
                comp=contrast(TAG,x,44)
                comp["mean"]/=divisor
                comp["interval"]=[p/divisor for p in comp["interval"]]
            elif k=="D":
                x=[fmean(e["pair"][0][h][j]-e["pair"][1][h][j] for e in v) for v in groups]
                comp=contrast(TAG,x,44)
            else:
                comp=dict(mean=avg(0)-avg(1))
            data[k]=dict(on=avg(0),off=avg(1),difference=comp)
        out[str(width)]=data
    totals=Counter()
    for e in entries:
        totals.update(e["counts"])
    received=[s["first"] for s in entries if s["first"]]
    difference=[s["changed"] for s in entries if s["changed"]]
    return dict(events=len(entries),observed=len(received),first_when_detected=mean(received),
              first_phase=dict(Counter(row["observed_phase"] for row in entries)),
              discovery_wait=mean(row["first"]-1 if row["first"] else 96 for row in entries),
              divergence=len(difference),first_when_diverged=mean(difference),
              target_changes=sum(e["targets"] for e in entries),
              exposure=out,station_counts=dict(totals),
              false_fraction=rate(totals["false"],totals["revised"]),
              restricted_delay=rate(totals["delay"],totals["still_denied"]))


def aggregate(records):
    require(all(len(q["windows"])==20 for q in records),"incomplete subjects")
    return dict(parent=N*len(records),cloned=WIDTH*20*len(CASES)*2*len(records),
                calendars={s:summary(records,s) for s in CASES})


def demo():
    row=run(32100080,912345,limit=2)
    print(row["actions"],[(k,v["first"],v["changed"]) for k,v in row["windows"][0]["cases"].items()])

if __name__=="__main__":
    execute(TAG,run,aggregate,demo)

