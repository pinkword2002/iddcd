"""Entry point for offline Alpha 222 verification. CPython 3.12, standard library."""
from argparse import ArgumentParser
from pathlib import Path
import json
import subprocess
import sys

from bench222 import DATA,verify_lock,require
from data219 import HERE,digest,load_rows,jsonline
from kernel222 import study_id


def read(name):
    return json.loads((HERE/name).read_bytes())


def files_ok(path):
    names=set()
    for line in path.read_text().splitlines():
        value,key=line.split("  ",1)
        f=HERE/key
        require(key not in names and not f.is_symlink() and f.resolve().is_relative_to(HERE)
                and f.is_file() and digest(f)==value,"unverified file",key)
        names.add(key)
    return names


def core():
    require(sys.version_info[:2]==(3,12),"rerun experiments under Python 3.12")
    stamp=verify_lock()
    require(stamp=="4357015094159a43daa89bf3b5d8e0c3f845203ff90fe1b6ad107d2662529e06",
            "unknown protocol")
    original=HERE/"definitions/ORIGINAL.sha256"
    require(digest(original)=="26acb06b2a7da453fa8124aa15bd1d0b192e2974b96b6f302a4d90fa72b54d65"
            and len(files_ok(original))==95,"changed definitions")
    for name in ("ident222_lock.json","ident222_follow_lock.json","joint222_lock.json"):
        for file,value in read(name).items():
            require(digest(HERE/file)==value,"changed source",file)
    from audit222 import stamp as audit
    from guard_study222 import stamp as guard
    from rival_study222 import identity
    from lineage222 import stamp as lineage
    from matched222 import stamp as matched
    require(matched()==read("matched_lock222.json"),"matched-size replication")
    require(lineage()==read("lineage_lock222.json"),"lineage condition")
    require(guard()==read("guard_lock222.json"),"field safeguards")
    require(identity()==read("rival_lock222.json"),"external model protocol")
    if (HERE/"audit222.json").is_file():
        require(audit()==read("audit222.json")["meta"],"independent review build")
    else:
        audit()
    print("95 original files and study contracts verified",study_id(),flush=True)


def completed():
    main=read("results222.json")
    replay=read("replay222.json")
    data=digest(DATA)
    require(main["lock"]==replay["lock"]==verify_lock() and main["archive"]==data==replay["archive"],
            "study version")
    require(main["total"]==replay["physical_steps"]==7056640 and
            main["trajectories"]==replay["trajectories"]==2576 and replay["rows"]==300 and
            replay["policy_rows"]>=10,"incomplete primary")
    exact=read("integer222.json")
    require(exact["count"]==38,"missing exact tests")
    evidence=read("mechanism222.json")
    require(evidence["data"]==data and evidence["file"]==digest(HERE/"mechanism222.jsonl.gz")
            and sum(v["steps"] for v in evidence["groups"].values())==895680,"candidate verification")
    for r in evidence["groups"].values():
        require(sum(r["routes"][key] for key in ("normal","direct","familiar"))==r["steps"],
                "route accounting")
    from hashlib import sha256
    from statistics import median
    from mechanism222 import total, WARM
    probes=list(load_rows(HERE/"mechanism222.jsonl.gz"))
    version=digest(HERE/"mechanism222.py")
    for trial,probe in zip(load_rows(DATA),probes,strict=True):
        require(probe["source"]==sha256(jsonline(trial).encode()).hexdigest() and
                probe["version"]==version and all(trial[k]==probe[k] for k in ("group","seed","case","steps")),
                "detached or outdated intervention")
    require(evidence["groups"]==total(probes),"intervention summary")
    for name in ("relation","transfer"):
        changes=[p["change"] for p in probes if p["group"]==name and p["change"]]
        elapsed=median(c["step"] for c in changes)-(WARM if name=="relation" else 0)
        print(name,"first divergence",len(changes),"median delay",elapsed,flush=True)
    from node222 import summarize
    node=read("node222.json")
    forks=[r for r in probes if r["group"] in ("relation","transfer")]
    require(node["data"]==data and node["mechanism"]==evidence["file"]
            and node["source"]==digest(HERE/"node222.py") and len(node["rows"])==192
            and summarize(node["rows"])==node["groups"],"node study")
    for x,q in zip(node["rows"],forks,strict=True):
        require(all(x[k]==q[k] for k in ("seed","case","group"))
                and x["step"]==q["change"]["step"] and x["actual"]==q["change"]["actual"]
                and x["off"]==q["change"]["silenced"],"incorrect fork")
        require(x["nodes"] and all(n["necessary"]==(n["drop"][0]!=x["actual"][0]) and
                n["sufficient"]==(n["alone"][0]==x["actual"][0]) for n in x["nodes"]),
                "inadmissible node claim")
    for task,key in (("matched222","archive"),("rival222","archive"),("audit222","sha256"),("guard222","file"),("lineage222","archive")):
        require(read(task+".json")[key]==digest(HERE/(task+".jsonl.gz")),"wrong archive",task)
    require(read("rival222.json")["actions"]==711360 and read("guard222.json")["steps"]==517120
            and read("lineage222.json")["actions"]==573440,
            "comparator step count")
    require(read("audit222.json")["results"]["totals"]["steps"]==1781760,"audit exposure")
    sensitivity=read("transfer_audit222.json")
    require(sensitivity["archive"]==data and sensitivity["script"]==digest(HERE/"transfer_audit222.py"),
            "sensitivity report")
    matched=read("matched222.json")
    require(matched["nominal"]==768 and matched["worlds"]==64
            and matched["steps"]==matched["executed"]*2240
            and matched["lock"]==digest(HERE/"matched_lock222.json"),"second transfer cohort")
    print("simulated actions across six studies",10640320+matched["steps"],flush=True)
    manifest=HERE/"SHA256SUMS222"
    if manifest.exists():
        print("package files",len(files_ok(manifest)),flush=True)
    print("archive and result links consistent",data,flush=True)


def invoke(*args):
    print("checking",*args,flush=True)
    subprocess.run([sys.executable,"-BES",*args],cwd=HERE,check=True)


if __name__=="__main__":
    p=ArgumentParser()
    flags=p.add_mutually_exclusive_group()
    for n in ("core","quick","tests","stats","physical","all"):
        flags.add_argument("--"+n,action="store_true")
    p.add_argument("--workers",type=int,default=3)
    opt=p.parse_args()
    core()
    if opt.tests or opt.all:
        invoke("-m","unittest","discover","-p","test_*222*.py")
    if not (opt.core or opt.tests):
        completed()
    if opt.stats or opt.all:
        invoke("theory222.py","--check")
        invoke("ident222.py","--check")
        invoke("ident222_follow.py","--check")
        invoke("study_joint222.py","--check")
        invoke("cost222.py")
        invoke("stats222.py")
        invoke("integer222.py")
        invoke("transfer_audit222.py","--check")
    if opt.physical or opt.all:
        w=str(opt.workers)
        invoke("check222.py","--workers",w,"--policy","sample")
        invoke("audit_check222.py")
        invoke("audit_alias222.py","--archive")
        invoke("rival_study222.py","--check")
        invoke("guard_study222.py","verify","--workers",w)
        invoke("lineage222.py","check")
        invoke("matched222.py","check")
    if opt.all:
        invoke("mechanism222.py","--workers",str(opt.workers))
        invoke("node222.py","--workers",str(opt.workers))
    print("verification successful",flush=True)
