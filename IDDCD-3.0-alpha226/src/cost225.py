"""Process CPU of policy+scheduler and canonical snapshot size, with no trial observers."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import process_time_ns
import json
import platform

from bench225 import check,init,FULL,BASE,NATIVE,DIRECT,CUT
from rival225 import Rival225
from calibrate221 import world
from data219 import HERE,save_json,digest,jsonline
from kernel225 import study_id
from lab225 import require
from scenarios221 import enter,advance
from signals221 import cached
from state215 import encode_state

OUT=HERE/"cost225.json"
POLICIES=(FULL,BASE,NATIVE,*DIRECT)
PANEL=tuple((32500040+i,2250+i,kind) for i in range(len(POLICIES)) for kind in ("pair","relay"))
N=2240


def rotation(j):
    i=j//2
    return POLICIES[i:]+POLICIES[:i]


def measure(seed,stream,case,m):
    w,parts=world(seed,case,N)
    a=Rival225(714,stream=stream,rule=m) if m in DIRECT else init(m,stream)
    used=[0,0]
    charges=calls=0
    h=sha256()
    for part in parts:
        enter(w,part)
        for _ in range(part.count):
            obs,gaps=w.public,w.gaps
            post=int(a.t>=CUT)
            start=process_time_ns()
            cmd=a.decide(obs,gaps)
            fee=a.last["tokens"]
            end=process_time_ns()
            rec=advance(w,cmd,fee,part)
            resume=process_time_ns()
            a.receive(rec)
            used[post]+=end-start+process_time_ns()-resume
            h.update(bytes((cmd,))+fee.to_bytes(2,"little"))
            if post:
                charges+=fee
                calls+=a.last["calls"]
            if a.t==CUT:
                anchor=h.hexdigest()
    require(a.t==N,"episode incomplete")
    return dict(method=m,world=seed,case=case,ns=used,anchor=anchor,path=h.hexdigest(),
                state_bytes=len(encode_state(a)) if m not in DIRECT else None,
                post_charges=charges,post_calls=calls,teacher=a.report222()["teacher_labels"])


def analyze(rows):
    width=len(POLICIES)
    require(len(rows)==width*len(PANEL),"missing measurement")
    for i,(seed,stream,case) in enumerate(PANEL):
        group=rows[i*width:(i+1)*width]
        require(tuple(r["method"] for r in group)==rotation(i) and
            len({r["anchor"] for r in group})==1 and all(r["world"]==seed
            and r["case"]==case and min(r["ns"])>0 and
            (r["state_bytes"] is None)==(r["method"] in DIRECT) for r in group),
            "unmatched order, cost, or prefix")
        require(len({r["teacher"] for r in group if r["method"]!=NATIVE})==1
                and all(not r["teacher"] for r in group if r["method"]==NATIVE),"exposure")
    def group(m):
        return [r for r in rows if r["method"]==m]
    def summary(m):
        g=group(m)
        return dict(pre_us=median(v["ns"][0]/CUT/1000 for v in g),
                post_us=median(v["ns"][1]/(N-CUT)/1000 for v in g),
                total_us=median(sum(v["ns"])/N/1000 for v in g),
                ratio225=median(a["ns"][1]/z["ns"][1] for a,z in zip(group(FULL),g,strict=True)),
                state_bytes=None if m in DIRECT else median(r["state_bytes"] for r in g),
                total_charges=sum(v["post_charges"] for v in g),
                total_calls=sum(v["post_calls"] for v in g))
    return {m:summary(m) for m in POLICIES}


def measure_all(out):
    require(not out.exists(),"select a fresh output file")
    records=[]
    with cached():
        measure(32500046,2261,"pair",FULL)
        for i,s in enumerate(PANEL):
            for method in rotation(i):
                records.append(measure(*s,method))
            print(i+1,len(PANEL),flush=True)
    save_json(out,dict(study=study_id(),design=check(),source=digest(HERE/"cost225.py"),
                  python=platform.python_version(),machine=platform.machine(),system=platform.system(),
                  timer="process_time_ns",scope="decide+receive, no world, journaling or research observers",
                  steps=N,episodes=len(records),rows=records,median=analyze(records)))


def verify(path=OUT):
    r=json.loads(path.read_bytes())
    require(r["study"]==study_id() and r["design"]==check() and r["source"]==digest(HERE/"cost225.py")
            and r["steps"]==N and r["median"]==analyze(r["rows"]),"cost report")
    return r["median"]


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--run",action="store_true")
    cli.add_argument("--out",type=Path,default=OUT)
    args=cli.parse_args()
    if args.run:
        measure_all(args.out)
    print(jsonline(verify(args.out)))
