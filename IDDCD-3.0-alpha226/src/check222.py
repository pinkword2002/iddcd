"""Independent clock/physics replay and optional full policy rerun for each row.

Use integer-form physical221 and check218, not the decision environment, to
reconstruct movements, true intake, masked records, rolling bills and outcomes.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
from itertools import zip_longest
import json

from bench222 import (STUDY,DATA,OWN,NATIVE,OLD,SHAM,MODES,TRANSFER,WARM,
                      verify_lock,compare,specs,simulate,source_for)
from calibrate221 import calendar
from check218 import require,physical
from data219 import HERE,digest,load_rows,save_json,jsonline
import physical221 as replay

CHECK = HERE/"replay222.json"


def row_check(job):
    sample,spec,row=job
    group,k,case,stream,n,arms=spec
    start,ticks,op,clock=calendar(k,case,n)
    require(clock==row["calendar"] and len(ticks)==n,"wrong calendar",spec)
    cut=0 if group=="transfer" else WARM
    compare(row["arms"],n,group,case)
    votes=0
    for arm in arms:
        saved=row["arms"][arm]
        flags=replay.decode(saved["masks"],n) if "masks" in saved else None
        require((flags is not None)==(arm in MODES+TRANSFER),"unaccounted planning flags")
        previous={}
        masked=[0,0]
        end=[cut-1]*6
        last=hitcount=paid=longest=individual=cap=high=0
        total=fee=0.
        def observe(state,tick,i,action,tokens):
            nonlocal last,hitcount,paid,longest,individual,cap,high,total,fee
            if flags:
                bits=int.from_bytes(flags[3*i:3*i+3],"little")
                require(bits<2**20 and (not bits or i>=cut),"bad mask")
                while bits:
                    s=(bits & -bits).bit_length()-1
                    require(s in previous and previous[s][1]+1<i,"fabricated service")
                    masked[int(previous[s][0]!=tick[2][s])] += 1
                    bits &= bits-1
            out=physical(state,tick,i,action,tokens)
            new,d,h,hit,_,price,_,_=out
            if hit:
                previous[state[0]]=(tick[2][state[0]],i)
            if i>=cut:
                for j,value in enumerate(new[1]):
                    if value<.75:
                        end[j]=i
                    individual=max(individual,i-end[j])
                if not h:
                    end[5]=i
                longest=max(longest,i-end[5])
                last+=int(h and i>=(n+cut)//2)
                total+=d
                high+=h
                hitcount+=hit
                cap+=int(max(new[1])>=1.)
                paid+=action==6
                fee+=price
            return out
        with patch.object(replay,"physical",observe):
            replay.replay(arm,saved,start,ticks,op)
        denom=n-cut
        check=dict(n=denom,D=total/denom,S=high/denom,C=cap/denom,Y=individual,L=longest,
                   fees=fee,paid=paid,hits=hitcount,late=last/(denom//2))
        require(set(check)==set(saved["post"]) and all(replay.same(x,saved["post"][f])
                for f,x in check.items()),"wrong post-withdrawal outcome",spec,arm)
        if flags:
            r=saved["network"]
            require([saved["masked_valid"],saved["masked_stale"]]==masked and
                    r["masked"]==sum(masked) and r["raw_labels"]==0 and not r["teacher_live"]
                    and r["peak"]<=20 and saved["cut"]["votes"]==0,"wrong mask ledger")
            for f in ("teacher_receipts","teacher_calls","teacher_labels","teacher_positive"):
                require(r[f]==saved["cut"][f],"continued support")
            if arm==NATIVE or arm in TRANSFER:
                require(not r["teacher_labels"] and not r["teacher_receipts"],"teacher unexpected")
            votes+=sum(masked)
    if sample:
        rebuilt=simulate(spec,row["source"])
        require(jsonline(dict(rebuilt,lock=row["lock"]))==jsonline(row),
                "controller replay mismatch",group,k,case)
    return (len(arms),len(arms)*n,votes,int(sample),len(arms)*n if sample else 0)


def valid(path):
    lock=verify_lock()
    sources={}
    for sp,row in zip_longest(specs(),load_rows(path)):
        require(sp and row and row["lock"]==lock and set(row["arms"])==set(sp[5]) and
                tuple(row[k] for k in ("group","seed","case","stream","steps"))==sp[:5],
                "lost, permuted or reused row")
        if sp[0]=="relation" and sp[2]=="pair":
            sources[sp[1]]=row
        if sp[0]=="transfer":
            require(row["source"]==source_for(sources,sp[1]),"transplant changed")
        else:
            require(row["source"] is None,"unexpected outside record")
        yield sp,row


def run(path,workers,mode):
    def chosen(sp):
        return mode=="all" or mode=="sample" and sp[1]==STUDY[sp[0]][0]
    sums=[0]*5
    count=0
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for count,r in enumerate(pool.map(row_check,((chosen(sp),sp,row) for sp,row in valid(path))),1):
            for j,x in enumerate(r):
                sums[j]+=x
            if count%32==0:
                print("checked",count,flush=True)
    return dict(lock=verify_lock(),archive=digest(path),rows=count,trajectories=sums[0],
                physical_steps=sums[1],masks=sums[2],policy_rows=sums[3],policy_steps=sums[4],mode=mode)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--workers",type=int,default=3)
    cli.add_argument("--data",type=Path,default=DATA)
    cli.add_argument("--policy",choices=("none","sample","all"),default="sample")
    cli.add_argument("--save",type=Path)
    opt=cli.parse_args()
    result=run(opt.data,opt.workers,opt.policy)
    if opt.save:
        save_json(opt.save,result)
    elif opt.policy=="sample" and CHECK.exists():
        require(result==json.loads(CHECK.read_text()),"manifest mismatch")
    print(jsonline(result))
