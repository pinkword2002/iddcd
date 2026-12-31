"""Optional shard execution for the unchanged Alpha 221 protocol.

A distinct script and log keep alternate execution visible. Separate local workers
can also prepare mutually exclusive parts for collection. No network calls.
The canonical bench221.py remains sufficient to generate the same archives.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
from itertools import islice
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory
import json
import os

import bench221 as base
import signals221 as sensor
from check218 import require
from data219 import HERE,load_rows,save_rows,save_json,jsonline,digest

PREFIX={"matrix":24,"retention":8,"sustained":4}


def workload(companion):
    jobs={tag:[(tag,i,s) for i,s in enumerate(base.tasks(tag))] for tag in base.STUDY}
    if not companion:
        return [j for pool in jobs.values() for j in pool]
    # Mix forecast horizons early while another process walks matrix in order.
    batches=[]
    for i in range(32):
        batches+=jobs["sustained"][3*i:3*i+3]
        batches+=jobs["retention"][20*i:20*i+20]
    return batches+jobs["matrix"][::-1]


def part(joblist,slot,total):
    require(0<=slot<total,"specify a zero-based slot in the part count")
    return joblist[slot::total]


def path(home,stage,spec):
    return home/(stage+"-seeds")/f"{spec[0]}-{spec[1]}.jsonl.gz"


def packet(row):
    return sha256(jsonline(row).encode()).hexdigest()


def publish(p,row,lock,spec):
    p.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=p.parent) as tmp:
        other=Path(tmp)/"record.gz"
        save_rows(other,(row,))
        verify=base.read_shard(other,lock,spec)
        h=packet(verify)
        require(packet(row)==h,"serialization drift")
        try:
            os.link(other,p)
        except FileExistsError:
            require(h==packet(base.read_shard(p,lock,spec)),"conflicting record",p)
            return False,h
        return True,h


def job(params):
    home,tag,i,spec,lock,memo,avoid=params
    p=path(home,tag,spec)
    record=dict(stage=tag,index=i,seed=spec[0],scene=spec[1],version=lock)
    if avoid is not None and path(home,tag,avoid).exists():
        return dict(record,source="reserved")
    if p.exists():
        return dict(record,source="preexisting",content=packet(base.read_shard(p,lock,spec)))
    with sensor.cached() if memo else nullcontext():
        row=base.simulate(spec)
    made,h=publish(p,dict(row,build=lock),lock,spec)
    return dict(record,source=("cache" if memo else "original") if made else "shared",content=h)


def plan(home,slot,total,companion,memo):
    lock=base.frozen()
    if memo:
        sensor.check()
    reference=base.tasks("matrix")
    for stage,i,spec in part(workload(companion),slot,total):
        if companion and stage=="matrix" and i<32:
            continue
        # Leave a full 32 worlds to the original workers, avoiding duplicate work.
        avoid=reference[i-32] if companion and stage=="matrix" else None
        yield home,stage,i,spec,lock,memo,avoid


def execute(args):
    require(args.jobs>0 and (not args.companion or args.parts==1 and args.jobs<32),
            "companion mode is a single pool supporting an existing benchmark")
    home=args.out
    home.mkdir(parents=True,exist_ok=True)
    special="companion" if args.companion else f"part-{args.slot}-{args.parts}"
    log=home/f"parallel221-{special}.jsonl.gz"
    available=list(plan(home,args.slot,args.parts,args.companion,not args.uncached))
    earlier={}
    planned={(t[1],t[2]) for t in available}
    if log.exists():
        for r in load_rows(log):
            require((r["stage"],r["index"]) in planned and
                    r["version"]==available[0][4],"different previous plan")
            earlier[r["stage"],r["index"]]=r
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i,r in enumerate(pool.map(job,available),1):
            before=earlier.get((r["stage"],r["index"]))
            if before and before["source"] in ("cache","original"):
                require(before["version"]==r["version"] and r["source"] in ("reserved","preexisting")
                        and (not r.get("content") or r["content"]==before["content"]),"mismatched resume")
                r=before
            rows.append(r)
            earlier.pop((r["stage"],r["index"]),None)
            if i==1 or i%10==0 or i in (23,46,92,len(available)):
                save_rows(log,[*rows,*earlier.values()])
                print(i,len(available),r["stage"],r["index"],dict(Counter(x["source"] for x in rows)),
                      flush=True)
    require(base.frozen()==available[0][4],"controller drift")
    print(log,digest(log),flush=True)


def collect(home,others):
    """Merge any disjoint partial directories. Refuse to overwrite a different copy."""
    lock=base.frozen()
    count=0
    missing=Counter()
    for stage,i,spec in workload(False):
        dst=path(home,stage,spec)
        for other in others:
            source=path(other,stage,spec)
            if source.exists():
                added,h=publish(dst,base.read_shard(source,lock,spec),lock,spec)
                count+=int(added)
        if dst.exists():
            base.read_shard(dst,lock,spec)
        else:
            missing[stage]+=1
    print("collected",count,"missing",dict(missing))


def preview(group,home,threshold):
    """Fixed, descriptive prefix only. Never decides a gate."""
    from statistics221 import getrows
    lock=base.frozen()
    start,n,steps,cases,arms=base.STUDY[group]
    keep=cases[:8] if group=="matrix" else cases
    require(0<threshold<=n,"invalid prefix")
    records={}
    if (home/(group+"_seeds221.jsonl.gz")).is_file():
        records=getrows(group,home)
    else:
        for spec in islice(base.tasks(group),len(cases)*threshold):
            p=path(home,group,spec)
            if not p.exists():
                print(group,"waiting for",p.name)
                return None
            row=base.read_shard(p,lock,spec)
            records.setdefault(spec[0],{})[spec[1]]=row["arms"]
    scores={}
    for arm in ("adaptive221","adaptive220","local","confirm","rival221"):
        scores[arm]={k:fmean(records[seed][s][arm][k] for seed in range(start,start+threshold)
                              for s in keep) for k in ("S","D","C","L","Y")}
    return dict(stage=group,seeds=threshold,steps=steps,scenes=keep,means=scores)


def main():
    p=ArgumentParser()
    p.add_argument("mode",choices=("prepare","collect","preview"))
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--slot",type=int,default=0)
    p.add_argument("--parts",type=int,default=1)
    p.add_argument("--companion",action="store_true",
                   help="only alongside the original running matrix scheduler")
    p.add_argument("--uncached",action="store_true",help="untouched original signal functions")
    p.add_argument("--out",type=Path,default=HERE/".runtime"/"study")
    p.add_argument("--from-dir",type=Path,nargs="+")
    p.add_argument("--stage",choices=(*PREFIX,"all"),default="all")
    args=p.parse_args()
    if args.mode=="prepare":
        require(0<args.parts<=len(workload(False)),"invalid partition")
        execute(args)
    elif args.mode=="collect":
        require(args.from_dir,"list the local shard folders")
        collect(args.out,args.from_dir)
    else:
        print("固定前缀，仅作进度快照。各组种子、场景和观察时长不同。")
        for k in PREFIX if args.stage=="all" else (args.stage,):
            report=preview(k,args.out,PREFIX[k])
            if report:
                print(k,report["seeds"],"seeds",report["steps"],"steps")
                for tag,values in report["means"].items():
                    print(tag," ".join(m+"="+format(v,".6f") for m,v in values.items()))


if __name__=="__main__":
    main()
