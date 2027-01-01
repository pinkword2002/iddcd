"""Replay compressed ledgers using the independent physical laws from check218.

Only the Python standard library. No experiment runner, simulator or agent
is loaded. Absolute times are reconstructed using each public seed.
"""
from argparse import ArgumentParser
from base64 import b64decode
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import zlib

from check218 import calendar, physical, same, require, SCENES
from data219 import load_rows,save_json,digest
from random import Random

MAIN=("adaptive219","adaptive218","adaptive217","passive218","rival218","rival219","shadow",
      "passive219","legacy219","fixed219","info219","first219","offline219","routeoff219")
AUX=("full","single","rate")
OVERRIDE=tuple(a for a in MAIN+AUX if a.endswith("219") and a!="rival219" or a in AUX)

HERE=Path(__file__).resolve().parent


def lanes(blob,n):
    decoder=zlib.decompressobj()
    data=decoder.decompress(b64decode(blob,validate=True),4*n+1)
    require(decoder.eof and not decoder.unused_data and len(data)==4*n,"corrupt trajectory")
    return [data[i*n:i*n+n] for i in range(4)]


def peak(x):
    require(len(x)>=32,"truncated")
    value=bound=sum(x[:32])
    for y,z in zip(x[32:],x):
        value+=y-z
        if value>bound:
            bound=value
    return bound


def rebuild(context,arm,ref,blob):
    state,clock=context
    n=len(clock)
    cmds,lo,info,stations=lanes(blob,n)
    sig=bytes((x>>4)&7 for x in info)
    require(sha256(cmds).hexdigest()==ref["actions"] and sha256(sig).hexdigest()==ref["signals"],
            arm,"action or intention")
    reads=bytes((x>>1)&7 for x in info)
    checks=bytes(x==4 for x in sig)
    fees=bytes(x==6 for x in cmds)
    require([peak(x) for x in (fees,reads,checks)]==ref["peak_budget"],arm,"rolling peaks")
    require(sum(reads)==ref["reads"] and sum(checks)==ref["cross"] and sum(fees)==ref["paid"],
            arm,"resource ledger")
    if arm in (*OVERRIDE,"adaptive217","adaptive218","passive218"):
        require(max(sig)<=4 and bytes(x==3 for x in sig)==reads and
                sig.count(4)+sig.count(2)==ref["progress"]["offered"]["cross"] and
                sig.count(3)+sig.count(1)==ref["progress"]["offered"]["recall"],
                "intention ledger")
    total=charge=high=hits=longest=run=miss=tokens=moves=0
    debt=[0.]*5
    helpful=excess=overflow=demand=0.
    by_need=[0.]*5
    severe=[0]*5
    subloss=subhigh=0
    last=-6
    for i,(action,tick) in enumerate(zip(cmds,clock,strict=True)):
        b=info[i]
        nt=lo[i]+((b>>7)<<8)
        tokens+=nt
        station=state[0]
        ready=state[2][station]<=i
        trial=state[3]<0
        if sig[i] in (2,4):
            require(i>0 and stations[i-1]&96==64 and (stations[i-1]&31)==station and
                    (sig[i]!=4 or action in (1,2,3)),"not after failed service")
            if arm.endswith("218") or arm in OVERRIDE:
                require(i-last>=6,arm,"overlapping timing windows")
                last=i
        before=state[1]
        state,gap,h,hit,closed,fee,delivery,cost=physical(state,tick,i,action,nt)
        # Account for both boundaries. Surplus service is wasted; the upper
        # cap can hide extra need growth without any actual relief.
        for j in range(5):
            inc=tick[4][j]+cost[j]
            room=before[j]+inc
            used=min(room,delivery[j])
            demand+=inc
            helpful+=used
            by_need[j]+=used
            excess+=delivery[j]-used
            overflow+=max(0.,room-delivery[j]-1.)
        expected=station+32*hit+64*trial+128*ready
        if expected!=stations[i] or h!=(b&1):
            raise AssertionError((arm,i,expected,stations[i],h,b&1))
        charge+=fee
        total+=gap
        subloss+=gap
        high+=h
        subhigh+=h
        run=run+1 if h else 0
        longest=max(longest,run)
        hits+=hit
        miss+=closed-hit
        moves+=action in (1,2,3)
        for j,d in enumerate(state[1]):
            debt[j]+=d
            severe[j]+=int(d>=.75)
        if n==10000 and (i+1)%1000==0:
            period=ref["periods"][i//1000]
            require(period["end"]==i+1 and period["high"]==subhigh and
                    period["reads"]==sum(reads[i-999:i+1]) and
                    period["cross"]==sum(checks[i-999:i+1]),"period counts")
            same(period["loss"],subloss)
            subloss=subhigh=0
    same(total/n,ref["gap"])
    same(charge,ref["fees"])
    same(hits/n,ref["service"])
    for observed,reported in zip(debt,ref["need"],strict=True):
        same(observed/n,reported)
    require((high,longest,miss,tokens,moves)==
            (ref["high"],ref["longest"],ref["double_miss"],ref["tokens"],ref["moves"]),
            arm,"physical totals")
    require(ref["severe_by_need"]==severe and
            abs((sum(state[1])-sum(context[0][1]))-(demand-helpful-overflow))<1e-8,
            "need flow mismatch")
    return dict(steps=n,high=high,longest=longest,severe_by_need=severe,
                delivered=helpful+excess,used=helpful,spill=overflow,demand=demand,
                discarded=excess,used_by_need=by_need,
                hits=hits,tokens=tokens,fees=charge)


def job(task):
    row,k,s,stream,n,aux=task
    if aux:
        require(tuple(row["task"][:4])==(k,s,stream,n),"gate population")
        arms=AUX
    else:
        require((row["seed"],row["scene"],row["stream"])==(k,s,stream),"main population")
        arms=MAIN
    require(set(row["arms"])==set(row["ledger"])==set(arms),"roster")
    context=calendar(k,s,n)
    return {arm:rebuild(context,arm,row["arms"][arm],row["ledger"][arm]) for arm in arms}

def design(aux,long):
    base,count,n,z=((2198300,32,10000,2198512) if long else (2198100,64,2048,2198511)) if aux else (
             (2193000,64,10000,2199512) if long else (2191000,64,1024,2199511))
    rng=Random(z)
    return [(k,s,rng.getrandbits(64),n,aux) for k in range(base,base+count) for s in SCENES]

def collect(src,tag,jobs):
    aux=tag=="gate219"
    roster=AUX if aux else MAIN
    plan=design(True,False)+design(True,True) if aux else design(False,tag=="longrun219")
    path=src/(tag+".jsonl.gz")
    tasks=((row,*item) for row,item in zip(load_rows(path),plan,strict=True))
    summaries=[]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for i,r in enumerate(pool.map(job,tasks),1):
            summaries.append(r)
            if i%20==0:
                print(tag,i,len(plan),flush=True)
    out=dict(archive=digest(path),trajectories=len(plan)*len(roster),
             steps=sum(z[3] for z in plan)*len(roster))
    for n in sorted({r[3] for r in plan}):
        table=out[str(n)]={}
        for m in roster:
            trials=[v[m] for v in summaries if v[m]["steps"]==n]
            total=len(trials)*n
            keys=("used","demand","spill","discarded","fees","delivered")
            table[m]=dict(steps=total,worst=max(x["longest"] for x in trials),
                longest_sum=sum(x["longest"] for x in trials),
                hits=sum(x["hits"] for x in trials),tokens=sum(x["tokens"] for x in trials),
                high=sum(x["high"] for x in trials),
                severe_by_need=[sum(x["severe_by_need"][j] for x in trials) for j in range(5)],
                per_tick={k:fsum(x[k] for x in trials)/total for k in keys},
                used_by_need=[fsum(x["used_by_need"][j] for x in trials)/total for j in range(5)])
    return out

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--study",choices=("main219","longrun219","gate219"))
    p.add_argument("--check",action="store_true")
    opts=p.parse_args()
    for tag in ((opts.study,) if opts.study else ("main219","longrun219","gate219")):
        result=collect(opts.data,tag,opts.jobs)
        dest=opts.out/("physical_"+tag+".json")
        if opts.check:
            require(json.loads(dest.read_bytes())==result,"physical census")
        else:
            save_json(dest,result)
        print(tag,"physically replayed",result["steps"],flush=True)
