"""Frozen study for a small source selector, independent of Alpha 223 candidates."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean,median
import sys
from time import process_time_ns
from unittest.mock import patch

import bench222 as b
from calibrate221 import calendar
from check218 import physical,require
from data219 import HERE,digest,save_json,save_rows,load_rows,jsonline
import physical221 as replay
from rival223 import Rival223
from signals221 import cached
from stats220 import paired,resamples


N, FIRST, T = 14, 32381000, 2240
K = T-b.WARM
CASES = ("pair","cycle","split","relay")
RIVAL = "rival223"
ARMS = (RIVAL,b.OWN,b.NATIVE)
LIMITS = {"D":.005,"C":.005,"Y":12,"L":25}
LOCK = HERE/"rival223_lock.json"


def stamp():
    names = ("rival223.py","rival223_plan.md","rival223_study.py","test_rival223.py",
             "rival223_dev.py","rival223_dev.json")
    records = {n:digest(HERE/n) for n in names}
    require(records["rival223.py"]=="2474869ce549a615ab9c730d93cd365d143f89ee544e1fd1d7edfcda30c91fee",
            "selector changed")
    pilot = (HERE/"rival223.py").read_bytes().replace(b"prior = .0",b"prior = .75")
    require(sha256(pilot).hexdigest()==json.loads((HERE/"rival223_dev.json").read_text())["source"],
            "unknown pilot")
    return dict(files=records,foundation=b.verify_lock())


def cases():
    stream = Random("223/rival/held out")
    for i in range(N):
        key = stream.getrandbits(64)
        for j,c in enumerate(CASES):
            yield FIRST+i,c,key,(i*len(CASES)+j)%len(ARMS)


def play(job):
    k,c,key,i = job
    arms, times = {}, {}
    for m in ARMS[i:]+ARMS[:i]:
        with cached():
            a = (Rival223(714,stream=key) if m==RIVAL else b.make(m,key))
            action,update = a.decide,a.receive
            ns = [0,0]
            def act(o,g):
                j = int(a.t>=b.WARM)
                start = process_time_ns()
                answer = action(o,g)
                ns[j] += process_time_ns()-start
                return answer
            def settle(r):
                j = int(a.t>=b.WARM)
                start = process_time_ns()
                update(r)
                ns[j] += process_time_ns()-start
            with patch.object(b,"make",return_value=a), patch.object(a,"decide",act), \
                 patch.object(a,"receive",settle):
                arms[m] = b.trial(k,c,key,T,m)
            if m==RIVAL:
                arms[m]["meter"]=a.meter223()
            times[m]=ns
    return (dict(seed=k,case=c,key=key,order=i,arms=arms,lock=digest(LOCK)),
            dict(seed=k,case=c,order=i,ns=times))


def verify_arm(m,arm,clock):
    start,ticks,op,_ = clock
    code = replay.decode(arm["masks"],T)
    mask = [0,0]
    last = {}
    counts = Counter()
    sums = Counter()
    ends = [b.WARM-1]*6
    def observe(state,tick,i,cmd,tokens):
        bits=int.from_bytes(code[3*i:3*i+3],"little")
        require(bits<(1<<20) and (not bits or i>=b.WARM),"bad mask",m,i)
        while bits:
            s=(bits & -bits).bit_length()-1
            require(s in last and last[s][1]+1<i,"ineligible evidence")
            mask[int(last[s][0]!=tick[2][s])]+=1
            bits&=bits-1
        out = physical(state,tick,i,cmd,tokens)
        new,d,high,hit,_,fee,_,_ = out
        if hit:
            last[state[0]]=(tick[2][state[0]],i)
        if i>=b.WARM:
            counts["S"]+=high
            counts["C"]+=max(new[1])>=1
            counts["hits"]+=hit
            counts["paid"]+=cmd==6
            counts["late"]+=high and i>=T-K//2
            for j,v in enumerate(new[1]):
                if v<.75:
                    ends[j]=i
                counts["Y"]=max(counts["Y"],i-ends[j])
            if not high:
                ends[5]=i
            counts["L"]=max(counts["L"],i-ends[5])
            sums["D"]+=d
            sums["fees"]+=fee
        return out
    with patch.object(replay,"physical",observe):
        raw=replay.replay(m,arm,start,ticks,op)
    outcome=dict(n=K,D=sums["D"]/K,C=counts["C"]/K,S=counts["S"]/K,Y=counts["Y"],
                 L=counts["L"],paid=counts["paid"],fees=sums["fees"],hits=counts["hits"],
                 late=counts["late"]/(K//2))
    require(set(outcome)==set(arm["post"]) and all(replay.same(v,arm["post"][l])
            for l,v in outcome.items()),"post outcomes",m)
    report,cut=arm["network"],arm["cut"]
    require(not cut["teacher_live"] and not report["teacher_live"] and not cut["raw_labels"]
            and not report["raw_labels"] and not report["teacher_rejections"]
            and all(report[t]==cut[t] for t in ("teacher_labels","teacher_calls","teacher_receipts"))
            and not cut["votes"] and report["peak"]<=20,"cutoff",m)
    require(mask==[arm["masked_valid"],arm["masked_stale"]] and sum(mask)==report["masked"],
            "mask ledger")
    if m==b.NATIVE:
        require(not report["teacher_calls"] and not report["teacher_receipts"] and
                not report["external_votes"],"unexpected donor")
    if m==RIVAL:
        q=arm["meter"]
        require(q["accepted"]==report["external_pivotal"]<=q["contests"]<=report["considered"]
                and q["external_wins"]<=q["opportunities"]==sum(q["cells"])<=report["admissible"]
                and len(q["cells"])==len(q["scores"])==8,"selector bookkeeping")
    return raw


def summarize(path):
    meta=digest(LOCK)
    series={m:{n:[] for n in ("S","D","C","Y","L","fees","paid","hits")} for m in ARMS}
    bycase={c:{m:[] for m in ARMS} for c in CASES}
    changes=Counter()
    meter=Counter()
    for job,row in zip(cases(),load_rows(path),strict=True):
        k,c,key,i=job
        arms=row["arms"]
        require((row["seed"],row["case"],row["key"],row["order"])==job
                and set(arms)==set(ARMS) and row["lock"]==meta,"assignment mismatch")
        clock=calendar(k,c,T)
        records={}
        for m,a in arms.items():
            raw=verify_arm(m,a,clock)
            records[m]=raw
            for field,values in series[m].items():
                q=a["post"][field]
                values.append(round(K*q) if field in ("S","C") else q)
            bycase[c][m].append(a["post"]["S"])
        require(len({r[:3*b.WARM] for r in records.values()})==1,"different training")
        require(arms[RIVAL]["cut"]==arms[b.OWN]["cut"] and
                arms[RIVAL]["export"]==arms[b.OWN]["export"],"different evidence")
        for m in ARMS[1:]:
            changes[m]+=any((x&7)!=(z&7) for x,z in zip(records[m][::3],records[RIVAL][::3],strict=True))
        meter.update({k:v for k,v in arms[RIVAL]["meter"].items() if type(v) is int})
    def worlds(m,field):
        values=series[m][field]
        scale=K if field in ("S","C") else 1
        return [fmean(values[i:i+4])/scale for i in range(0,len(values),4)]
    draws=resamples(N,32381977,50_000)
    def compare(m,key):
        if key in ("S","C"):
            delta=[a-bb for a,bb in zip(series[RIVAL][key],series[m][key],strict=True)]
            # Combine whole step differences before division to keep exact ties.
            x=[sum(delta[i:i+4])/(4*K) for i in range(0,len(delta),4)]
        else:
            x=[a-z for a,z in zip(worlds(RIVAL,key),worlds(m,key),strict=True)]
        return paired(x,draws,2 if key=="S" else 8,LIMITS.get(key,0.),strict=key=="S")
    primary={m:compare(m,"S") for m in ARMS[1:]}
    guards={m:{f:compare(m,f) for f in LIMITS} for m in ARMS[1:]}
    passed=all(v["passed"] for v in primary.values())
    safe=all(v["passed"] for g in guards.values() for v in g.values())
    return dict(archive=digest(path),lock=meta,steps=N*len(CASES)*len(ARMS)*T,
                worlds=N,changed=dict(changes),meter=dict(meter),primary=primary,
                guards=guards,passes=passed and safe,
                means={m:{f:fmean(worlds(m,f)) for f in series[m]} for m in ARMS},
                scenes={c:{m:fmean(vals) for m,vals in g.items()} for c,g in bycase.items()})


def timing(samples):
    for (k,c,key,i),row in zip(cases(),samples,strict=True):
        require((k,c,i)==(row["seed"],row["case"],row["order"]) and set(row["ns"])==set(ARMS)
                and all(len(x)==2 and min(x)>0 for x in row["ns"].values()),"timer")
    return {m:dict(total_us=median(sum(t["ns"][m])/T/1000 for t in samples),
                   post_us=median(t["ns"][m][1]/K/1000 for t in samples)) for m in ARMS}


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("task",choices=("freeze","run","check"))
    cli.add_argument("--out",type=Path,default=HERE)
    op=cli.parse_args()
    if op.task=="freeze":
        require(not LOCK.exists(),"already frozen")
        save_json(LOCK,stamp())
        print(digest(LOCK))
    else:
        require(json.loads(LOCK.read_text())==stamp(),"study changed")
        raw,record,cpu=[op.out/name for name in ("rival223.jsonl.gz","rival223.json","rival223_cost.json")]
        if op.task=="run":
            require(all(not p.exists() for p in (raw,record,cpu)),"use a new output folder")
            samples=[]
            def generate():
                for i,job in enumerate(cases(),1):
                    row,ns=play(job)
                    samples.append(ns)
                    yield row
                    if i%4==0:
                        print(i//4,N,flush=True)
            save_rows(raw,generate())
            save_json(cpu,dict(archive=digest(raw),samples=samples,median=timing(samples),
                               python=sys.version,lock=digest(LOCK)))
        result=summarize(raw)
        if op.task=="run":
            save_json(record,result)
        else:
            require(result==json.loads(record.read_text()),"changed analysis")
        measure=json.loads(cpu.read_text())
        require(measure["archive"]==result["archive"] and measure["lock"]==digest(LOCK)
                and measure["median"]==timing(measure["samples"]),"timing data")
        print(result["steps"],result["passes"],jsonline(result["means"]),jsonline(measure["median"]))
