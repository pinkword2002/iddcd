"""Paired Alpha 223 experiment. Public observation and receipt only. Resumes by row."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import zip_longest
from pathlib import Path
from random import Random
from unittest.mock import patch
import json

import bench222 as b
from audit217 import check_six
from audit218 import record_calls
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from kernel223 import study_id,FILES
from mind223 import Individual223,MODES
from network222 import VERSION
from rights223 import E,A,P,D,G,WINDOW
from rival223 import Rival223
from signals221 import cached

require=b.require
WARM=b.WARM
OWN,OLD,NATIVE,RIVAL,TUTOR="adaptive223",b.OWN,b.NATIVE,"rival223","rival222"
MAIN=(OWN,OLD,NATIVE,RIVAL,TUTOR)
CONTROLS=("native223","sham223","child223","nogrowth223","nodevvalue223","noeffect223",
          "nointeraction223","duplicates223","open223","unshielded223","flat223")
MOVE=("filtered","legacy","sample","tight","placebo","blank")
STUDY={
    "relation":(32310000,40,2240,("pair","cycle","split","relay"),MAIN+CONTROLS),
    "guard":(32320000,24,3600,("single12","wide48","stable"),MAIN[:4]),
    "long":(32325000,12,10000,("renewal",),MAIN[:4]),
    "transfer":(32330000,40,2240,("cycle","relay"),MOVE)}
LOCK=HERE/"lock223.json"
DATA=HERE/"runs223.jsonl.gz"
DRAWS=32319090
REPS=50000


def contract():
    names=(*FILES,"run223.py","bench223.py","rival223.py","policy223.md","plan223.md",
           "signals221.py","audit217.py","audit218.py","audit220.py","bench222.py",
           "stats220.py","calibrate221.py","physical221.py","check218.py")
    return dict(previous=b.verify_lock(),build=study_id(),protocol=json.loads(jsonline(STUDY)),
                draws=[DRAWS,REPS],window=WINDOW,files={f:digest(HERE/f) for f in names})


def lock():
    require(json.loads(LOCK.read_bytes())==contract(),"frozen source or precommitment changed")
    return digest(LOCK)


def specs(want=None):
    for group,(first,count,n,scenes,arms) in STUDY.items():
        if want and group not in want:
            continue
        rng=Random("IDDCD/223/study/"+group)
        for k in range(first,first+count):
            stream=rng.getrandbits(64)
            for case in scenes:
                yield group,k,case,stream,n,arms


def sample(pack,count,label):
    r=Random(label)
    pick=sorted(r.sample(range(len(pack["rules"])),count))
    return dict(format=VERSION,rules=[pack["rules"][i] for i in pick])


def transfer(row):
    """Never carry confidence, historical outcomes or the original demonstrator."""
    require(row["group"]=="relation" and row["case"]=="pair","wrong sender")
    full=row["arms"][OWN]["all"]
    keep=row["arms"][OWN]["selected"]
    negative=row["arms"]["sham223"]["selected"]
    joint=min(len(keep["rules"]),len(negative["rules"]))
    label="223/packet/"+str(row["seed"])
    return dict(filtered=keep,legacy=full,sample=sample(full,len(keep["rules"]),label+"/control"),
                tight=sample(keep,joint,label+"/real"),placebo=sample(negative,joint,label+"/sham"),
                blank=dict(format=VERSION,rules=[]))


def make(m,stream,packets=None):
    if m in MOVE:
        a=Individual223(714,mode=OWN,stream=stream,teacher_steps=0)
        if m!="blank":
            a.import222(packets[m])
        return a
    if m in MODES:
        return Individual223(714,mode=m,stream=stream)
    if m==RIVAL:
        return Rival223(714,stream=stream)
    return b.make(m,stream)


def trial(k,case,stream,n,m,packets=None):
    actor=make(m,stream,packets)
    newer=isinstance(actor,Individual223)
    moving=m in MOVE
    receipts=actor.receive
    tally=Counter()
    windows=[]
    trace=sha256()
    used=0
    peak=0
    cut=None
    with record_calls() as calls:
        def settle(r):
            nonlocal used,peak,cut
            obs=actor.pending[0]
            check_six(actor,obs,actor.pending[2],r.serial,calls,tally)
            calls.clear()
            if newer:
                g=actor.network222
                f=g.trace
                trace.update(repr((f["rights"],f["current"])).encode())
                require(f["step"]==r.serial and len(g.profile)==len(g.nodes)<=20,"time or capacity")
                require(len(g.rights)==len(g.nodes),"incomplete permissions")
                for uid,masks in f["rights"]:
                    unit=g.nodes[uid]
                    require(masks&E and not (masks&P and not masks&A) and
                            not (masks&D and not masks&P) and not (masks&P and not unit.live),
                            "invalid authority",uid)
                    if unit.source and masks&D:
                        require(not f["guard"] and (moving or actor.t>=WARM),"unshielded authority")
                        if m=="child223":
                            require(unit.parents,"root voted")
                for _,voters,_ in actor._report222["decisions"]:
                    require(all(g.rights[i]&D for i in voters if i),"unauthorized vote")
                if g.opened:
                    p=g.opened
                    require(not p["override"] and (not windows or p["start"]>=windows[-1][0]+WINDOW),
                            "unearned assignment")
                    windows.append([p["start"],p["ids"],p["groups"],p["diff"],
                                    p["p"],p["z"],None])
            receipts(r)
            if newer:
                g=actor.network222
                e=g.last_settlement
                if e:
                    require(e["start"]==windows[-1][0] and windows[-1][-1] is None,"duplicate settlement")
                    windows[-1][-1]=(e["mean"],e["credit"],e["synergy"])
                if not moving and r.serial==WARM:
                    cut=actor.report223()
                peak=max(peak,len(g.scores))
                used+=int(bool(g.trace["current"]))
        with patch.object(b,"make",return_value=actor),patch.object(actor,"receive",settle):
            row=b.trial(k,case,stream,n,"graft" if moving else m)
    row["routes"]=dict(tally)
    if newer:
        report=actor.report223()
        require(report["starts"]==len(windows) and report["complete"]*WINDOW+report["waiting"]==used
                and not report["canceled"] and peak<=32,"window budget")
        if m=="nogrowth223":
            require(not report["external_births"],"external development")
        if m=="native223" or moving:
            require(not actor.report222()["teacher_calls"],"unexpected teaching")
        if moving:
            require(row["cut"]["imported"]==len(packets[m]["rules"]) and not row["cut"]["live"],
                    "imported a vote")
        row.update(summary=report,before=cut,windows=windows,peak_cells=peak,rights=trace.hexdigest(),
                   selected=actor.selective223(),all=actor.export222())
    if m==RIVAL:
        row["rival"]=actor.meter223()
    return row


def compare(spec,arms,packets):
    group,k,c,stream,n,names=spec
    require(set(names)==set(arms),"missing policy")
    if group=="transfer":
        require(set(packets)==set(MOVE) and
              len(packets["filtered"]["rules"])==len(packets["sample"]["rules"]) and
              len(packets["tight"]["rules"])==len(packets["placebo"]["rules"]),"size mismatch")
        for i,m in enumerate(names):
            for q in names[:i]:
                if packets[m]==packets[q]:
                    require(arms[m]["actions"]==arms[q]["actions"],"equal inputs diverged")
        return
    codes=[b.decode(arms[m]["actions"],n) for m in names if m!=TUTOR]
    require(len({x[:WARM*3] for x in codes})==1,"unequal pre-treatment path")
    if c=="stable":
        require(len(set(codes))==1,"stable world divergence")
    root=arms[OWN]["cut"]
    for m in names:
        if m in (TUTOR,NATIVE,"native223"):
            continue
        for field in ("teacher_calls","teacher_labels","teacher_positive","teacher_receipts"):
            require(root[field]==arms[m]["cut"][field],"different teacher exposure",m,field)


def simulate(spec,packets=None):
    group,k,c,s,n,arms=spec
    with cached():
        rows={m:trial(k,c,s,n,m,packets) for m in arms}
    compare(spec,rows,packets)
    return dict(group=group,seed=k,case=c,stream=s,steps=n,arms=rows,
                calendar=b.signature(b.world(k,c,n)[1]),packets=packets)


def name(folder,spec):
    return folder/("%s-%s-%s.jsonl.gz"%spec[:3])


def matches(r,spec,key):
    require(r["lock"]==key and tuple(r[x] for x in ("group","seed","case","stream","steps"))==spec[:5]
            and set(r["arms"])==set(spec[5]),"bad shard or wrong order")


def read(folder,spec,key):
    row,=load_rows(name(folder,spec))
    matches(row,spec,key)
    return row


def valid(path=DATA):
    key=lock()
    sources={}
    for spec,r in zip_longest(specs(),load_rows(path)):
        require(spec and r,"missing or extra row")
        matches(r,spec,key)
        if spec[0]=="relation" and spec[2]=="pair":
            sources[spec[1]-32310000]=transfer(r)
        require(r["packets"]==(sources[spec[1]-32330000] if spec[0]=="transfer" else None),
                "selection or matching changed")
        yield spec,r


def worker(args):
    folder,spec,key,packets=args
    path=name(folder,spec)
    if path.exists():
        require(read(folder,spec,key)["packets"]==packets,"mismatched import")
    else:
        row=simulate(spec,packets)
        save_rows(path,[dict(row,lock=key)])
    return path.name


def execute(folder,path,workers):
    key=lock()
    folder.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(workers) as pool:
        for batch in (("relation",),("guard","long"),("transfer",)):
            donors={}
            if batch[0]=="transfer":
                donors={sp[1]+20000:transfer(read(folder,sp,key))
                        for sp in specs(("relation",)) if sp[2]=="pair"}
            jobs=[(folder,spec,key,donors.get(spec[1])) for spec in specs(batch)]
            for i,item in enumerate(pool.map(worker,jobs),1):
                if i%4==0 or i==len(jobs):
                    print(i,len(jobs),item,flush=True)
    require(lock()==key,"changed during execution")
    save_rows(path,(read(folder,s,key) for s in specs()))
    print("archive",digest(path))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("action",choices=("freeze","run","test"))
    cli.add_argument("--out",type=Path,default=DATA)
    cli.add_argument("--folder",type=Path,default=HERE/".runtime"/"trials223")
    cli.add_argument("--workers",type=int,default=3)
    args=cli.parse_args()
    if args.action=="freeze":
        if not LOCK.exists():
            save_json(LOCK,contract())
        print(lock())
    elif args.action=="run":
        execute(args.folder,args.out,args.workers)
    else:
        sim=simulate(("relation",32300021,"pair",119,2240,MAIN+CONTROLS))
        print({m:a["post"]["S"] for m,a in sim["arms"].items()},flush=True)
        other=simulate(("transfer",32300022,"cycle",140,2240,MOVE),transfer(sim))
        print({m:a["post"]["S"] for m,a in other["arms"].items()})
