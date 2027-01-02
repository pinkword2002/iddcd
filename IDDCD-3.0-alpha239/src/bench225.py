"""Matched history and from-start policy evaluation in independent simulated worlds."""
from argparse import ArgumentParser
from collections import Counter
from random import Random
from statistics import fmean
from struct import Struct
from base64 import b64encode

from calibrate221 import world
from duration223 import world as long_world
from data219 import HERE,load_rows,jsonline
from horizon224 import pack
from kernel225 import study_id,FILES
from lab225 import bind,contract,collect,clone,monitored,counts,tick,receipt,require,bitmask
from mind225 import Individual225
from mind224 import Individual224
from rival225 import attach

FULL,BASE,NATIVE = "adaptive225","adaptive224","native225"
ABLATIONS = ("nohold225","release225","quieted225","allhigh225","no192_225","norisk225","sham225")
DIRECT = ("local","timer","plain")
CASES = ("pair","cycle","split","relay")
STUDY = {
    "main":(32520000,128,2240,CASES,(FULL,BASE,NATIVE,*DIRECT,*ABLATIONS)),
    "guard":(32521000,40,3600,("stable","single12","wide48"),(FULL,BASE,"timer","nohold225")),
    "long":(32522000,40,11200,CASES,(FULL,BASE,"timer","local","nohold225","no192_225"))}
CUT = 1024
NAME = "trials225"
REPS = 50000
DRAW = 32529890
LEDGER = Struct("<III")


def specs():
    r = Random("225/main-study/paired-streams")
    rows = []
    for name,(first,n,t,cases,arms) in STUDY.items():
        for i in range(n):
            stream = r.getrandbits(64)
            use = (cases[i%4],) if name=="long" else cases
            for case in use:
                rows.append((first+i,case,stream,t,name))
    return rows


def size():
    out={}
    for name,(first,n,t,cases,arms) in STUDY.items():
        rows=n*(1 if name=="long" else len(cases))
        heads=len(warmups(arms))
        out[name] = dict(worlds=n,rows=rows,trajectories=rows*len(arms),
                         logical=rows*t*len(arms),executed=rows*(heads*CUT+len(arms)*(t-CUT)))
    return out


def check(freeze=False):
    source=(*FILES,"bench225.py","rival225.py","rival222.py","duration223.py","plan225.md",
            "policy225.md","core225.sha256")
    design=dict(study=study_id(),sets=STUDY,cut=CUT,draw=DRAW,reps=REPS,totals=size())
    return bind(NAME,contract(source,design),freeze)


def warmups(arms):
    return tuple(m for m in (BASE,FULL,NATIVE,"sham225") if m in arms)


def source(m):
    return BASE if m in DIRECT else m if m in (BASE,NATIVE,"sham225") else FULL


def init(m,s):
    return (Individual224 if m==BASE else Individual225)(714,mode=m,stream=s,teacher_steps=CUT)


def warm(a,w,line,tools):
    history,events=[],[]
    for part in line[:CUT]:
        x,observation=receipt(a,w,part,tools)
        history.append(x)
        if observation:
            events.append((a.t,*observation))
    require(a.t==CUT and a.teacher222 is None and not a.network222.block,"unstable cut")
    return history,events


def switch(m,history):
    a,w,events=history[source(m)]
    b,v=clone(a,w)
    if m in DIRECT:
        attach(b,m,events)
    elif source(m)!=m:
        # These policies differ only after withdrawal. Recheck against complete runs.
        require(b.t==CUT and not b.network222.trail.done,"wrong crossover")
        b.mode225=b.network222.policy225=m
    return b,v


def profile(a):
    g=a.network222
    data=dict(open=g.meter["starts"],complete=g.meter["complete"],admitted=g.meter["slot_allow"],
              teacher=g.stats["teacher_labels"],pair=g.meter["pairs"],active=g.meter["active"],
              development=g.meter["development_nodes"],births=g.meter["added"],
              veto=g.counts224["veto_chosen"],offered=g.meter["slot_trials"],
              preview=g.counts224["previews"])
    if isinstance(a,Individual225):
        data.update(a.report225())
    return data


def follow(a,w,line,tools,detail=False):
    start=a.t
    actions,signals,windows=[],bytearray(),[]
    gaps=[]
    g=a.network222
    for part in line[start:]:
        e=tick(a,w,part,tools)
        actions.append(e)
        gaps.append(tuple(w.gaps))
        if detail:
            q=a._report225
            signals.extend(LEDGER.pack(bitmask(q["hold"]),bitmask(q["voted"]),bitmask(a._lens221)))
            if g.trail.latest is not None:
                b=g.trail.latest
                windows.append([b["start"],b["ids"],b["means"],b["credit"],b["pre"],
                                b["match"],b["base"]])
    if isinstance(a,Individual225):
        require(g.trail.done + len(g.trail.wait) == g.meter["complete"] and
                g.trail.peak<=15 and len(g.possibilities)<=45 and len(g.nodes)<=20 and
                len(g.reliability)<=20 and len(a.versions.watch)<=20 and
                len(g.trail.table)<=22,"bounded history or maturity")
        require(g.extra["exposure"]>=g.extra["high_pass"]>=g.extra["high_votes"],"permissions")
        if a.mode225=="nohold225":
            require(not g.extra["guarded"],"hold ablation")
        if a.mode225=="no192_225":
            require(not g.extra["adjusted"],"value ablation")
        if a.mode225=="quieted225":
            require(not g.extra["high_votes"],"vote ablation")
    n=len(actions)
    fees=sum((x>>3)&511 for x,_,_ in actions)
    checks=sum((x&7)==6 for x,_,_ in actions)
    outcome=dict(counts(gaps),fee=fees/n,checks=checks/n,reads=sum((x>>12)&7 for x,_,_ in actions)/n,
                 paid=sum(x>>15 for x,_,_ in actions)/n)
    row=dict(actions=pack(actions),metrics=outcome,info=profile(a))
    if n>5000:
        row["segments"]=[counts(gaps[max(0,i*2240-start):(i+1)*2240-start]) for i in range(5)]
    if detail:
        row.update(screens=b64encode(signals).decode("ascii"),windows=windows)
    return row


def run(spec,share=True):
    seed,case,s,n,group=spec
    arms=STUDY[group][-1]
    factory=long_world if group=="long" else world
    with monitored() as tools:
        history={}
        prefix=None
        for m in warmups(arms):
            a=init(m,s)
            w,parts=factory(seed,case,n)
            line=[part for part in parts for _ in range(part.count)]
            require(len(line)==n,"calendar")
            warm_path,events=warm(a,w,line,tools)
            if prefix is not None:
                require(prefix==warm_path and events==history[BASE][2],"unmatched prefix",m)
            history[m]=a,w,events
            prefix=warm_path
        rows={}
        for m in arms:
            if share:
                a,w=switch(m,history)
            else:
                from rival225 import Rival225
                a=Rival225(714,stream=s,rule=m) if m in DIRECT else init(m,s)
                w,_=factory(seed,case,n)
                first,events=warm(a,w,line,tools)
                require(first==prefix,"from-start mismatch")
            detail=m==FULL and (group=="long" or seed%8==0)
            rows[m]=follow(a,w,line,tools,detail)
            if group=="main" and case=="pair" and m==FULL:
                rows[m]["donation"]={method:a.select225(method) for method in
                                    ("joint","flat","single","positive","all","blank")}
            if m==NATIVE:
                require(not rows[m]["info"]["teacher"] and not rows[m]["info"]["open"],
                        "teacher in personal condition")
        if case=="stable":
            require(len({row["actions"] for row in rows.values()})==1,"stable drift")
        measured=sum(tools[1][k] for k in ("normal","direct","familiar"))
        require(measured==len(arms)*(n-CUT)+(len(history)+(0 if share else len(arms)))*CUT,
                "route count")
        return dict(prefix=pack(prefix),arms=rows,routes=dict(tools[1]))


def from_start(spec,reference):
    test=run(spec,share=False)
    require(test["prefix"]==reference["prefix"] and jsonline(test["arms"])==jsonline(reference["arms"]),
            "fork drift",spec)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("command",choices=("pilot","freeze","size","run"))
    p.add_argument("--workers",type=int,default=3)
    args=p.parse_args()
    if args.command=="pilot":
        for i,(group,scene,n) in enumerate((("main","pair",2240),("guard","stable",3600),
                                            ("long","cycle",11200))):
            spec=(32500080+i,scene,820+i,n,group)
            r=run(spec)
            print(group,len(r["arms"]),r["arms"][FULL]["metrics"],flush=True)
            if i==0:
                from_start(spec,r)
                print("from-start verified",flush=True)
    elif args.command=="freeze":
        print(check(True))
    elif args.command=="size":
        print(size())
    else:
        collect(NAME,check(),specs(),run,args.workers)
