"""Closed-loop policy competition. Logs are written by an observer after receipt."""
from argparse import ArgumentParser
from base64 import b64encode
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum,isclose
from pathlib import Path
from random import Random
from statistics import fmean
import zlib

import bench218 as old
from bench216 import check,pct
from data219 import HERE,save_rows,save_json,load_rows,digest
from mind219 import Individual219,MODES
from prev212 import SITES212
from rival219 import Rival219
from scenes217 import SCENES

OWN="adaptive219"
EXTERNAL=("adaptive218","adaptive217","passive218","rival218","rival219","shadow")
INTERNAL=("passive219","legacy219","fixed219","info219","first219","offline219","routeoff219")
ARMS=(OWN,)+EXTERNAL+INTERNAL
SEEDS=(tuple(range(2191000,2191064)),tuple(range(2193000,2193064)))
REPS=50000
INDEX={s:j for j,s in enumerate(SITES212)}

def plans(long=False):
    rng=Random(2199512 if long else 2199511)
    return [(k,s,rng.getrandbits(64),10000 if long else 1024) for k in SEEDS[int(long)] for s in SCENES]

def draws(n,seed,reps=REPS):
    rng=Random(seed)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(reps)]

def bounds(values,rows,count,denom=None):
    if denom is not None:
        y=sorted(fsum(values[i] for i in r)/d for r,d in zip(rows,denom,strict=True))
    else:
        y=sorted(fsum(values[i] for i in r)/len(values) for r in rows)
    return [pct(y,.025/count),pct(y,1.-.025/count)]

def make(mode,stream):
    if mode in MODES:
        return Individual219(714,mode,stream=stream)
    if mode=="rival219":
        return Rival219(714)
    return old.make(mode,stream)

class Observer:
    def __init__(self,mode):
        self.lanes=[bytearray() for _ in range(4)]
        self.mode=mode
        self.live={}
        self.new=mode in MODES
        self.next=0
        self.individual=[0]*5
        self.calls=0
        self.cost=0.
        self.n_options=0
        self.trace=sha256()

    def collect(self,n,a,o,r,cmd,z,*,signal,high,reads):
        tokens=z["tokens"]
        check(0<=reads<=7 and 0<=tokens<=256 and n==len(self.lanes[0])+1,"lane overflow")
        self.lanes[0].append(cmd)
        self.lanes[1].append(tokens&255)
        self.lanes[2].append(high|(reads<<1)|(signal<<4)|((tokens>>8)<<7))
        self.lanes[3].append(INDEX[r.site]|(int(any(r.intake))<<5)|
                             (int(z["kind"]=="trial")<<6)|(int(o.ready)<<7))
        for j,gap in enumerate(r.gaps):
            self.individual[j]+=int(gap>=.75)
        if not self.new:
            return
        decision=a._choice219
        check((decision is not None)==(signal in (2,4)),"invalid joint offer")
        if decision is not None:
            v=decision
            ix=v["index"]
            z=a._choice218
            check(v["count"]==len(v["options"])<=2 and 0<=ix<v["count"] and
                  v["target"]==v["options"][ix]["target"]==z["target"] and
                  v["chosen"]==(signal==4) and v["p"]==z["p"] and
                  0.<=v["p_change"]<=1. and v["start"]==n,"malformed forecast")
            if self.mode in ("first219","legacy219"):
                check(ix==0,"not first")
            if self.mode=="fixed219":
                check(v["p"]==.5,"not a fixed probability")
            if self.mode=="offline219":
                check(v["correction"]==0. and v["p"]==v["p0"],"active learning under deletion")
            if self.mode not in ("legacy219","first219"):
                basis="information" if self.mode=="info219" else "score"
                check(v[basis]==max(q[basis] for q in v["options"]),"incorrect ranking")
            self.live[n]=v
            self.calls+=1
            self.cost+=abs(v["p"]-v["p0"])
            self.n_options+=v["count"]
            self.trace.update(repr((n,ix,v["p_change"],v["p"],v["gain"],v["score"])).encode())
        out=a.feedback219.last
        v=self.live.pop(n-11,None)
        check((out is None)==(v is None),"late feedback")
        if out is not None:
            l=a.benefit.last
            prop=v["p"]
            a1=v["chosen"]
            score=v["m1"]-v["m0"]+(l["reward"]-(v["m1"] if a1 else v["m0"]))/(prop if a1 else prop-1.)
            check(out["start"]==n-11 and out["stop"]==n and out["chosen"]==a1 and
                  isclose(out["score"],score,rel_tol=0.,abs_tol=3.e-13),"score drift")
        self.next=a

    def finish(self,row):
        check(sha256(self.lanes[0]).hexdigest()==row["actions"] and
              sha256(bytes((b>>4)&7 for b in self.lanes[2])).hexdigest()==row["signals"],
              "observer drift")
        row.update(severe_by_need=self.individual)
        if self.new:
            out=self.next.progress219()
            check(out["invited"]==self.calls==row["timing"]["invited"] and
                  self.cost==out["probability_shift"] and
                  out["pending"]==len(self.live) and out["cells"]<=8,"progress drift")
            row.update(progress219=out,forecast_hash=self.trace.hexdigest(),options=self.n_options)
        return b64encode(zlib.compress(b"".join(self.lanes),6)).decode("ascii")

def trial(job):
    seed,scene,stream,n=job
    records={}; ledger={}
    for m in ARMS:
        log=Observer(m)
        data=old.trajectory(seed,scene,m,stream,n,factory=make,observer=log)
        ledger[m]=log.finish(data)
        records[m]=data
    return dict(seed=seed,scene=scene,stream=stream,arms=records,ledger=ledger)

def validate(r,n):
    check(set(r["arms"])==set(r["ledger"])==set(ARMS),"arm set")
    for m,v in r["arms"].items():
        old.validate("adaptive218" if m in MODES else m,v,n)
        check(all(u<=v["high"] for u in v["severe_by_need"]) and
              sum(v["severe_by_need"])>=v["high"],"severe occupancy")
        if m in MODES:
            a=v["progress219"]
            check(a["completed"]+a["pending"]==a["invited"]==v["timing"]["invited"]
                and a["pending"]<=2 and a["completed"]==v["timing"]["completed"] and
                a["cancelled"]==0 and a["authorized"]==v["cross"] and
                0<=a["second_authorized"]<=a["second"]<=a["alternatives"]<=a["invited"] and
                a["invited"]+a["alternatives"]==v["options"] and
                a["probability_shift"]==v["timing"]["probability_shift"],"219 accounting")
            if m=="passive219":
                check(a["invited"]==v["cross"]==0,"checks off")
        if m=="rival219":
            check(v["cross"]==v["reads"]==v["paid"]==0,"competitor overspent")

def summarize(rows,long=False):
    xs=plans(long); n=xs[0][-1]; seeds=SEEDS[int(long)]
    by={}
    for r,(k,s,stream,_) in zip(rows,xs,strict=True):
        check((r["seed"],r["scene"],r["stream"])==(k,s,stream),"unpaired trajectory")
        validate(r,n)
        by[k,s]=r["arms"]
    boot=draws(len(seeds),2199992 if long else 2199991)
    fields=("gap","severe","longest") if long else ("gap","severe")
    tests={}
    for family in (EXTERNAL,INTERNAL):
        for m in family:
            result=tests[m]={}
            for f in fields:
                key,scale=("high",n) if f=="severe" else (f,1)
                d=[fsum(by[k,s][OWN][key]-by[k,s][m][key] for s in SCENES)/
                   (len(SCENES)*scale) for k in seeds]
                ci=bounds(d,boot,len(fields)*len(family))
                result[f]=dict(mean=fmean(d),interval=ci,passed=ci[1]<0 if f=="gap" else
                               ci[1]<=old.THRESHOLD[f],lower=sum(v<0 for v in d),
                               equal=sum(v==0 for v in d),higher=sum(v>0 for v in d))
    meets={m:all(z["passed"] for z in test.values()) for m,test in tests.items()}
    passed=[z["passed"] for m in EXTERNAL for z in tests[m].values()]
    table=old.mean_table(rows,ARMS,long)
    for label,summary in table.items():
        for mode,q in summary.items():
            groups=[r["arms"][mode] for r in rows if label=="all" or r["scene"]==label]
            q["severe_by_need"]=[fmean(r["severe_by_need"][j] for r in groups)/n for j in range(5)]
            if mode in MODES:
                counts=("invited","authorized","second","alternatives","completed",
                        "pending","second_authorized","probability_shift")
                q["counts"]={f:fsum(r["progress219"][f] for r in groups) for f in counts}
    return dict(arms=list(ARMS),seeds=len(seeds),steps=n,worlds=len(rows),
                actions=n*len(rows)*len(ARMS),means=table,comparisons=tests,meets=meets,
                external_all=all(passed),external_passed=sum(passed),external_total=len(passed))

def name(long):
    return "longrun219" if long else "main219"

def load(out,long):
    return list(load_rows(Path(out)/(name(long)+".jsonl.gz")))

def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--long",action="store_true")
    p.add_argument("--recount",action="store_true")
    op=p.parse_args()
    tag=name(op.long)
    if op.recount:
        rows=load(op.out,op.long)
    else:
        jobs=plans(op.long)
        rows=[]
        # Split long experiments into individually verifiable checkpoints. The
        # build digest prevents automatic reuse after a source or policy change.
        sources=sorted(list(HERE.glob("*.py"))+[HERE/"prior219.json"])
        key=sha256("".join(digest(x) for x in sources if not
                   x.name.startswith(("test_","verify","audit219","logic219","couple219"))).encode()).hexdigest()
        tmp=op.out/".runtime"/tag/key
        kept={}; missing=[]
        for i,job in enumerate(jobs):
            path=tmp/f"{i}.jsonl.gz"
            if path.exists():
                [item]=load_rows(path)
                validate(item,job[3])
                check((item["seed"],item["scene"],item["stream"])==job[:3],"cache mismatch")
                kept[i]=item
            else:
                missing.append(i)
        with ProcessPoolExecutor(max_workers=op.jobs) as pool:
            for i,row in zip(missing,pool.map(trial,[jobs[j] for j in missing]),strict=True):
                save_rows(tmp/f"{i}.jsonl.gz",[row])
                kept[i]=row
                if len(kept)%5==0:
                    print(tag,len(kept),len(jobs),flush=True)
        rows=[kept[i] for i in range(len(jobs))]
        save_rows(op.out/(tag+".jsonl.gz"),rows)
    summary=summarize(rows,op.long)
    if op.recount:
        check(json.loads((op.out/(tag+".json")).read_bytes())==summary,"statistics")
    else:
        save_json(op.out/(tag+".json"),summary)
    print(tag,summary["actions"],summary["external_passed"],summary["external_total"])

if __name__=="__main__":
    main()
