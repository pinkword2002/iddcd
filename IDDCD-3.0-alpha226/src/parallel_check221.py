"""Trace the execution method separately from the frozen per-subject records."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import json
import bench221 as base
from check218 import require
from data219 import HERE,digest,save_json,save_rows,load_rows
from parallel221 import workload,packet
from signals221 import fingerprint

LOG="parallel_ledger221.jsonl.gz"
RESULT="parallel_summary221.json"


def summary(home=HERE,*,raw=False):
    jobs=workload(False)
    primary={(stage,index):s for stage,index,s in jobs}
    lock=base.frozen()
    prepared={}
    log=home/LOG
    for r in load_rows(log):
        key=r['stage'],r['index']
        ref=primary[key]
        require(key not in prepared and r["version"]==lock and (r["seed"],r["scene"])==(ref[0],ref[1]),
                "unexpected shard",key)
        require(r["source"] in ("cache","reserved","preexisting","original","shared"),"source",key)
        if r["source"]!="reserved":
            require(len(r["content"])==64,"no source hash")
        prepared[key]=r
    expected=set((tag,i) for tag,i,spec in jobs if tag!="matrix" or i>=32)
    require(set(prepared)==expected,"missing execution records")
    stats={}
    total=0
    for stage in base.STUDY:
        specs=base.tasks(stage)
        rows=load_rows(home/(stage+"221.jsonl.gz")) if raw else (None for q in specs)
        counts=Counter()
        actions=Counter()
        for i,(spec,record) in enumerate(zip(specs,rows,strict=True)):
            cached=prepared.get((stage,i))
            method="cache" if cached and cached["source"]=="cache" else "original"
            counts[method]+=1
            actions[method]+=len(spec[4])*spec[3]
            if raw:
                require(record["build"]==lock and
                         (record["seed"],record["case"],record["stream"],record["steps"])==spec[:4]
                         and set(record["arms"])==set(spec[4]),"primary metadata",stage,i)
                if cached and cached.get("content"):
                    require(packet(record)==cached["content"],"altered record",stage,i)
        total+=sum(actions.values())
        stats[stage]=dict(shards=dict(counts),actions=dict(actions))
    require(total==432000000,"wrong number of actions")
    perf=json.loads((HERE/"signals221.json").read_bytes())
    frozen=perf["inputs"]
    require(frozen["official"]==lock and frozen["cache"]==digest(HERE/"signals221.py")
            and perf["domain"]["inputs"]==3072 and perf["total"]==576000 and
            len(perf["trials"])==3,"sensory check")
    for z in perf["trials"]:
        a,b,c,d=z["cpu_ns"]
        require(1.-(b+c)/(a+d)==z["saving"] and tuple(z["arms"])==base.STUDY[z["name"]][-1],
             "timing formula")
    times=[sum(r["cpu_ns"][i] for r in perf["trials"]) for i in range(4)]
    require(1.-(times[1]+times[2])/(times[0]+times[3])==perf["speed_saving"],"timing total")
    return dict(official=lock,schedule=digest(HERE/"parallel221.py"),evidence=digest(log),
               benchmark=digest(HERE/"signals221.json"),total=total,groups=stats)


def check(home=HERE,*,raw=False):
    doc=json.loads((home/RESULT).read_bytes())
    require(doc==summary(home,raw=raw),"schedule summary")
    return doc


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--record",type=Path,help="completed companion log")
    p.add_argument("--raw",action="store_true")
    options=p.parse_args()
    d=options.out
    if options.record:
        require(fingerprint()==json.loads((HERE/"signals221.json").read_bytes())["inputs"],
                "changed runtime")
        save_rows(d/LOG,load_rows(options.record))
        save_json(d/RESULT,summary(d,raw=True))
    print(check(d,raw=options.raw)["groups"])


if __name__=="__main__":
    main()
