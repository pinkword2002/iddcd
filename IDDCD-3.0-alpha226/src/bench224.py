"""Prospective Alpha 224 study. One actual decision policy per trajectory.

Use 'test' for separated development seeds. 'freeze' is write once. Every paper
row includes all methods and a shared external calendar. Shards can be resumed.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import zip_longest
from pathlib import Path
from random import Random
from unittest.mock import patch
import json

import bench223 as base
import duration223
from check218 import require
from data219 import HERE,digest,save_rows,load_rows,jsonline,save_json
from kernel224 import FILES,study_id
from mind224 import MODES,Individual224
from network222 import VERSION,validate_packet
from physical221 import decode
from rival224 import Rival224
from signals221 import cached
from value224 import LONG,WINDOW,code

OWN,OLD,ROOT,SELF,RIVAL = "adaptive224","adaptive223","adaptive222","native222","rival224"
PRIMARY = (OWN,OLD,ROOT,SELF,RIVAL,"rival223","rival222","native224","sham224")
ABLATE = ("raw224","short224","nopair224","noveto224","fixed224","norisk224",
          "nograde224","predict224","quiet224","fixedprob224","oldmap224")
COMMON = (OWN,OLD,ROOT,SELF,RIVAL)
TRANSFER = ("joint","positive","legacy","all","sample","blank","equal","shuffle","unsafe")
STUDY = {
    "relation":(32410000,96,2240,("pair","cycle","split","relay"),PRIMARY),
    "guard":(32420000,32,3600,("single12","wide48","stable"),COMMON),
    "duration":(32425000,24,11200,duration223.CASES,COMMON+("fixed224","noveto224")),
    "transfer":(32430000,96,2240,("cycle","relay"),TRANSFER)}
NESTED = 64
DRAW,REPS = 32419087,50000
LOCK = HERE/"lock224.json"
DATA = HERE/"runs224.jsonl.gz"
FOLDER = HERE/".runtime"/"rows224"
CUTOFF = base.WARM
SOURCE = ("bench224.py","plan224.md","policy224.md","rival224.py","duration223.py",
          "stats223.py","rival222.py","rival223.py","check223.py","audit_check221.py",
          "definitions/IDDCD-core-designs.md","definitions/IDDCD-six-way-interaction.md")
FORMATS = ("joint","positive","legacy","all")


def conditions(groups=None):
    for name,(first,count,n,cases,arms) in STUDY.items():
        if groups and name not in groups:
            continue
        rand = Random("IDDCD/224/"+name)
        for i,k in enumerate(range(first,first+count)):
            stream = rand.getrandbits(64)
            use = (cases[i%len(cases)],) if name=="duration" else cases
            policies = arms + ABLATE if name=="relation" and i<NESTED else arms
            for case in use:
                yield name,k,case,stream,n,policies


def size():
    trials = list(conditions())
    return {grp:dict(rows=len(group),runs=sum(len(x[-1]) for x in group),
                     steps=sum(x[-2]*len(x[-1]) for x in group))
            for grp in STUDY if (group:=[t for t in trials if t[0]==grp])}


def contract():
    return dict(previous=base.lock(),controller=study_id(),
        files={path:digest(HERE/path) for path in (*FILES,*SOURCE)},
        calendar=json.loads(jsonline(STUDY)),ablate=list(ABLATE),nested=NESTED,
        cutoff=CUTOFF,horizons=[WINDOW,LONG],resampling=[DRAW,REPS],expected=size())


def verify_lock():
    require(json.loads(LOCK.read_bytes())==contract(),"frozen design or dependency changed")
    return digest(LOCK)


def transfer(donor):
    require(donor["group"]=="relation" and donor["case"]=="pair","wrong donor")
    plans = donor["arms"][OWN]["packet224"].copy()
    placebo = donor["arms"]["sham224"]["packet224"]["joint"]
    common = min(len(plans["joint"]["rules"]),len(placebo["rules"]))
    label = "224/transplant/"+str(donor["seed"])
    plans.update(sample=base.sample(plans["all"],len(plans["joint"]["rules"]),label+"/size"),
                 blank=dict(format=VERSION,rules=[]),
                 equal=base.sample(plans["joint"],common,label+"/equal"),
                 shuffle=base.sample(placebo,common,label+"/permuted"),
                 unsafe=plans["all"])
    return plans


def agent(arm,stream,packet):
    if arm in TRANSFER:
        a=Individual224(714,mode="norisk224" if arm=="unsafe" else OWN,
                        stream=stream,teacher_steps=0)
        a.start224(packet)
        return a
    if arm in MODES:
        return Individual224(714,mode=arm,stream=stream)
    if arm==RIVAL:
        return Rival224(714,stream=stream)
    return base.make(arm,stream)


def trial(k,c,s,n,m,packets=None):
    moving=m in TRANSFER
    packet=packets[m] if moving else None
    a=agent(m,s,packet)
    label=m if not moving else "filtered"
    source=None if not moving else {label:packet}
    def run():
        with patch.object(base,"make",return_value=a):
            return base.trial(k,c,s,n,label,source)
    if not isinstance(a,Individual224):
        row=run()
        if m==RIVAL:
            row["competitor224"]=a.meter224()
        return row
    g=a.network222
    finish=g.settle
    records={}
    peak=[0]*4
    def log(t,gaps):
        if g.opened is not None:
            b=g.opened
            require(t==b["start"] and t not in records,"repeated window")
            records[t]=[b["origin"],b["anchor"],b["late"],b["slate"],b["risk"],
                        b["young"],None,None]
        finish(t,gaps)
        if g.last_settlement:
            b=g.last_settlement
            records[b["start"]][6]=(b["match"],b["diverged"],b["unresolved"],b["action"])
        if g.matured224:
            b=g.matured224
            records[b["start"]][7]=(b["mean"],b["credit"],b["synergy"])
        if g.last_settlement or g.matured224:
            for i,depth in enumerate((len(g.delayed),len(g.future),len(g.complements),len(g.choices))):
                peak[i]=max(peak[i],depth)
    with patch.object(g,"settle",log):
        row=run()
    require(list(records)==[x[0] for x in row["windows"]],"missing receipts")
    summary=row["summary"]
    require(summary["delayed"]+summary["pending48"]==summary["complete"] and
            summary["verified_diff"]+summary["unknown"]+summary["certified_same"]==summary["credited"]
            and summary["veto_chosen"]<=summary["veto_considered"]<=summary["veto_available"] and
            all(u<=v for u,v in zip(peak,(3,40,90,2),strict=True)),"accounting")
    if m in ("native224","quiet224","blank"):
        require(not records,"unexpected external ballot")
    if m=="noveto224":
        require(not summary["veto_considered"],"veto ablation")
    if m in ("short224","nograde224","predict224"):
        require(not summary["growth_halts"],"development ablation")
    if a.mode224!="norisk224":
        require(not summary["risk_windows"],"risky nomination")
    if a.mode224=="norisk224":
        require(not summary["lag_holds"],"risk ablation")
    if moving or m=="native224":
        require(not row["network"]["teacher_labels"] and not row["network"]["teacher_receipts"],
                "unearned teaching")
    row.update(value224=list(records.values()),peak224=peak,
               packet224={rule:a.select224(rule) for rule in FORMATS})
    return row


def check(spec,row):
    group,k,c,s,n,arms=spec
    require(tuple(row[z] for z in ("group","seed","case","stream","steps"))==spec[:5],
            "wrong source")
    trials=row["arms"]
    require(set(trials)==set(arms),"missing arm")
    if group=="transfer":
        packages=row["packets"]
        require(set(packages)==set(arms) and packages["unsafe"]==packages["all"] and
            len(packages["equal"]["rules"])==len(packages["shuffle"]["rules"]) and
            len(packages["sample"]["rules"])==len(packages["joint"]["rules"]),"size mismatch")
        for j,m in enumerate(arms):
            data=trials[m]
            require(data["cut"]["imported"]==len(validate_packet(packages[m]))
                    and data["cut"]["live"]==0,"inherited authority")
            for earlier in arms[:j]:
                if m!="unsafe" and packages[m]==packages[earlier]:
                    require(data["actions"]==trials[earlier]["actions"] and
                            data["windows"]==trials[earlier]["windows"],"identical packet drift")
        return
    require(row["packets"] is None,"cross-condition information")
    streams=[decode(trials[m]["actions"],n) for m in arms if m!="rival222"]
    require(len({x[:3*CUTOFF] for x in streams})==1,"warm path mismatch")
    if c=="stable":
        require(len(set(streams))==1,"diverged without contradiction")
    if "quiet224" in arms:
        require(trials["quiet224"]["actions"]==trials["native224"]["actions"],
                "external influence while disabled")
    fields=("teacher_labels","teacher_receipts","teacher_calls","teacher_positive")
    for m in arms:
        if m not in (SELF,"native224","rival222"):
            require(all(trials[m]["cut"][f]==trials[OWN]["cut"][f] for f in fields),
                    "different exposure",m)
        if "packet224" in trials[m]:
            p=trials[m]["packet224"]
            sets={key:set(validate_packet(q)) for key,q in p.items()}
            require(sets["positive"]<=sets["joint"]<=sets["all"]
                    and sets["legacy"]<=sets["all"],"bad screening or leak")


def simulate(spec,packets=None):
    group,k,c,s,n,arms=spec
    layout=duration223.world if group=="duration" else base.b.world
    with cached(),patch.object(base.b,"world",layout):
        records={m:trial(k,c,s,n,m,packets) for m in arms}
    row=dict(group=group,seed=k,case=c,stream=s,steps=n,arms=records,
             calendar=base.b.signature(layout(k,c,n)[1]),packets=packets)
    check(spec,row)
    return row


def name(folder,spec):
    return folder/("%s-%s-%s.jsonl.gz"%spec[:3])


def read(folder,spec,key):
    row,=load_rows(name(folder,spec))
    require(row["lock"]==key,"mismatched study")
    check(spec,row)
    return row


def task(job):
    folder,spec,key,packet=job
    target=name(folder,spec)
    if not target.exists():
        save_rows(target,[dict(simulate(spec,packet),lock=key)])
    require(read(folder,spec,key)["packets"]==packet,"donor mismatch")
    return target.name


def valid(path=DATA):
    key=verify_lock()
    sources={}
    for sp,row in zip_longest(conditions(),load_rows(path)):
        require(sp and row and row["lock"]==key,"archive length or digest")
        check(sp,row)
        group,k,c=sp[:3]
        if group=="relation" and c=="pair":
            sources[k-STUDY["relation"][0]]=transfer(row)
        if group=="transfer":
            require(row["packets"]==sources[k-STUDY["transfer"][0]],"reconstructed package")
        yield sp,row


def run(folder,out,workers):
    key=verify_lock()
    folder.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(workers) as pool:
        for groups in (("relation",),("transfer","guard","duration")):
            source={}
            if "transfer" in groups:
                for sp in conditions(("relation",)):
                    if sp[2]=="pair":
                        target=sp[1]+STUDY["transfer"][0]-STUDY["relation"][0]
                        source[target]=transfer(read(folder,sp,key))
            jobs=[(folder,sp,key,source.get(sp[1])) for sp in conditions(groups)]
            # Rotate through worlds to avoid leaving the longest jobs to the end.
            jobs.sort(key=lambda item:-item[1][4]*len(item[1][5]))
            done=0
            for job in as_completed(pool.submit(task,j) for j in jobs):
                label=job.result()
                done+=1
                if done==1 or not done%8 or done==len(jobs):
                    print(done,len(jobs),label,flush=True)
    require(key==verify_lock(),"input changed")
    save_rows(out,(read(folder,sp,key) for sp in conditions()))
    print("archive",digest(out))


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("action",choices=("size","test","freeze","run"))
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--folder",type=Path,default=FOLDER)
    parser.add_argument("--out",type=Path,default=DATA)
    args=parser.parse_args()
    if args.action=="size":
        print(size())
    elif args.action=="test":
        first=simulate(("relation",32400011,"pair",104,2240,PRIMARY+ABLATE))
        following=simulate(("transfer",32400012,"cycle",117,2240,TRANSFER),transfer(first))
        for r in (first,following):
            save_rows(args.folder/("dev-"+r["group"]+".gz"),[r])
            print(r["group"],{m:x["post"]["n"] for m,x in r["arms"].items()})
    elif args.action=="freeze":
        if not LOCK.exists():
            save_json(LOCK,contract())
        print(verify_lock())
    else:
        run(args.folder,args.out,args.workers)
