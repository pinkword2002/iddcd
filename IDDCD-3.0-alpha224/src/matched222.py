"""Paired, independent replication and fixed-count transfer. See matched_plan222.md."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import fmean
import json

import bench222 as b
from calibrate221 import calendar
from check218 import require
from data219 import HERE, jsonline, digest, save_json, save_rows, load_rows
from network222 import validate_packet, VERSION
from physical221 import replay
from signals221 import cached
from stats220 import paired, resamples

N, LENGTH = 64, 2240
DONOR, RECIPIENT = 32260000, 32261000
LOCK = HERE/"matched_lock222.json"
CASES = ("cycle","relay")
POOL = (b.OWN,b.SHAM)
SCHEMES = ("equal","full")
PERIODS = ("whole","early","late")


def stamp():
    return dict(study=b.verify_lock(),files={n:digest(HERE/n) for n in
                ("matched222.py","matched_plan222.md","test_matched222.py")})


def streams(d,r):
    return [Random(f"222/second/{x}").getrandbits(64) for x in (d,r)]


def plan(d, donors):
    pair = [donors[m]["export"] for m in POOL]
    lengths = [len(validate_packet(p)) for p in pair]
    size = min(lengths)
    unique = {}
    aliases = {}
    for arm,p in zip(("real","sham"),pair,strict=True):
        rules = p["rules"]
        rng = Random(f"222/fixed count/{d}/{arm}")
        ids = sorted(rng.sample(range(len(rules)),size))
        matched = dict(format=VERSION,rules=[rules[i] for i in ids])
        for key,packet in (("full_"+arm,p),("equal_"+arm,matched)):
            tag = next((t for t,v in unique.items() if v==packet), key)
            unique[tag] = packet
            aliases[key] = tag
    # An empty transfer and explicitly no packet have the same effect.
    blank = dict(format=VERSION,rules=[])
    aliases["blank"] = next((key for key,v in unique.items() if v==blank),"blank")
    unique[aliases["blank"]] = blank
    return dict(inputs=unique,refs=aliases,lengths=lengths,size=size)


def trial(job):
    d,r = job
    ds,rs = streams(d,r)
    with cached():
        donors = {m:b.trial(d,"pair",ds,LENGTH,m) for m in POOL}
        spec = plan(d,donors)
        # Both packet types enter via the same no-teacher port.
        tables = {c:{k:b.trial(r,c,rs,LENGTH,"graft" if p["rules"] else "blank",
                           {b.OWN:p}) for k,p in spec["inputs"].items()} for c in CASES}
    return dict(d=d,r=r,streams=[ds,rs],donors=donors,plan=spec,tables=tables,
                lock=digest(LOCK) if LOCK.exists() else None)


def verify(row):
    d,r = row["d"],row["r"]
    require(row["streams"]==streams(d,r) and set(row["donors"])==set(POOL)
            and set(row["tables"])==set(CASES),"wrong cohort")
    first=None
    start,ticks,opening,_=calendar(d,"pair",LENGTH)
    for m,arm in row["donors"].items():
        codes=replay(m,arm,start,ticks,opening)
        cut=arm["cut"]
        state=(codes[:3*b.WARM],cut["teacher_calls"],cut["teacher_positive"],cut["teacher_labels"])
        if first is None:
            first=state
        require(first==state and not cut["raw_labels"] and not cut["teacher_live"]
                and cut["teacher_labels"]==arm["network"]["teacher_labels"]
                and not cut["votes"],"pre-transfer mismatch")
    spec=plan(d,row["donors"])
    require(spec==row["plan"],"different packet selection")
    counts={key:Counter() for key in PERIODS}
    for case,records in row["tables"].items():
        start,ticks,opening,_=calendar(r,case,LENGTH)
        require(set(spec["inputs"])==set(records),"missing input")
        for name,arm in records.items():
            cut,end=arm["cut"],arm["network"]
            n=len(spec["inputs"][name]["rules"])
            require(cut["imported"]==end["imported"]==n and not cut["votes"]
                    and not cut["granted"] and not arm["export"]["rules"]
                    and not end["teacher_live"] and not end["teacher_calls"]
                    and not end["teacher_receipts"] and not end["raw_labels"],"nonzero inherited power")
            codes=replay(name,arm,start,ticks,opening)
            flags=codes[2::3]
            high=sum(bool(x&16) for x in flags)
            late=sum(bool(x&16) for x in flags[LENGTH//2:])
            require(high/LENGTH==arm["post"]["S"] and late/(LENGTH//2)==arm["post"]["late"],"post")
            for key,k in spec["refs"].items():
                if k==name:
                    for period,y in zip(PERIODS,(high,high-late,late),strict=True):
                        counts[period][key]+=y
    return counts


def jobs():
    return [(DONOR+i,RECIPIENT+i) for i in range(N)]


def report(path):
    executed=0
    samples=[]
    packets=[0,0,0]
    differing=0
    for j,row in zip(jobs(),load_rows(path),strict=True):
        require((row["d"],row["r"])==j and row["lock"]==digest(LOCK),"wrong assignment")
        samples.append(verify(row))
        p=row["plan"]
        executed+=2+len(CASES)*len(p["inputs"])
        differing+=p["lengths"][0]!=p["lengths"][1]
        for i,k in enumerate([*p["lengths"],p["size"]]):
            packets[i]+=k
    draws=resamples(N,32262967,50000)
    results={}
    for period in PERIODS:
        den=LENGTH*len(CASES)//(1 if period=="whole" else 2)
        data={m:[s[period][m] for s in samples] for m in samples[0][period]}
        contrasts={}
        for group in SCHEMES:
            for control in (group+"_sham","blank"):
                delta=[(a-z)/den for a,z in zip(data[group+"_real"],data[control],strict=True)]
                contrasts[group+"_vs_"+control]=paired(delta,draws,4 if period=="whole" else 8,strict=True)
        results[period]=dict(S={k:fmean(v)/den for k,v in data.items()},contrasts=contrasts,
                   passes={g:all(v["passed"] for k,v in contrasts.items() if k.startswith(g)) for g in SCHEMES})
    return dict(archive=digest(path),lock=digest(LOCK),worlds=N,differing=differing,
                donor_counts=packets,nominal=N*(2+len(CASES)*5),executed=executed,
                steps=executed*LENGTH,periods=results)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("operation",choices=("lock","test","run","check"))
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--workers",type=int,default=3)
    o=p.parse_args()
    if o.operation=="lock":
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,stamp())
        print(digest(LOCK))
    elif o.operation=="test":
        print(verify(trial((32200400,32200401))))
    else:
        require(stamp()==json.loads(LOCK.read_bytes()),"changed design")
        file=o.out/"matched222.jsonl.gz"
        summary=o.out/"matched222.json"
        if o.operation=="run":
            require(not file.exists() and not summary.exists(),"new directory needed")
            def emit(pool):
                for i,row in enumerate(pool.map(trial,jobs()),1):
                    if i%4==0:
                        print(i,N,flush=True)
                    yield row
            with ProcessPoolExecutor(o.workers) as pool:
                save_rows(file,emit(pool))
        result=report(file)
        if o.operation=="run":
            save_json(summary,result)
        else:
            require(result==json.loads(summary.read_text()),"different matched results")
        print(jsonline(result))
