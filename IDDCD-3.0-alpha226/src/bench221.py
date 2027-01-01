"""Paired continuous trajectories for Alpha 221. CPU-only and resumable by seed/scene.

One subject at a time, with no regime name, schedule, trial length, alternative
reward or environmental seed in the policy. Eligibility, fees and physical
outcomes can be checked from compact action records by physical221.py.
"""
from argparse import ArgumentParser
from base64 import b64encode,b64decode
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import Struct
from unittest.mock import patch
import json
import zlib

from audit220 import NoWorld
from audit217 import Mute12
from bench217 import static_checks
from check218 import require
from confirm220 import Confirm
from data219 import HERE,save_rows,load_rows,digest,save_json,jsonline
from kernel221 import study_id
from mind215 import Individual215
from mind220 import Individual220
from mind221 import Individual221,MODES
from prev212 import Habitat212
from rival221 import Rival221
from scenarios221 import FACTOR,CASES,MIXED,SCENES,SITE,setup,enter,advance,signature
from warning220 import WarningProbe

OWN="adaptive221"
OUTSIDE=("adaptive220","local","confirm","rival221","mute12","unprotected220","repair220","shadow")
INSIDE=("independent221","fixedscope221","fixedtime221","nolearn221","undamped221",
        "passive221","nocross221","early221","later221","noassist221","blank221")
MATRIX=(OWN,)+OUTSIDE+INSIDE
RETENTION=(OWN,)+OUTSIDE+("independent221","undamped221","passive221","nocross221")
LONG=(OWN,"adaptive220","local","confirm","rival221","passive221","undamped221")
# start, count, steps, cases, policies
STUDY={"matrix":(32110000,128,10_000,CASES,MATRIX),
       "retention":(32120000,128,10_000,SCENES,RETENTION),
       "sustained":(32130000,32,100_000,MIXED,LONG)}
MARK=Struct("<HB")
DIG=Struct("<HBB10d")
COMPONENTS=("D","S","L","Y","C")


def agent(arm,stream):
    if arm in MODES:
        return Individual221(714,mode=arm,stream=stream)
    if arm=="local":
        return WarningProbe("local",stream)
    if arm=="confirm":
        return Confirm("confirm",stream)
    if arm=="mute12":
        return Mute12(714)
    if arm=="shadow":
        return Individual215(714,"shadow")
    if arm=="rival221":
        return Rival221(714,stream=stream)
    return Individual220(714,mode=arm,stream=stream)


def tasks(name):
    start,n,steps,cases,arms=STUDY[name]
    r=Random("IDDCD/221/allocations/"+name)
    result=[]
    for k in range(start,start+n):
        stream=r.getrandbits(64)
        for case in cases:
            result.append((k,case,stream,steps,arms))
    return result


def packet(code):
    raw=zlib.decompress(b64decode(code,validate=True))
    if len(raw)%MARK.size:
        raise ValueError("incomplete tick")
    return MARK.iter_unpack(raw)


def frozen():
    f=HERE/"frozen221.json"
    info=json.loads(f.read_bytes())
    for path,h in info["files"].items():
        require(digest(HERE/path)==h,"file changed after freeze",path)
    require(study_id()==info["study"],"build mismatch")
    return digest(f)


class Totals:
    def __init__(self,total):
        self.total=total
        self.single=[0]*5
        self.high_needs=[0]*5
        self.need=[0.]*5
        self.high=self.longest=self.streak=self.peak=self.cap=0
        self.gap=self.fees=self.extra=0.
        self.blocks=[[0.,0,0,0] for _ in range(10)]
        self.opened=0
        self.windows=self.delay=0
        self.here=self.rest=0.
        self.ticks=0
        self.wait=False
        self.need_id=-1
        self.hits=self.moves=self.meters=self.tokens=self.reads=self.cross=0

    def add(self,n,cmd,tokens,reads,check,r,opening):
        self.moves+=cmd in (1,2,3)
        self.hits+=any(r.intake)
        self.meters+=cmd==6
        self.fees+=r.expense[0]
        self.tokens+=tokens
        self.reads+=reads
        self.cross+=check
        g=r.gaps
        greatest=max(g)
        high=greatest>=.75
        self.cap+=greatest==1.
        self.extra+=max(0.,greatest-.75)
        self.high+=high
        loss=sum(g)/5.
        self.gap+=loss
        self.streak=self.streak+1 if high else 0
        self.longest=max(self.longest,self.streak)
        for j,x in enumerate(g):
            self.need[j]+=x
            if x>=.75:
                self.high_needs[j]+=1
                self.single[j]+=1
                if self.single[j]>self.peak:
                    self.peak=self.single[j]
            else:
                self.single[j]=0
        b=self.blocks[(n-1)*10//self.total]
        b[0]+=loss
        b[1]+=int(high)
        b[2]+=int(greatest==1.)
        b[3]+=1
        if opening is not None:
            self.opened=n
            self.windows+=1
            self.need_id=opening[0]
            self.wait=True
        if self.opened and n-self.opened<32:
            self.ticks+=1
            self.here+=g[self.need_id]
            self.rest+=(sum(g)-g[self.need_id])/4.
            if any(r.intake) and r.intake[self.need_id]:
                self.wait=False
            self.delay+=self.wait
        return high

    def result(self):
        t=self.total
        require(self.ticks==32*self.windows and sum(x[-1] for x in self.blocks)==t,
                "incomplete observation windows")
        rows=[(d/n,h/n,c/n) for d,h,c,n in self.blocks]
        return dict(D=self.gap/t,S=self.high/t,L=self.longest,Y=self.peak,C=self.cap/t,
                 high=self.high,cap=self.cap,excess=self.extra/t,
                 D0=rows[0][0],D9=rows[-1][0],S0=rows[0][1],S9=rows[-1][1],
                 trend=rows[-1][1]-rows[0][1],blocks=rows,windows=self.windows,
                 T=self.delay/self.windows if self.windows else None,
                 U=self.here/self.ticks if self.ticks else None,
                 N=self.rest/self.ticks if self.ticks else None,
                 need=[q/t for q in self.need],need_high=self.high_needs,
                 moves=self.moves,hits=self.hits,paid=self.meters,tokens=self.tokens,
                 fees=self.fees,reads=self.reads,cross=self.cross)


def trajectory(seed,case,stream,steps,arm):
    a=agent(arm,stream)
    w,parts=setup(seed,case,steps)
    stats=Totals(steps)
    fresh=arm in MODES
    has_gate=arm not in ("mute12","shadow")
    draw=Random("IDDCD217/benefit/"+str(stream))
    since=-6
    history=deque(maxlen=32)
    peak=[0,0,0]
    facts={}
    first=0
    role_offers=started=0
    codes=bytearray()
    track=sha256()
    rootset=sha256()
    correct=wrong=held_out=missed=expired=preserved=0
    ctags=0
    with patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for part in parts:
            enter(w,part)
            for j in range(part.count):
                o,g,n=w.public,w.gaps,w.t+1
                old,asked=a.provisional,a.queries215
                book=a.wm.service
                cmd=NoWorld.call(a.decide,o,g)
                static_checks(a,a.last,cmd,o,old)
                reads=a.queries215-asked
                z=a._view["offer"] if has_gate else None
                sig=0
                if z is not None:
                    k=z["kind"]
                    require(z["start"]==n and k in ('cross','recall') and .1<=z["p"]<=.9
                            and z["chosen"]==(draw.random()<z["p"]), "unearned action",arm,n)
                    sig=1+int(k=="cross")+2*int(z["chosen"])
                    if k=='cross':
                        require(n-since>=6,"overlapping evidence assignment",arm,n)
                        since=n
                launch=sig==4
                role=fresh and a._report221['probe'] is not None
                if role:
                    require(sig in (2,4) and z["ctx"][1]=="role","unassigned role check")
                    role_offers+=1
                    started+=launch
                if has_gate:
                    require(reads==int(sig==3) and launch==a._view["started"]
                            and (not launch or cmd in (1,2,3)),"ledger mismatch",arm,n)
                require(a.wm.service is book and a.t==n-1 and
                        0<=reads<=7 and (arm=="shadow" or (len(a.refs)<=4 and reads<=1)),
                        "active ledger not restored or budget problem",arm,n)
                tokens=a.last["tokens"]
                require(type(tokens) is int and 0<=tokens<=256,"cost")
                history.append((cmd==6,reads,launch))
                for h,limit in enumerate((2,224 if arm=="shadow" else 10,4)):
                    peak[h]=max(peak[h],sum(row[h] for row in history))
                    require(peak[h]<=limit,"overspending",arm,n,h)
                if fresh:
                    require(a._report221['start']==n,"noncausal forecast time")
                    src=a._report221['source']
                    if src:
                        require(first and first<n and src['begin']<n and
                                all(x[1][0]<n for x in src['receipts']),
                                "leakage or unearned role hypothesis",n)
                        rootset.update(repr((n,src['begin'],src['receipts'])).encode())
                    # Truth below is exclusively for retrospective evaluation.
                    for site,entry in a._lens221.items():
                        actual,alt,_,visible,_=entry
                        require(book[site][0]==actual and site in facts,"invented station")
                        truth=w.law[site][0]
                        if visible!=actual:
                            held_out+=1
                            expired+=int(truth==actual)
                            if visible is not None:
                                correct+=int(truth==visible)
                                wrong+=int(truth!=visible)
                        else:
                            missed+=int(truth!=actual)
                            preserved+=int(truth==actual)
                    ctags+=bool(src)
                r=advance(w,cmd,tokens,part)
                NoWorld.call(a.receive,r)
                if any(r.intake):
                    label=r.intake.index(max(r.intake))
                    if not first and o.site in facts and facts[o.site][0]!=label:
                        first=n
                    facts[o.site]=(label,n-1)
                item=book.get(o.site)
                require(a.t==n and a.wm.service is book and len(book)==len(facts) and
                        (None if not item else (item[0],item[2]))==facts.get(o.site),
                        "service ledger changed without a real receipt",arm,n)
                high=stats.add(n,cmd,tokens,reads,launch,r,part.opening if not j else None)
                flags=sig|(int(role)<<3)|(int(high)<<4)|(int(any(r.intake))<<5)
                mark=cmd+(tokens<<3)+(reads<<12)+(int(launch)<<15)
                codes.extend(MARK.pack(mark,flags))
                track.update(DIG.pack(mark,flags,SITE[o.site],*r.gaps,*r.intake))
    require(w.t==a.t==steps and
            (not has_gate or draw.getstate()==a.benefit.coins.getstate()),"clock or allocation")
    if fresh:
        require(a.counts221['offers']==role_offers and a.counts221['started']==started and
                ctags==a.counts221['attentive'] and held_out==a.counts221['revised'] and
                held_out-correct-wrong==a.counts221['unknown'],"misclassified interventions")
    values=stats.result()
    return dict(**values,first=first,peak=peak,role_offers=role_offers,role_checks=started,
             evidence=dict(revoked=held_out,false_revoked=expired,correct=correct,wrong=wrong,
                           missed=missed,preserved=preserved,sources=rootset.hexdigest()) if fresh else None,
             progress=a.progress221() if fresh else None,
             physical=track.hexdigest(),actions=b64encode(zlib.compress(bytes(codes),4)).decode())


def simulate(spec):
    k,case,stream,steps,arms=spec
    rows={}
    for m in arms:
        rows[m]=trajectory(k,case,stream,steps,m)
    if "adaptive220" in rows:
        ref=rows['adaptive220']
        length=(ref["first"] or steps)*3
        opening=zlib.decompress(b64decode(ref["actions"]))[:length]
        for m in arms:
            if m in MODES and m not in ('nocross221','noassist221') or m in ('local','confirm','rival221'):
                require(zlib.decompress(b64decode(rows[m]["actions"]))[:length]==opening,
                        "policy changed before first contradiction",m,k,case)
    clock=None if case in SCENES else signature(setup(k,case,steps)[1])
    return dict(seed=k,case=case,stream=stream,steps=steps,arms=rows,calendar=clock)


def read_shard(path,lock,spec):
    rows=load_rows(path)
    item=next(rows)
    require(item['build']==lock and tuple(item[k] for k in ('seed','case','stream','steps'))==spec[:4]
            and set(item['arms'])==set(spec[4]) and next(rows,None) is None,"invalid shard",path)
    return item


def worker(job):
    spec,lock,folder=job
    path=folder/f"{spec[0]}-{spec[1]}.jsonl.gz"
    if not path.exists():
        data=simulate(spec)
        save_rows(path,[dict(data,build=lock)])
    return digest(path),len(read_shard(path,lock,spec)['arms'])


def run(name,out,workers):
    lock=frozen()
    jobs=tasks(name)
    folder=out/(name+"-seeds")
    folder.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,(h,c) in enumerate(pool.map(worker,[(spec,lock,folder) for spec in jobs]),1):
            if not i%5 or i in (1,len(jobs)):
                print(name,i,len(jobs),h[:8],c,flush=True)
    f=out/(name+"221.jsonl.gz")
    save_rows(f,(read_shard(folder/f"{k}-{s}.jsonl.gz",lock,(k,s,st,n,arms))
                    for k,s,st,n,arms in jobs))
    print(name,'complete',digest(f),flush=True)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("stage",choices=(*STUDY,"smoke"))
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--out",type=Path,default=HERE/".runtime"/"study")
    a=p.parse_args()
    if a.stage=="smoke":
        for scene in ("wide48","patch"):
            r=simulate((32100054,scene,3456,3600,('adaptive220',OWN,'shadow','mute12','local','confirm','rival221')))
            print(scene,[(m,round(v['S'],4)) for m,v in r['arms'].items()],flush=True)
    else:
        run(a.stage,a.out,a.jobs)

