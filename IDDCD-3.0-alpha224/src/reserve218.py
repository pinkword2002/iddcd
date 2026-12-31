"""Post-hoc single-component ablation. Evaluate only the new arm in one process."""
from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from reference218 import bench218 as bench
from bench216 import pct
from audit217 import DEFINITIONS, require
from foresight218 import Timing218, LIMIT

HERE=Path(__file__).resolve().parent
LOCK={
    **DEFINITIONS,
    "reserve_plan218.md":"6e2416f044dde930454fce2dd955bb6330e931f45cbb6a78a62d7abc1bff3941",
    "reference218/bench218.py":"3e4b51923bb76e7171b42e944ec767a30229ce69557836f9068138e5c454bb85",
    "foresight218.py":"1bd9513fda7f006fd177ef506a17b16329281c250d0e6c3574e8e67bd4a20684",
    "mind218.py":"9e64a54259e51870d4d894efbf32ba6a3b500793bc83b89f3985fe21cd52ca09",
    "mind217.py":"fc5b09d20029fb327113cb294a0a0e6a435ff124b44ff5d400549abdd984dd8c",
    "benefit217.py":"9b73194b777d2c9f555f685e6646b985ae5fd735d9392c26b914c78ba231278a",
    "scenes217.py":"0340362062f89f158dc81a32e9dd8946d6b181c77c8e29549042e15893207d25",
}
SAMPLES=(("main218",1024,2189291),("longrun218",10000,2189292))
REPS,FAMILY=50000,5


def check_lock():
    for name,h in LOCK.items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==h,"changed source",name)
    require(LIMIT==4 and bench.WINDOW==6 and len(bench.SCENES)==5,"design drift")


@contextmanager
def mask_reserve():
    """Restore credit before open(), even when a proposal raises. No patch on receipts."""
    original=Timing218.proposal
    stats=dict(offers=[0]*LIMIT,positive=[0]*LIMIT,credit=0.)
    def masked(self,**kw):
        prior=self.credit_price
        try:
            self.credit_price=0.
            z=original(self,**kw)
        finally:
            self.credit_price=prior
        used=kw["used"]
        require(kw["mode"]==bench.OWN and z["reserve"]==0.
                and z["opportunity"]==z["route_price"],"wrong mask")
        require(stats["credit"]==prior,"credit accumulation interrupted")
        stats["offers"][used]+=1
        stats["positive"][used]+=int(prior*used/(LIMIT-used)>0.)
        stats["credit"]=.92*prior+.08*max(0.,z["net"])
        return z
    with patch.object(Timing218,"proposal",masked):
        yield stats


def trajectory(seed,scene,stream,n):
    with mask_reserve() as stats:
        data=bench.trajectory(seed,scene,bench.OWN,stream,n)
    return dict(seed=seed,scene=scene,stream=stream,steps=n,result=data,stats=stats)


def validate(row,job,n):
    require((row["seed"],row["scene"],row["stream"],row["steps"])==(*job[:3],n),
            "wrong reserve pair")
    d,x=row["result"],row["stats"]
    bench.validate(bench.OWN,d,n)
    require(x["credit"]==d["timing"]["credit_price"] and
            len(x["offers"])==len(x["positive"])==LIMIT and
            sum(x["offers"])==d["timing"]["invited"] and x["positive"][0]==0 and
            all(0<=p<=v for p,v in zip(x["positive"],x["offers"])),"reserve audit")


def simulate(path):
    lines=[]
    for long,(name,n,_) in enumerate(SAMPLES):
        jobs=bench.jobs(bool(long))
        for i,job in enumerate(jobs,1):
            row=trajectory(*job[:3],n)
            validate(row,job,n)
            lines.append(json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False))
            if i%10==0:
                print("reserve",name,i,len(jobs),flush=True)
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")


def load_reserve(path):
    rows=[json.loads(x) for x in path.read_bytes().splitlines()]
    jobs=[(job,n) for j,(_,n,_) in enumerate(SAMPLES) for job in bench.jobs(bool(j))]
    for row,(job,n) in zip(rows,jobs,strict=True):
        validate(row,job,n)
    return rows


def paired(pairs,n,draw_seed,reps=REPS):
    width=len(bench.SCENES)
    size,extra=divmod(len(pairs),width)
    require(not extra and size>1,"missing scene")
    rng=Random(draw_seed)
    draws=[bytes(rng.randrange(size) for _ in range(size)) for _ in range(reps)]
    out={}
    for f in (bench.FIELDS if n==10000 else bench.FIELDS[:2]):
        key,scale=("high",n) if f=="severe" else (f,1)
        x=[fsum(a[key]-b[key] for a,b in pairs[i:i+width])/(scale*width)
           for i in range(0,len(pairs),width)]
        means=sorted(fsum(map(x.__getitem__,ids))/size for ids in draws)
        q=[pct(means,.025/FAMILY),pct(means,1.-.025/FAMILY)]
        out[f]=dict(mean=fmean(x),ci=[q[0],q[-1]],lower=sum(y<0 for y in x),
                    equal=sum(y==0 for y in x),higher=sum(y>0 for y in x),
                    passed=q[-1]<0 if f=="gap" else q[-1]<=bench.THRESHOLD[f])
    return out


def summarize(rows,source,long):
    name,n,draw_seed=SAMPLES[long]
    raw=(source/(name+".jsonl")).read_bytes()
    pairs=[]
    for row,line,job in zip(rows,raw.splitlines(),bench.jobs(long),strict=True):
        d=json.loads(line)
        require((d["seed"],d["scene"],d["stream"])==job[:3],"unpaired primary row")
        original=d["arms"][bench.OWN]
        bench.validate(bench.OWN,original,n)
        pairs.append((row["result"],original))
    groups={}
    for i,arm in enumerate(("without_reserve",bench.OWN)):
        data=[p[i] for p in pairs]
        groups[arm]={f:fmean(x[f] for x in data) for f in bench.FIELDS}
        groups[arm].update(cross=sum(x["cross"] for x in data),reads=sum(x["reads"] for x in data),
                           invitations=sum(x["timing"]["invited"] for x in data))
    return dict(source_sha256=sha256(raw).hexdigest(),steps=n,worlds=len(pairs),
                draw_seed=draw_seed,groups=groups,tests=paired(pairs,n,draw_seed),
                positive=sum(sum(r["stats"]["positive"]) for r in rows),
                same_actions=sum(a["actions"]==b["actions"] for a,b in pairs),
                same_assignments=sum(a["signals"]==b["signals"] for a,b in pairs))


def report(rows,path,source):
    mid=len(bench.jobs(False))
    short=summarize(rows[:mid],source,False)
    long=summarize(rows[mid:],source,True)
    results=[z["passed"] for block in (short,long) for z in block["tests"].values()]
    require(len(results)==FAMILY,"wrong endpoint count")
    return dict(reps=REPS,family=FAMILY,plan_sha256=LOCK["reserve_plan218.md"],
                reserve_sha256=sha256(path.read_bytes()).hexdigest(),
                main=short,longrun=long,all_passed=all(results))


def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=HERE)
    ap.add_argument("--source",type=Path,help="directory of original JSONL rows, defaults to --out")
    group=ap.add_mutually_exclusive_group()
    for mode in ("--simulate-only","--summarize","--check"):
        group.add_argument(mode,action="store_true")
    args=ap.parse_args()
    check_lock()
    path=args.out/"reserve218.jsonl"
    dest=args.out/"reserve218.json"
    if not (args.summarize or args.check):
        args.out.mkdir(parents=True,exist_ok=True)
        simulate(path)
    rows=load_reserve(path)
    print("verified",len(rows),"trajectories",sum(r["steps"] for r in rows),"ticks")
    if args.simulate_only:
        return
    result=report(rows,path,args.source or args.out)
    data=json.dumps(result,allow_nan=False,sort_keys=True,indent=2)+"\n"
    if args.check:
        require(dest.read_text(encoding="utf-8")==data,"different summary")
    else:
        dest.write_text(data,encoding="utf-8")
    print("all passed",result["all_passed"])


if __name__=="__main__":
    main()
