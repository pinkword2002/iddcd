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

from check218 import calendar, physical, same, require, SCENES, ACTIVE, OUTSIDE, INSIDE, DIAGNOSTIC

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
    if arm in (ACTIVE,*INSIDE,*DIAGNOSTIC,"adaptive217","passive217"):
        require(max(sig)<=4 and bytes(x==3 for x in sig)==reads and
                sig.count(4)+sig.count(2)==ref["progress"]["offered"]["cross"] and
                sig.count(3)+sig.count(1)==ref["progress"]["offered"]["recall"],
                "intention ledger")
    total=charge=high=hits=longest=run=miss=tokens=moves=0
    debt=[0.]*5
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
            if arm.endswith("218"):
                require(i-last>=6,arm,"overlapping timing windows")
                last=i
        state,gap,h,hit,closed,fee,_,_=physical(state,tick,i,action,nt)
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
    return dict(steps=n,high=high,longest=longest,severe_by_need=severe,
                hits=hits,tokens=tokens,fees=charge)


def case(pair):
    row,ledger,n=pair
    for key in ("seed","scene","stream"):
        require(row[key]==ledger[key],"changing source")
    context=calendar(row["seed"],row["scene"],n)
    require(set(row["arms"])==set(ledger["arms"]),"arm count")
    return {m:rebuild(context,m,r,ledger["arms"][m]) for m,r in row["arms"].items()}


def collect(root,long,jobs):
    k="longrun218" if long else "main218"
    n=10000 if long else 1024
    count=32 if long else 48
    modes=(ACTIVE,*OUTSIDE,*INSIDE)+(() if long else DIAGNOSTIC)
    start=2183000 if long else 2181000
    reference=root/(k+".jsonl")
    compressed=root/("ledger_"+k+".jsonl")
    rows=[]
    with reference.open() as f,compressed.open() as g:
        for r,v in zip(f,g,strict=True):
            a,b=json.loads(r),json.loads(v)
            idx=len(rows)
            require((a["seed"],a["scene"])==(start+idx//5,SCENES[idx%5]) and
                    set(a["arms"])==set(modes),"population")
            rows.append((a,b,n))
    require(len(rows)==count*5,"worlds")
    summaries=[]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for i,report in enumerate(pool.map(case,rows),1):
            summaries.append(report)
            if i%20==0:
                print("physical",k,i,len(rows),flush=True)
    by_policy={}
    for mode in modes:
        r=[v[mode] for v in summaries]
        by_policy[mode]=dict(steps=n*len(r),high=sum(v["high"] for v in r),
           longest_sum=sum(v["longest"] for v in r),worst=max(v["longest"] for v in r),
           severe_by_need=[sum(v["severe_by_need"][j] for v in r) for j in range(5)],
           hits=sum(v["hits"] for v in r),tokens=sum(v["tokens"] for v in r),
           fees=fsum(v["fees"] for v in r))
    return dict(steps=len(rows)*n*len(modes),trajectories=len(rows)*len(modes),
                ledger_sha256=sha256(compressed.read_bytes()).hexdigest(),arms=by_policy)


def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    report={k:collect(args.root,long,args.jobs) for k,long in (("main",False),("longrun",True))}
    data=json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n"
    target=args.root/"census218.json"
    if args.check:
        require(target.read_text()==data,"summary mismatch")
    else:
        target.write_text(data)
    print("all archived actions, expenses, needs and severe runs matched",
          sum(x["steps"] for x in report.values()))


if __name__=="__main__":
    main()
