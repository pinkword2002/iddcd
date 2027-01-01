"""Secondary treatment after the main relational comparison. New worlds only.

Allow only re-fitted children from the external pool to vote. Do not change
the frozen source selection, internal feedback, or the native pool.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from random import Random
from statistics import fmean
from pathlib import Path
from unittest.mock import patch
import json

import bench222 as b
from calibrate221 import calendar
from check218 import require
from data219 import HERE,digest,jsonline,load_rows,save_rows,save_json
from network222 import Network222
from physical221 import replay
from signals221 import cached
from stats220 import paired,resamples

FIRST, N = 32250000,16
ARMS=("child","native222","sham_child","adaptive222")
CASES=("pair","cycle","split","relay")
STEPS=2240
LOCK=HERE/"lineage_lock222.json"


class ChildNetwork(Network222):
    def eligible(self):
        # External roots can still learn, support differentiation and affect
        # which proposals survive. Only the first generation of locally
        # re-fitted two-condition expressions can supply an external vote.
        return [(w,p) for w,p in super().eligible() if not p.source or p.operation=="differentiated"]


def stamp():
    return dict(study=b.verify_lock(),files={f:digest(HERE/f) for f in
                ("lineage222.py","lineage_plan222.md","test_lineage222.py")})


def jobs():
    r=Random("222/descendants")
    for i in range(N):
        stream=r.getrandbits(64)
        for case in CASES:
            yield FIRST+i,case,stream


def trial(job):
    k,case,stream=job
    rows={}
    with cached():
        for m in ARMS:
            mode={"child":b.OWN,"sham_child":b.SHAM}.get(m,m)
            a=b.make(mode,stream)
            if m in ("child","sham_child"):
                a.network222=ChildNetwork(mode)
            with patch.object(b,"make",return_value=a):
                r=b.trial(k,case,stream,STEPS,mode)
            rows[m]=r
    require(rows["child"]["cut"]==rows[b.OWN]["cut"] and
            rows["child"]["export"]==rows[b.OWN]["export"],"pre-vote state differs")
    require(rows["child"]["cut"]["teacher_positive"]==rows["sham_child"]["cut"]["teacher_positive"],
            "wrong shuffled exposure")
    return dict(seed=k,case=case,stream=stream,rows=rows,lock=digest(LOCK) if LOCK.exists() else None)


def score(row):
    k,case,stream=row["seed"],row["case"],row["stream"]
    start,ticks,op,_=calendar(k,case,STEPS)
    before=ref=None
    out={}
    for arm in ARMS:
        r=row["rows"][arm]
        raw=replay(arm,r,start,ticks,op)
        if before is None:
            before=raw[:b.WARM*3]
        require(before==raw[:b.WARM*3],"unequal prefix",k,case)
        length=STEPS-b.WARM
        bits=raw[3*b.WARM:]
        high=sum(bool(q&16) for q in bits[2::3])
        require(high/length==r["post"]["S"],"post measure")
        move=bytes(q&7 for q in bits[::3])
        if ref is None:
            ref=move
        if arm in ("child","sham_child"):
            require(not r["cut"]["external_votes"] and
                    r["network"]["external_votes"]<=r["network"]["branch_votes"],
                    "illegal voter")
        out[arm]=(high,move!=ref,r["network"]["external_votes"])
    return out


def summarize(rows):
    data={m:[0]*N for m in ARMS}
    diff={m:0 for m in ARMS}
    votes={m:0 for m in ARMS}
    for expected,row in zip(jobs(),rows,strict=True):
        k,c,s=expected
        require(row["lock"]==digest(LOCK) and (row["seed"],row["case"],row["stream"])==expected,
                "lineage cohort")
        for m,(h,d,v) in score(row).items():
            data[m][k-FIRST]+=h
            diff[m]+=d
            votes[m]+=v
    den=(STEPS-b.WARM)*len(CASES)
    draw=resamples(N,32259044,50000)
    pairs={m:paired([(x-y)/den for x,y in zip(data["child"],data[m],strict=True)],draw,3,strict=True)
           for m in ARMS[1:]}
    return dict(worlds=N,actions=STEPS*N*len(ARMS)*len(CASES),
                S={m:fmean(data[m])/den for m in ARMS},changed=diff,votes=votes,pairs=pairs,
                attribution=all(pairs[m]["passed"] for m in (b.NATIVE,"sham_child")))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("command",choices=("lock","run","check","test"))
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--workers",type=int,default=1)
    opt=p.parse_args()
    if opt.command=="lock":
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,stamp())
        print(digest(LOCK))
    elif opt.command=="test":
        print(score(trial((32200305,"relay",4137))))
    else:
        require(json.loads(LOCK.read_bytes())==stamp(),"lineage protocol changed")
        path=opt.out/"lineage222.jsonl.gz"
        report=opt.out/"lineage222.json"
        if opt.command=="run":
            def batch(pool):
                for i,r in enumerate(pool.map(trial,jobs()),1):
                    if i%8==0:
                        print(i,len(CASES)*N,flush=True)
                    yield r
            require(not path.exists() and not report.exists(),"new output directory required")
            with ProcessPoolExecutor(opt.workers) as pool:
                save_rows(path,batch(pool))
        result=dict(archive=digest(path),lock=digest(LOCK),**summarize(load_rows(path)))
        if opt.command=="run":
            save_json(report,result)
        else:
            require(result==json.loads(report.read_text()),"changed lineage results")
        print(jsonline(result))
