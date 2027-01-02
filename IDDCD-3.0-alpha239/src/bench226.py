"""Prospective whole-controller comparisons. See plan226.md before running."""
from argparse import ArgumentParser
from base64 import b64encode, b64decode
from random import Random
from struct import Struct
from time import process_time

import bench225 as previous
from calibrate221 import world
from duration223 import world as long_world
from data219 import HERE, digest, jsonline
from horizon224 import pack, unpack
from kernel226 import study_id, FILES
from lab225 import (bind, contract, collect, clone, monitored, counts, tick, receipt,
                    require, bitmask, readback, SITE)
from mind226 import Individual226
from mind225 import Individual225
from mind224 import Individual224
from rights223 import E, A, P, D, G
import rival225, rival226

FULL, OLD, BASE = "adaptive226","adaptive225","adaptive224"
DIRECT = ("timer","anchor","local","plain")
NATIVE, SHAM = "native226","sham226"
PRIMARY = (OLD, BASE, NATIVE, *DIRECT)
MECHANISMS = ("noopen226","mute226","unrated226","prior226","nocue226",
              "nonempty226","ungraded226",SHAM)
LONG = (OLD, "timer", "anchor", "noopen226", "mute226", "prior226")
SAFE = (OLD, "timer", "anchor", "noopen226")
CASES = ("pair","cycle","split","relay")
STUDY = {
    "main": (32620000,192,2240,CASES,(FULL,*PRIMARY,*MECHANISMS)),
    "guard":(32621000,48,3600,("stable","single12","wide48","pulses"),(FULL,*SAFE)),
    "long": (32622000,64,11200,CASES,(FULL,*LONG))}
CUT = 1024
NAME = "trials226"
DRAW = 32629890
REPS = 50000
DETAIL = Struct("<7IB")
FIELDS = ("lens", "legacy", "proposed", "before", "released", "hold", "voted")
PROGRAM = "4c236738d1fc598e6c0ec5541239007d22bba21dc796d67e9850cd5cbcca62cc"


def specs():
    r = Random("226/whole-paired/C")
    for group,(start,n,steps,cases,arms) in STUDY.items():
        for i in range(n):
            stream = r.getrandbits(64)
            scenes = (cases[i%4],) if group == "long" else cases
            for case in scenes:
                yield start+i,case,stream,steps,group


def prefix_of(m):
    if m in DIRECT:
        return BASE
    if m in (BASE,OLD,NATIVE,SHAM):
        return m
    return FULL


def prefixes(arms):
    return tuple(dict.fromkeys(map(prefix_of,arms)))


def size():
    out = {}
    for group,(_,n,t,cases,arms) in STUDY.items():
        count = n if group=="long" else n*len(cases)
        out[group] = dict(worlds=n, rows=count, arms=len(arms),
                          trajectories=count*len(arms),logical=count*t*len(arms),
                          executed=count*(len(prefixes(arms))*CUT+len(arms)*(t-CUT)))
    return out


def check(freeze=False):
    require(study_id() == PROGRAM,"unexpected candidate")
    source = (*FILES, "core226.sha256","iddcd226.py","mind225.py","kernel225.py",
              "bench225.py","bench226.py","rival225.py","rival226.py","rival222.py",
              "duration223.py","design226.md","plan226.md","policy226.md",
              "stats226.py","analysis225.py","stats220.py","stats223.py")
    design = dict(study=PROGRAM, groups=STUDY, cut=CUT, draw=DRAW, reps=REPS, counts=size())
    return bind(NAME,contract(source,design),freeze)


def actor(m,stream):
    args = dict(stream=stream,teacher_steps=CUT)
    if m in DIRECT:
        cls = rival226.Rival226 if m=="anchor" else rival225.Rival225
        return cls(714,rule=m,**args)
    cls = {OLD:Individual225, BASE:Individual224}.get(m,Individual226)
    return cls(714,mode=m,**args)


def branch(m,history):
    a,w,events = history[prefix_of(m)]
    b,v = clone(a,w)
    if m in DIRECT:
        (rival226 if m == "anchor" else rival225).attach(b,m,events)
    elif prefix_of(m) != m:
        require(b.mode226 == FULL and b.t==CUT and b.pending is None,"wrong crossing")
        b.mode226 = m
    return b,v


def allclear(a):
    g = a.network222
    require(a.teacher222 is None and not g.examples and not g.imitation,
            "teacher not severed")
    if isinstance(a, Individual226):
        p = g.program
        require(p.sealed and not (p.search or p.book or g.sources),"training data retained")
        if a.mode226 == NATIVE:
            require(not p.labels and not g.stats["teacher_receipts"] and
                    not any(p.source for p in g.nodes.values()),"personal control contaminated")


def wire(a):
    g = a.network222
    d, q = a._report226, a._report225
    r = d["rights"]
    require(0<=r<32 and (not r or r&E) and (not r&D or r&P)
            and (not r&P or r&A) and bool(r&D)==(d["source"]=="program"),"authority")
    if r&D:
        require(not q["voted"] and not any(x&D for x in g.rights.values())
                and (not d["released"] or r&G),"duplicate decision path")
    require(d["before"]==d["proposed" if r&D else "legacy"] and
            set(d["released"]) <= set(d["before"]) and
            set(d["before"])-set(d["released"])==set(q["hold"]) and
            set(q["hold"])|set(q["voted"])==set(a._report222["mask"]),
            "inconsistent program report")
    frames = (a._lens221,d["legacy"],d["proposed"],d["before"],d["released"],
              q["hold"],q["voted"])
    return DETAIL.pack(*map(bitmask,frames),r+(int(q["high"])<<5)+(int(bool(r&D))<<6))


def plans(data,path):
    raw = b64decode(data["detail"],validate=True)
    require(len(raw)==len(path)*DETAIL.size,"detail length")
    for t,(val,(_,_,mask)) in enumerate(zip(DETAIL.iter_unpack(raw),path,strict=True),CUT+1):
        flags = val[-1]
        require(flags<128 and max(val[:-1])<1<<20,"invalid section")
        yield dict(zip(FIELDS,val[:-1],strict=True),t=t,rights=flags&31,high=bool(flags&32),
                   source="program" if flags&64 else "225",mask=mask)


def metrics(log,gaps):
    n = len(log)
    return dict(counts(gaps),fee=sum((x>>3)&511 for x,_,_ in log)/n,
                checks=sum((x&7)==6 for x,_,_ in log)/n,
                reads=sum((x>>12)&7 for x,_,_ in log)/n, paid=sum(x>>15 for x,_,_ in log)/n)


def follow(a,w,line,tools,detail):
    route, gaps, binary = [],[],bytearray()
    is_new = isinstance(a,Individual226)
    for part in line[CUT:]:
        event = tick(a,w,part,tools)
        route.append(event)
        gaps.append(tuple(w.gaps))
        if detail:
            binary.extend(wire(a))
        if is_new:
            g = a.network222
            require(g.duration.t == a.t and len(g.duration.last)<=20 and
                    len(g.duration.open)+len(g.duration.returned)<=20 and
                    len(g.duration.pending)<=20 and g.trail.peak<=15 and
                    len(g.possibilities)<=45 and len(a.versions.watch)<=20 and
                    len(g.reliability)<=20,"resource accounting")
    allclear(a)
    row = dict(actions=pack(route),metrics=metrics(route,gaps),
               teacher={k:y for k,y in a.network222.stats.items() if k.startswith("teacher_")})
    if is_new:
        row["new"] = a.report226()
        p = row["new"]["program"]
        if a.mode226=="mute226":
            require(not p["counts"]["used"],"muted authority intervened")
        if a.mode226=="noopen226":
            require(not row["new"]["release"]["released"],"embargo failed")
        if a.mode226=="nonempty226":
            require(not row["new"]["release"]["empty_takeover"],"empty override")
        labels = row["teacher"]["teacher_labels"]
        # Rejected training fits stop consuming suggestions at the split.
        require(p["labels"] == labels or (p["labels"] < labels and
                (p["positive"] < 8 or p["train"] < .80) and p["expr"] is None),
                "unmatched channels",a.mode226)
    if detail:
        row["detail"] = b64encode(binary).decode("ascii")
    if len(line)==11200:
        row["segments"] = [counts(gaps[max(0,i*2240-CUT):(i+1)*2240-CUT]) for i in range(5)]
    return row


def run(spec,share=True):
    seed,case,stream,n,group = spec
    arms = STUDY[group][-1]
    factory = long_world if group=="long" else world
    with monitored() as tools:
        rows,history = {},{}
        first = events = None
        for m in prefixes(arms) if share else arms:
            a = actor(m,stream)
            w,parts = factory(seed,case,n)
            line = [part for part in parts for _ in range(part.count)]
            require(len(line)==n,"calendar size")
            path,paid = previous.warm(a,w,line,tools)
            allclear(a)
            if first is None:
                first,events = path,paid
            require(first==path and events==paid,"unequal observed start",m)
            if share:
                history[m] = a,w,events
            else:
                rows[m] = follow(a,w,line,tools,m==FULL)
        if share:
            for m in arms:
                a,w = branch(m,history)
                rows[m] = follow(a,w,line,tools,m==FULL)
        executed = (len(history)*CUT+len(arms)*(n-CUT)) if share else len(arms)*n
        require(sum(tools[1][k] for k in ("normal","familiar","direct"))==executed,
                "missing six-way calls")
        if case == "stable":
            require(len({x["actions"] for x in rows.values()})==1,"stable mismatch")
        return dict(prefix=pack(first),arms=rows,routes=dict(tools[1]))


def cold(spec,archived):
    other = run(spec,False)
    require(archived["prefix"]==other["prefix"] and
            jsonline(archived["arms"])==jsonline(other["arms"]),"cold mismatch",spec)
    return len(other["arms"])*spec[3]


def main():
    cli = ArgumentParser()
    cli.add_argument("task",choices=("size","dev","freeze","run"))
    cli.add_argument("--workers",type=int,default=2)
    args = cli.parse_args()
    print(size(),flush=True)
    if args.task=="dev":
        for i,group in enumerate(STUDY):
            name = STUDY[group][3][-1]
            spec = 32600100+i,name,98251,STUDY[group][2],group
            start = process_time()
            x = run(spec)
            print(group,"shared",round(process_time()-start,2),flush=True)
            if i==0:
                cold(spec,x)
                print("cold branch matched",flush=True)
    elif args.task in ("freeze","run"):
        token = check(args.task=="freeze")
        print(token,flush=True)
        if args.task=="run":
            collect(NAME,token,list(specs()),run,args.workers)


if __name__=="__main__":
    main()
