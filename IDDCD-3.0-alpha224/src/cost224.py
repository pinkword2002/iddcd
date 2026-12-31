"""Actor CPU and storage costs in development worlds only. Descriptive results."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import process_time_ns
import json
import platform

from bench224 import CUTOFF,PRIMARY,OWN,RIVAL,agent,verify_lock,require
from calibrate221 import world
from data219 import HERE,save_json,digest,jsonline
from kernel224 import study_id
from scenarios221 import enter,advance
from signals221 import cached
from state215 import encode_state

OUT=HERE/"cost224.json"
ARMS=PRIMARY[:5]
PANEL=tuple((32400020+i,2240+i,scene) for i in range(len(ARMS)) for scene in ("pair","relay"))
N=2240


def order(i):
    pos=i//2
    return ARMS[pos:]+ARMS[:pos]


def measure(seed,stream,scene,arm):
    env,schedule=world(seed,scene,N)
    actor=agent(arm,stream,None)
    used=[0,0]
    fees=calls=0
    h=sha256()
    first=None
    for part in schedule:
        enter(env,part)
        for _ in range(part.count):
            obs,gaps=env.public,env.gaps
            after=int(actor.t>=CUTOFF)
            begin=process_time_ns()
            cmd=actor.decide(obs,gaps)
            charge=actor.last["tokens"]
            pause=process_time_ns()
            r=advance(env,cmd,charge,part)
            again=process_time_ns()
            actor.receive(r)
            finish=process_time_ns()
            used[after]+=pause-begin+finish-again
            h.update(bytes((cmd,))+charge.to_bytes(2,"little"))
            if actor.t==CUTOFF:
                first=h.hexdigest()
            if after:
                fees+=charge
                calls+=actor.last["calls"]
    s=actor.report224() if arm==OWN else {}
    require(actor.t==N and first,"incomplete meter")
    return dict(arm=arm,world=seed,scene=scene,ns=used,prefix=first,end=h.hexdigest(),
        encoded=None if arm==RIVAL else len(encode_state(actor)),post_fees=fees,post_calls=calls,
        labels=actor.report222()["teacher_labels"],
        preview=s.get("previews",0),abstained=s.get("abstained",0),
        offers=s.get("starts",0),full=s.get("class_all",0))


def summary(rows):
    n=len(ARMS)
    require(len(rows)==n*len(PANEL),"missing timing rows")
    for i,(seed,stream,scene) in enumerate(PANEL):
        group=rows[i*n:(i+1)*n]
        require(tuple(r["arm"] for r in group)==order(i) and len({r["prefix"] for r in group})==1,
                "unmatched order or prefix")
        require(all(r["world"]==seed and r["scene"]==scene and min(r["ns"])>0 and
                (r["encoded"] is None)==(r["arm"]==RIVAL) for r in group),"measurement")
        require(len({r["labels"] for r in group if r["arm"]!="native222"})==1,
                "unequal exposure")
    def profile(arm):
        sample=[r for r in rows if r["arm"]==arm]
        own=[r for r in rows if r["arm"]==OWN]
        return dict(pre_us=median(r["ns"][0]/CUTOFF/1000. for r in sample),
            post_us=median(r["ns"][1]/(N-CUTOFF)/1000. for r in sample),
            ratio_of_224_to_arm=median(a["ns"][1]/r["ns"][1] for a,r in zip(own,sample,strict=True)),
            total_us=median(sum(r["ns"])/N/1000. for r in sample),
            state_bytes=median(r["encoded"] for r in sample) if arm!=RIVAL else None,
            **{k:sum(r[k] for r in sample)
                for k in ("labels","preview","abstained","offers","post_fees","post_calls","full")})
    return {arm:profile(arm) for arm in ARMS}


def verify(path=OUT):
    out=json.loads(path.read_bytes())
    require(out["study"]==study_id() and out["design"]==verify_lock() and
        out["source"]==digest(HERE/"cost224.py") and out["median"]==summary(out["rows"]),
        "corrupt measurement")
    return out["median"]


def calculate(path):
    require(not path.exists(),"use a fresh destination")
    table=[]
    with cached():
        measure(32400026,2249,"pair",OWN)
        for i,case in enumerate(PANEL):
            for arm in order(i):
                table.append(measure(*case,arm))
            print(i+1,len(PANEL),flush=True)
    save_json(path,dict(study=study_id(),design=verify_lock(),source=digest(HERE/"cost224.py"),
        python=platform.python_version(),machine=platform.machine(),system=platform.system(),
        timer="process_time_ns",steps=N,rows=table,median=summary(table)))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--run",action="store_true")
    p.add_argument("--out",type=Path,default=OUT)
    opt=p.parse_args()
    if opt.run:
        calculate(opt.out)
    print(jsonline(verify(opt.out)))
