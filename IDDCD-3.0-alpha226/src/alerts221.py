"""Does a parallel set of warnings transfer to the full, fixed controller?"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

import bench221 as bench
from audit_check221 import SCENES
from calibrate221 import calendar,world
from check218 import require
from data219 import HERE,digest,jsonline,load_rows,save_rows,save_json
from mind221 import Individual221
from physical221 import replay,decode
from scenarios221 import signature
from stats220 import paired,resamples
from warning220 import H

LOCK=HERE/"alerts_lock221.json"
FIRST,N,DRAW,B=32175000,64,32175902,100_000
STUDIES=dict(relation=SCENES,wide48=("wide48",),single12=("single12",),stable=("stable",))
TAGS=("adaptive221","recent","concurrent","local")
COMPARISONS=("recent","adaptive221","local")


def eligible(t,book,view,marks):
    """Only stale, uncovered records. Receipt times in the book are zero-based."""
    newest=max(marks)
    if newest<0 or t>=newest+H:
        return (),()
    recent,earlier=[],[]
    for s,(j,_,last,_) in book.items():
        if s in view:
            continue
        v=marks[j]
        if last+1<v and t<v+H:
            (recent if v==newest else earlier).append(s)
    return tuple(recent),tuple(earlier)


class Supplement(Individual221):
    """Track exactly the same clocks in the two probes. Vary only their use."""
    def __init__(self,stream,concurrent):
        super().__init__(714,mode="adaptive221",stream=stream)
        self.marks=[-1]*5
        self.concurrent=concurrent
        self.extra=dict(alerts=0,active=0,earlier=0,hidden=0,first_extra=0,first_hidden=0)

    def receive(self,r):
        before=self.wm.service.get(r.site)
        super().receive(r)
        if before is not None and any(r.intake):
            now=self.wm.service[r.site][0]
            if before[0]!=now:
                self.marks[before[0]]=self.marks[now]=self.t
                self.extra["alerts"]+=1

    def _navigate(self,o,d):
        if max(self.marks)<0 or self.t>=max(self.marks)+H:
            return super()._navigate(o,d)
        book=self.wm.service
        original=self.planning_view()
        recent,other=eligible(self.t,book,original,self.marks)
        z=self.extra
        if other:
            z["first_extra"]=z["first_extra"] or self.t+1
            z["earlier"]+=len(other)
        hidden=recent+other if self.concurrent else recent
        if not hidden:
            return super()._navigate(o,d)
        z["active"]+=1
        z["first_hidden"]=z["first_hidden"] or self.t+1
        z["hidden"]+=len(hidden)
        view=book.copy()
        for site in hidden:
            require(site not in original and book[site][2]+1<self.t,"covered or new record")
            view[site]=(None,*book[site][1:])
        self.wm.service=view
        try:
            choice=super()._navigate(o,d)
            require(self._lens221==original,"changed original eligibility")
            return choice
        finally:
            self.wm.service=book


def specs():
    rng=Random("221/parallel warnings")
    for k in range(FIRST,FIRST+N):
        stream=rng.getrandbits(64)
        for group,scenes in STUDIES.items():
            for scene in scenes:
                yield k,stream,scene,2240 if group=="relation" else 3600


def identity():
    return dict(main=bench.frozen(),files={n:digest(HERE/n) for n in
        ("alerts_plan221.md","alerts221.py","attribution221.json","attribution_lock221.json",
         "calibrate221.py","calibrate_lock221.json","audit221.py","audit_check221.py",
         "warning220.py","physical221.py","stats220.py")})


def verify(row,spec,version,physical):
    k,stream,scene,n=spec
    require((row["seed"],row["stream"],row["scene"],row["steps"],row["build"])==(*spec,version)
            and set(row["arms"])==set(TAGS),"unmatched scenario")
    arms=row["arms"]
    if physical:
        init,events,opened,h=calendar(k,scene,n)
        require(h==row["calendar"],"calendar")
        codes={m:replay(m,arms[m],init,events,opened) for m in TAGS}
    else:
        codes={m:decode(arms[m]["actions"],n) for m in TAGS}
    base=arms["adaptive221"]
    prefix=3*(base["first"] or n)
    require(len({v[:prefix] for v in codes.values()})==1,"early divergence")
    if scene=="stable":
        require(not base["first"] and len(set(codes.values()))==1,"negative control")
    begin=[]
    for m in ("recent","concurrent"):
        a=arms[m]["supplement"]
        require(0<=a["active"]<=a["hidden"]<=20*n and a["active"]<=n and
                bool(a["earlier"])==bool(a["first_extra"]) and
                bool(a["hidden"])==bool(a["first_hidden"]) and
                (m=="recent" or a["hidden"]>=a["earlier"]) and
                a["alerts"]==arms[m]["progress"]["changes"],"supplement accounting")
        i=3*(a["first_hidden"]-1 if a["first_hidden"] else n)
        require(codes[m][:i]==codes["adaptive221"][:i],"change before supplement")
        begin.append(a["first_extra"])
    require(begin[0]==begin[1],"first distinct opportunity")
    i=3*(begin[0]-1 if begin[0] else n)
    require(codes["recent"][:i]==codes["concurrent"][:i],"premature overlap effect")
    return row


def run(spec,version):
    k,stream,scene,n=spec
    initial,parts=world(k,scene,n)
    arms={}
    with patch.object(bench,"setup",world):
        for m in TAGS:
            if m in ("recent","concurrent"):
                person=Supplement(stream,m=="concurrent")
                with patch.object(bench,"agent",return_value=person):
                    item=bench.trajectory(k,scene,stream,n,"adaptive221")
                item["supplement"]=person.extra
            else:
                item=bench.trajectory(k,scene,stream,n,m)
            arms[m]=item
    return verify(dict(seed=k,stream=stream,scene=scene,steps=n,calendar=signature(parts),
                       arms=arms,build=version),spec,version,True)


def worker(job):
    home,spec,version=job
    path=home/f"{spec[0]}-{spec[2]}.jsonl.gz"
    if not path.exists():
        save_rows(path,[run(spec,version)])
    row,=load_rows(path)
    verify(row,spec,version,False)
    return digest(path)


def summarize(path,version,physical):
    data={}
    total=0
    for spec,row in zip(specs(),load_rows(path),strict=True):
        verify(row,spec,version,physical)
        data.setdefault(spec[2],[]).append(row["arms"])
        total+=len(TAGS)*spec[-1]
    require(total==5058560,"scope")
    groups={}
    for g,scenes in STUDIES.items():
        rows=list(zip(*(data[k] for k in scenes),strict=True))
        require(len(rows)==N,"pairing")
        arm={}
        for name in TAGS:
            arm[name]={x:fmean(r[name][x] for line in rows for r in line)
                       for x in ("S","D","C","L","Y","fees","cross","role_checks")}
            if name in ("recent","concurrent"):
                arm[name]["supplement"]={x:sum(r[name]["supplement"][x] for line in rows for r in line)
                                         for x in ("alerts","active","hidden","earlier")}
        effects={}
        if g!="stable":
            for control in COMPARISONS:
                effects[control]={}
                for metric in ("S","D"):
                    key="high" if metric=="S" else "D"
                    scale=(2240 if g=="relation" else 3600) if metric=="S" else 1
                    x=[fmean(r["concurrent"][key]-r[control][key] for r in line)/scale for line in rows]
                    effects[control][metric]=paired(x,resamples(N,DRAW,B),18,strict=True)
        groups[g]=dict(arms=arm,difference=effects)
    return dict(groups=groups,n=N,actions=total,source=digest(path),build=version,draw=DRAW,resamples=B)


def main():
    p=ArgumentParser()
    q=p.add_mutually_exclusive_group()
    for name in ("demo","freeze","check","physical","sample"):
        q.add_argument("--"+name,action="store_true")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--scratch",type=Path,default=HERE/".runtime"/"alerts")
    p.add_argument("--jobs",type=int,default=1)
    o=p.parse_args()
    if o.demo:
        for s,n in (("cycle",2240),("wide48",3600),("single12",3600),("stable",3600)):
            r=run((32100088,953911,s,n),"dev")
            print(s,r["arms"]["concurrent"]["supplement"],flush=True)
        return
    if o.freeze:
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,identity())
        print(digest(LOCK))
        return
    require(json.loads(LOCK.read_bytes())==identity(),"changed source")
    version=digest(LOCK)
    raw=o.out/"alerts221.jsonl.gz"
    result=o.out/"alerts221.json"
    if o.sample:
        spec=next(t for t in specs() if t[2]=="cycle")
        row=next(r for r in load_rows(raw) if (r["seed"],r["scene"])==(spec[0],spec[2]))
        require(jsonline(row)==jsonline(run(spec,version)),"different sample")
        print(spec,"matched")
        return
    if not (o.check or o.physical):
        o.scratch.mkdir(exist_ok=True,parents=True)
        todo=list(specs())
        with ProcessPoolExecutor(max_workers=o.jobs) as pool:
            for i,h in enumerate(pool.map(worker,[(o.scratch,t,version) for t in todo]),1):
                if i==1 or i%8==0:
                    print(i,len(todo),h[:8],flush=True)
        def ordered():
            for t in todo:
                row,=load_rows(o.scratch/f"{t[0]}-{t[2]}.jsonl.gz")
                yield verify(row,t,version,False)
        save_rows(raw,ordered())
    report=summarize(raw,version,o.physical)
    if o.check or o.physical:
        require(report==json.loads(result.read_bytes()),"changed comparison")
    else:
        save_json(result,report)
    print(report["actions"],digest(result),flush=True)


if __name__=="__main__":
    main()
