"""Locked whole-controller study. All policies see their own realized path."""
from argparse import ArgumentParser
from base64 import b64encode, b64decode
from concurrent.futures import ProcessPoolExecutor
import fcntl
from random import Random
from struct import Struct
from time import monotonic
import bench226 as prev
from data219 import HERE, digest, save_rows, load_rows, jsonline
from kernel227 import FILES,study_id
from lab225 import (monitored, tick, clone, require, contract, bind, bitmask,
                    counts, readback, shard, SITE)
from horizon224 import pack, unpack
from mind227 import Individual227
from rights223 import E,A,P,D,G
import rival227

PROGRAM="04e2d2fb8242be14bc9ff4e2abd464e633be38b8dfd5cdf4523dd15a0dcb99d9"
NAME="trials227"
FULL,OLD,EARLY="adaptive227","adaptive226","adaptive225"
DIRECT=(*prev.DIRECT,"witness")
CUT=1024
PRIMARY=(OLD,EARLY,"anchor","timer","local","witness")
ABLATE=("mute226","noopen226","nogroup227","mute227","rule227","static227",
        "noupdate227","nonempty227","noemp227","timer227","sham227","native227")
LONG=(OLD,EARLY,"timer","anchor","witness","mute227","rule227","static227","noupdate227")
GUARDS=(EARLY,OLD,"timer","anchor")
CASES=("pair","cycle","split","relay")
STUDY={
    "pulse":(32711000,256,3600,("pulses",),(FULL,*GUARDS,"mute227")),
    "guard":(32712000,64,3600,("stable","single12","wide48"),(FULL,*GUARDS)),
    "main":(32710000,224,2240,CASES,(FULL,*PRIMARY,*ABLATE)),
    "long":(32713000,112,11200,CASES,(FULL,*LONG))}
# Detail for the full actor. All other arms archive physical paths and summaries.
MORE=Struct("<II4B")
KINDS=("absent","unknown","same","local","different","identical")


def specs():
    for group,(start,count,length,scenes,arms) in STUDY.items():
        rng=Random("IDDCD/227/whole/"+group)
        for i in range(count):
            stream=rng.getrandbits(64)
            seq=(scenes[i%len(scenes)],) if group=="long" else scenes
            for scene in seq:
                yield start+i,scene,stream,length,group


def prefix(m):
    if m in DIRECT:
        return prev.BASE
    if m.endswith("227"):
        return m if m in ("sham227","native227","timer227") else FULL
    return prev.prefix_of(m)


def families(arms):
    return tuple(dict.fromkeys(map(prefix,arms)))


def size():
    out={}
    for group,(_,n,t,scenes,arms) in STUDY.items():
        cases=n*(1 if group=="long" else len(scenes))
        out[group]=dict(worlds=n,cases=cases,arms=len(arms),prefixes=len(families(arms)),
             paths=cases*len(arms),logical=t*len(arms)*cases,
             executed=cases*(CUT*len(families(arms))+(t-CUT)*len(arms)))
    return out


def check(freeze=False):
    require(study_id()==PROGRAM,"candidate drift")
    sources=(*FILES,"core227.sha256","test_core227.py","test_joint227.py","kernel226.py",
           "mind226.py","bench226.py","bench225.py","bench227.py","rival222.py",
           "rival227.py","duration223.py","design227.md","policy227.md","plan227.md",
           "stats227.py","exact227.py","analysis225.py","stats220.py","stats223.py",
           "lab225.py","calibrate221.py","check218.py","proof226.py","audit227_exact.py","check225.py","factor_verify225.py","check227.py")
    protocol=dict(identity=PROGRAM,panels=STUDY,cut=CUT,size=size(),
                  kinds=KINDS,wire=MORE.format)
    return bind(NAME,contract(sources,protocol),freeze)


def actor(m,stream):
    if m.endswith("227"):
        return Individual227(714,mode=m,stream=stream,teacher_steps=CUT)
    if m=="witness":
        return rival227.Rival227(714,stream=stream,teacher_steps=CUT)
    return prev.actor(m,stream)


def from_prefix(m,history):
    if m=="witness":
        a,w,events=history[prev.BASE]
        z,v=clone(a,w)
        rival227.attach(z,m,events)
        return z,v
    if not m.endswith("227"):
        return prev.branch(m,history)
    a,w,_=history[prefix(m)]
    z,v=clone(a,w)
    require(z.t==CUT and z.pending is None and z.mode227==prefix(m),"bad prefix")
    z.mode227=m
    return z,v


def permissions(a,mark):
    g=a.network222
    q=a._report227
    m=q["local_rights"]
    live=q["source"]=="program"
    require(q["step"]==a.t and q["high"]==a._report225["high"] and
            q["empty"]==(not q["proposed"]) and live==bool(q["rights"]&D)
            and (not live or q["eligible"]) and bool(m&D)==bool(q["released"])
            and not m&~31 and (not m or m&E) and (not m&D or live and m&P)
            and (not m&P or m&A) and (not q["offers"] or m&P)
            and set(q["released"])<=set(q["offers"])<=set(q["proposed"])
            and q["actual"]==a._report222["mask"] and (live or set(q["actual"])==set(q["baseline"]))
            and (not q["released"] or a.mode227=="rule227" or len(q["released"])==1)
            and q["previews"]<=4 and not q["suppression"], "gate mismatch")
    require(len(a.value227.pending)<=4 and len(g.duration.last)<=20 and
            len(a.versions.watch)<=20 and g.trail.peak<=15 and g.duration.emp.t==a.t and
            g.duration.t==a.t and len(g.duration.audit)<=68,"unbounded or unaligned")
    if not q["trial"]:
        return None
    assignment=q[q["trial"]]
    one=assignment["selected"]
    outcome=assignment["new" if one else "old"]
    cmd=mark[0]&7
    require(assignment["p"] in (.20,.80) and assignment["kind"]=="different"
            and not q["high"] and (cmd if cmd<=3 else -1)==outcome[0] and
            (one==live and not q["released"] if q["trial"]=="group" else
             one==bool(q["released"]) and live),"incorrect trial")
    return (a.t, *assignment["key"], assignment["p"], int(one),
            assignment["anchor"], assignment["raw"], assignment["forecast"])


def details(a):
    q=a._report227
    flags = int(q["eligible"]) | (int(q["qualified"])<<1)
    loc=q["local"]
    return MORE.pack(bitmask(q["baseline"]),bitmask(q["offers"]),q["local_rights"],flags,
                     KINDS.index(q["group"]["kind"]),KINDS.index(loc["kind"] if loc else "absent"))


def plans(row,path):
    data=b64decode(row["more"],validate=True)
    for p,aux in zip(prev.plans(row,path),MORE.iter_unpack(data),strict=True):
        base,offers,cap,flags,g,l=aux
        require(max(base,offers)<1<<20 and flags<4,"invalid auxiliary record")
        p.update(baseline=base,offers=offers,local=cap,eligible=bool(flags&1),
                 qualified=bool(flags&2),group=KINDS[g],cue=KINDS[l])
        yield p


def follow(a,w,line,tools):
    a_mode=a.mode227
    verbose=a_mode==FULL
    route, gaps, extra, binary, trials, finished=[],[],bytearray(),bytearray(),[],[]
    p=a.network222.program
    origin=p.report()
    require(not (p._clock or p._release or p._target or p._size or p.book or p.search),
            "retained demonstration table")
    for part in line[CUT:]:
        mark=tick(a,w,part,tools)
        route.append(mark)
        gaps.append(tuple(w.gaps))
        t=permissions(a,mark)
        if verbose:
            if t:
                trials.append(t)
            finished.extend(a.value227.last)
            binary.extend(prev.wire(a))
            extra.extend(details(a))
    prev.allclear(a)
    z=a.report227()
    if a_mode in ("mute227","nogroup227","native227","sham227"):
        if a_mode!="sham227":
            require(z["permission"]["accepted"]==0,"unintended early permission")
    if a_mode in ("static227","rule227"):
        require(sum(z["credit"]["trials"].values())==0,"trial in nonrandom arm")
    row=dict(actions=pack(route),metrics=prev.metrics(route,gaps),info=z,initial=origin,
             teacher={k:y for k,y in a.network222.stats.items() if k.startswith("teacher_")})
    if verbose:
        require(len(finished)==sum(a.value227.grades) and len(trials)==sum(a.value227.n.values()),
                "incomplete trial log")
        row.update(detail=b64encode(binary).decode(),more=b64encode(extra).decode(),
                   trials=trials,finished=finished,new=a.report226())
    if len(line)==11200:
        row["segments"]=[counts(gaps[max(0,i*2240-CUT):(i+1)*2240-CUT]) for i in range(5)]
    return row


def run(spec,share=True):
    seed,case,stream,n,group=spec
    arms=STUDY[group][-1]
    factory=prev.long_world if group=="long" else prev.world
    with monitored() as tools:
        rows,history={},{}
        first=events=None
        for m in families(arms) if share else arms:
            a=actor(m,stream)
            w,parts=factory(seed,case,n)
            line=[part for part in parts for _ in range(part.count)]
            require(len(line)==n,"calendar")
            path,paid=prev.previous.warm(a,w,line,tools)
            prev.allclear(a)
            if first is None:
                first,events=path,paid
            require(first==path and events==paid,"unequal warm-up",m)
            if share:
                history[m]=a,w,events
            else:
                rows[m]=follow(a,w,line,tools) if m.endswith("227") else prev.follow(a,w,line,tools,False)
        if share:
            for m in arms:
                a,w=from_prefix(m,history)
                rows[m]=follow(a,w,line,tools) if m.endswith("227") else prev.follow(a,w,line,tools,False)
        executed=(len(history)*CUT+len(arms)*(n-CUT)) if share else len(arms)*n
        require(sum(tools[1][k] for k in ("normal","familiar","direct"))==executed,
                "missing route, six-element read or action")
        if case=="stable":
            require(len({x["actions"] for x in rows.values()})==1,"stable control mismatch")
        return dict(prefix=pack(first),arms=rows,routes=dict(tools[1]))


def cold(spec,saved):
    other=run(spec,False)
    require(saved["prefix"]==other["prefix"] and jsonline(saved["arms"])==jsonline(other["arms"]),
            "cold run mismatch",spec)
    return spec[3]*len(other["arms"])


def work(job):
    """Concurrent runners may use the same queue, in any order, with one writer per shard."""
    folder,seal,spec=job
    prefix="_".join(map(str,spec[:2]))
    file=folder/(prefix+".jsonl.gz")
    with (folder/(prefix+".busy")).open("ab") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        if file.exists():
            return 0
        shard((NAME,folder,seal,spec,run))
        return 1


def study_run(workers=1,start=0):
    seal=check()
    jobs=list(specs())
    folder=HERE/".runtime"/NAME/seal
    folder.mkdir(parents=True,exist_ok=True)
    if not 1<=workers<=8 or not 0<=start<len(jobs):
        raise ValueError("invalid local queue size")
    seq=[(folder,seal,j) for j in jobs[start:]+jobs[:start]]
    done=0
    origin=monotonic()
    with ProcessPoolExecutor(workers) as pool:
        for n in pool.map(work,seq):
            if n:
                done+=1
                if done==1 or done%8==0:
                    print("new",done,"of",len(jobs),"elapsed",round(monotonic()-origin,1),flush=True)
    print("new total",done,flush=True)


def assemble():
    seal=check()
    folder=HERE/".runtime"/NAME/seal
    tasks=list(specs())
    def records():
        for job in tasks:
            path=folder/("_".join(map(str,job[:2]))+".jsonl.gz")
            row,=load_rows(path)
            require(row["spec"]==list(job) and row["seal"]==seal,"improper trial shard")
            yield row
    out=HERE/(NAME+".jsonl.gz")
    save_rows(out,records())
    print("assembled",out.name,digest(out))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("command",choices=("size","dev","freeze","run","assemble"))
    p.add_argument("--workers",type=int,default=1)
    p.add_argument("--start",type=int,default=0)
    args=p.parse_args()
    print(size(),flush=True)
    if args.command=="freeze":
        print(check(True))
    elif args.command=="dev":
        for index,group in enumerate(("main","pulse","guard","long")):
            seed=32700700+index
            _,_,steps,scenes,_=STUDY[group]
            case="single12" if group=="guard" else scenes[0]
            spec=(seed,case,9211151,steps,group)
            then=monotonic()
            result=run(spec)
            from data219 import save_rows
            save_rows(HERE/".runtime"/(group+"227.jsonl.gz"),[dict(spec=spec,result=result)])
            print(group,"elapsed",monotonic()-then,flush=True)
            if index==0:
                print("cold",cold(spec,result),flush=True)
    elif args.command=="run":
        study_run(args.workers,args.start)
    elif args.command=="assemble":
        assemble()
