"""Receiver trial. A donor can provide expressions and a single untrusted edge.

No imported authority, no payload ranking and no score from a donor. A recipient
acquires all factual evidence and every grant locally before or after escrow.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
from copy import deepcopy
from functools import lru_cache
from random import Random
from time import monotonic
import json

import bench225 as main
from calibrate221 import world
from data219 import HERE,digest,jsonline,load_rows,save_rows
from horizon224 import pack
from joint225 import FORMAT,unpack
from lab225 import bind,clone,contract,monitored,require,tick
from mind225 import Individual225
from kernel225 import FILES

NAME = "transfer225"
N,FIRST,SIZE,CUT = 128,32540000,2240,768
REPS,DRAW = 50000,32540989
SCENES = ("cycle","relay")
METHODS = ("joint","flat","single","sample","positive","first","second","blank")
CONTROLS = ("open","stop","alert")
PLANS = METHODS+CONTROLS


def specs():
    r = Random("225/transfer/recipient")
    out = []
    for j in range(N):
        s = r.getrandbits(64)
        for scene in SCENES:
            out.append((FIRST+j,scene,s,32520000+j))
    return out


def check(freeze=False):
    base = main.check()
    names=(*FILES,"bench225.py","transfer225.py","transfer225_plan.md")
    cfg=contract(names,dict(study=base,n=N,start=FIRST,steps=SIZE,delay=CUT,scenes=SCENES,
                            conditions=PLANS,draws=REPS,seed=DRAW))
    return bind(NAME,cfg,freeze)


def donations():
    path=HERE/"trials225.jsonl.gz"
    seal=main.check()
    assignments={x[0]:list(x) for x in main.specs() if x[1]=="pair" and x[-1]=="main"}
    if path.exists():
        raw=(r for r in load_rows(path) if r["spec"][1]=="pair" and r["spec"][-1]=="main")
    else:
        subset=sorted((HERE/".runtime"/main.NAME/seal).glob("*_pair.jsonl.gz"))
        raw=(next(load_rows(p)) for p in subset)
    out={}
    for row in raw:
        k=row["spec"][0]
        if k not in assignments:
            continue
        require(row["seal"]==seal and row["spec"]==assignments[k] and k not in out,
                "wrong donor")
        out[k]=row["result"]["arms"][main.FULL]["donation"]
    return out


def packets(donor,key):
    result={m:deepcopy(donor[m]) for m in ("joint","flat","single","positive","blank")}
    joint=donor["joint"]
    rules=joint["rules"]
    pool=donor["all"]["rules"]
    def packet(xs):
        return dict(format=FORMAT,rules=sorted(xs),links=[])
    sampled=Random("225/random-pair/"+str(key)).sample(pool,len(rules))
    result.update(sample=packet(sampled),first=packet(rules[:1]),second=packet(rules[1:]))
    require(joint["rules"]==result["flat"]["rules"] and not result["flat"]["links"]
            and len(rules)==len(result["single"]["rules"])<=2
            and all(entry in pool for entry in rules),"capacity mismatch")
    for p in result.values():
        unpack(p)
    return result


def receiver(packet,s,k,scene,tools):
    a=Individual225(stream=s,teacher_steps=0)
    a.start225(packet,observe=CUT)
    b=a.network222
    require(not b.block and all(not p.live and not p.samples and not p.parents
            for p in b.nodes.values()) and len(b.nodes)==len(packet["rules"]),"authority inherited")
    w,parts=world(k,scene,SIZE)
    line=[p for p in parts for _ in range(p.count)]
    prefix=pack([tick(a,w,part,tools) for part in line[:CUT]])
    require(not b.meter["starts"] and not b.stats["teacher_receipts"] and
            not b.stats["teacher_labels"] and not b.extra["high_votes"],"executed before release")
    return a,w,line,prefix


def simulate(spec,donor):
    k,scene,s,key=spec
    bundle=packets(donor,key)
    rows,aliases,prefixes={},{},{}
    names={}
    with monitored() as tools:
        for method in METHODS:
            packet=bundle[method]
            sig=jsonline(packet)
            if sig in names:
                aliases[method]=names[sig]
                continue
            names[sig]=method
            a,w,line,head=receiver(packet,s,k,scene,tools)
            prefixes[method]=head
            if method=="joint":
                g=a.network222
                warning=g.warning()
                evidence=[[i,h,*g.risk(i,h)] for i,p in g.nodes.items() if p.live and p.source
                          for h in (False,True)]
                # Bind the routing decision now, before simulating either outcome.
                aliases["alert"]="stop" if warning["flag"] else "open"
                for m in ("stop","open"):
                    b,v=clone(a,w)
                    b.mode225=b.network222.policy225="norisk225"
                    if m=="stop":
                        b.disable_external_votes()
                    rows[m]=main.follow(b,v,line,tools)
            rows[method]=main.follow(a,w,line,tools)
        require(prefixes.get("flat",prefixes["joint"])==prefixes["joint"],"edge prefix leak")
        require(not rows["stop"]["info"]["open"] and not rows[aliases.get("blank","blank")]["info"]["open"],
                "unexpected external permission")
        require(set(rows)|set(aliases)==set(PLANS) and not set(rows)&set(aliases),"missing arm")
        require(all(v["info"]["teacher"]==0 for v in rows.values()),"teacher")
        return dict(donor=donor,packets=bundle,history=prefixes,arms=rows,aliases=aliases,
                    warning=warning,evidence=evidence,routes=dict(tools[1]))


def file_for(folder,spec):
    return folder/(str(spec[0])+"_"+spec[1]+".jsonl.gz")


def worker(item):
    folder,seal,spec,donor=item
    path=file_for(folder,spec)
    if not path.exists():
        save_rows(path,[dict(seal=seal,spec=list(spec),result=simulate(spec,donor))])
    row,=load_rows(path)
    require(row["seal"]==seal and row["spec"]==list(spec) and row["result"]["donor"]==donor,
            "mismatched recipient")
    return row["spec"][0]


def collect(workers,available):
    seal=check()
    donors=donations()
    require(available or len(donors)==N,"run donor study first")
    folder=HERE/".runtime"/NAME/seal
    folder.mkdir(parents=True,exist_ok=True)
    jobs=[(folder,seal,s,donors[s[3]]) for s in specs() if s[3] in donors]
    require(jobs,"no donors")
    start=monotonic()
    with ProcessPoolExecutor(workers) as pool:
        fs=[pool.submit(worker,job) for job in jobs]
        for i,f in enumerate(as_completed(fs),1):
            f.result()
            if i%8==0 or i==len(jobs):
                print(i,len(jobs),round(monotonic()-start,1),flush=True)
    if len(jobs)==N*len(SCENES):
        out=HERE/(NAME+".jsonl.gz")
        save_rows(out,(next(load_rows(file_for(folder,s))) for s in specs()))
        print(out.name,digest(out))


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("command",choices=("pilot","freeze","run","available"))
    cli.add_argument("--workers",type=int,default=1)
    args=cli.parse_args()
    if args.command=="pilot":
        # Independent development donor, disjoint from every held-out donor.
        with monitored() as tools:
            a=Individual225(stream=32500031)
            w,parts=world(32500031,"pair",SIZE)
            for part in parts:
                for _ in range(part.count):
                    tick(a,w,part,tools)
            d={k:a.select225(k) for k in ("joint","flat","single","all","positive","blank")}
        r=simulate((32500097,"cycle",9911,32500031),d)
        print(len(d["joint"]["links"]),r["aliases"],r["warning"],r["arms"]["joint"]["info"]["joined"])
    elif args.command=="freeze":
        print(check(True))
    else:
        collect(args.workers,args.command=="available")
