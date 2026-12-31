"""CPU cost of a complete public-observation loop. Descriptive, not a policy score."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import process_time_ns
import json
import platform
import sys

from bench223 import NATIVE,OLD,OWN,WARM,make,require,lock as verify_lock
from calibrate221 import world
from scenarios221 import advance
from data219 import HERE,save_json,digest
from scenarios221 import enter
from signals221 import cached
from kernel223 import study_id
from state215 import encode_state

OUT=HERE/"cost223.json"
ARMS=(OLD,NATIVE,OWN,"rival223")
# Counterbalance the order of the four arms. Uses no formal study seeds.
FIXTURES=tuple((32300200+i,37+i,case,n) for i in range(4)
               for case,n in (("pair",2240),("wide48",3600)))


def run_one(seed,stream,case,n,arm):
    w,parts=world(seed,case,n)
    a=make(arm,stream)
    clocks=[0,0]
    hits=calls=0
    h=sha256()
    cut=None
    for segment in parts:
        enter(w,segment)
        for _ in range(segment.count):
            o,g=w.public,w.gaps
            phase=int(a.t>=WARM)
            begin=process_time_ns()
            cmd=a.decide(o,g)
            tokens=a.last["tokens"]
            pause=process_time_ns()
            r=advance(w,cmd,tokens,segment)
            back=process_time_ns()
            a.receive(r)
            clocks[phase]+=pause-begin+process_time_ns()-back
            calls+=a.last["calls"]
            hits+=int(any(r.intake))
            h.update(bytes((cmd,))+tokens.to_bytes(2,"little"))
            if a.t==WARM:
                cut=h.hexdigest()
    require(a.t==n,"bad meter")
    return dict(arm=arm,seed=seed,scene=case,steps=n,pre_ns=clocks[0],post_ns=clocks[1],
                before=cut,digest=h.hexdigest(),hits=hits,table_reads=calls,
                snapshot=len(encode_state(a)) if arm!="rival223" else None,
                labels=a.report222()["teacher_labels"])


def summary(rows):
    require(len(rows)==len(FIXTURES)*len(ARMS),"incomplete panel")
    for i,(seed,stream,case,n) in enumerate(FIXTURES):
        block=rows[4*i:4*i+4]
        offset=(i//2)%4
        require([r["arm"] for r in block]==list(ARMS[offset:]+ARMS[:offset]),"order")
        require(all(r["seed"]==seed and r["scene"]==case and r["steps"]==n and r["pre_ns"]>0 and r["post_ns"]>0
                    for r in block),"wrong measurement")
        require(len({r["before"] for r in block})==1,"prefix diverged")
    out={}
    for arm in ARMS:
        group=[r for r in rows if r["arm"]==arm]
        out[arm]=dict(total_us=median((r["pre_ns"]+r["post_ns"])/(1000*r["steps"]) for r in group),
            pre_us=median(r["pre_ns"]/(1000*WARM) for r in group),
            post_us=median(r["post_ns"]/(1000*(r["steps"]-WARM)) for r in group),
            labels=sum(r["labels"] for r in group),
            snapshot=median(r["snapshot"] for r in group) if arm!="rival223" else None)
    return out


if __name__=="__main__":
    ap=ArgumentParser()
    ap.add_argument("--run",action="store_true")
    ap.add_argument("--out",type=Path,default=OUT)
    opt=ap.parse_args()
    if opt.run:
        rows=[]
        with cached():
            # Short unmeasured warm-up of the sensory table for all methods.
            run_one(32300299,9,"pair",2240,OWN)
            for i,fixture in enumerate(FIXTURES):
                offset=(i//2)%4
                for arm in ARMS[offset:]+ARMS[:offset]:
                    rows.append(run_one(*fixture,arm))
                print(i+1,len(FIXTURES),flush=True)
        out=dict(registered=verify_lock(),source=digest(HERE/"cost223.py"),study=study_id(),
                 python=sys.version.split()[0],platform=platform.system(),machine=platform.machine(),
                 rows=rows,median=summary(rows))
        save_json(opt.out,out)
    else:
        out=json.loads(opt.out.read_text())
        require(out["registered"]==verify_lock() and out["source"]==digest(HERE/"cost223.py")
                and out["study"]==study_id() and out["median"]==summary(out["rows"]),"changed cost")
    print(out["median"])
