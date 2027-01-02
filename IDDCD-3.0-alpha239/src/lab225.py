"""Offline simulation only. Policies do not depend on this module."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from copy import deepcopy
import json
from time import monotonic
from unittest.mock import patch

from audit218 import record_calls
from audit220 import NoWorld
from check218 import require
from data219 import HERE,digest,load_rows,save_json,save_rows,jsonline
from fork223 import step
from kernel224 import study_id
from prev212 import Habitat212
from rights223 import E,A,P,D,G
from signals221 import cached
from scenarios221 import SITE

DEFS = ("definitions/IDDCD-core-designs.md","definitions/IDDCD-six-way-interaction.md")
COMMON = ("lab225.py","expiry225.py","gate225.py","mind224.py","rights224.py",
          "mind221.py","network222.py","rights223.py","routes224.py","fork223.py",
          "horizon224.py","horizon224_check.py","audit217.py","audit218.py","audit220.py",
          "check218.py","data219.py","signals221.py","calibrate221.py","audit221.py",
          "audit_check221.py","scenarios221.py","stats220.py","stats223.py",*DEFS)


def contract(extra, design):
    return json.loads(jsonline(dict(baseline=study_id(), design=design,
                 files={f:digest(HERE/f) for f in (*COMMON,*extra)})))


def bind(name, design, freeze=False):
    p = HERE/(name+"_lock.json")
    if freeze and not p.exists():
        save_json(p,design)
    if not p.exists():
        raise RuntimeError("missing frozen contract "+name)
    require(json.loads(p.read_bytes()) == design,"study changed",name)
    return digest(p)


@contextmanager
def monitored():
    """Block simulator object reads during callbacks and audit all six fields."""
    with cached(),record_calls() as calls,patch.object(Habitat212,"__getattribute__",NoWorld.read):
        yield calls,Counter()


def clone(a,w):
    b,y = deepcopy((a,w),{id(a.port.bank):a.port.bank})
    require(b.network222.rng is not a.network222.rng and b.wm is not a.wm,"shared state")
    return b,y


def bitmask(sites):
    return sum(1<<SITE[s] for s in sites)


def tick(a,w,part,tools):
    mark = step(a,w,part,*tools)
    g = a.network222
    require(a.t == w.t and g.trace["step"] == a.t and a.pending is None and
            len(g.rights)<=20 and all(m&E and (not m&D or m&P) and
            (not m&P or m&A) and (not m&G or m&E) for m in g.rights.values()),"authority")
    require(not any(s in a._lens221 for s in a._report222["mask"]),"lens conflict")
    if a.t>=a.teacher_steps:
        require(a.teacher222 is None and not g.examples and not g.imitation,"teacher retained")
    return mark


def receipt(a,w,part,tools):
    s = w.public.site
    record = a.wm.service.get(s)
    mark = tick(a,w,part,tools)
    event = (s,record[0] if record else None,a.wm.service[s][0]) if mark[1]&32 else None
    return mark,event


def counts(rows):
    """Input is the sequence of post-action gap vectors. Reset runs at the cut."""
    peak = [max(g) for g in rows]
    run = longest = same = severe = 0
    streak = [0]*5
    for top,g in zip(peak,rows,strict=True):
        if top<.75:
            run = 0
            streak = [0]*5
        else:
            run += 1
            severe += 1
            longest = max(run,longest)
            for i,x in enumerate(g):
                streak[i] = streak[i]+1 if x>=.75 else 0
                same = max(same,streak[i])
    n = len(peak)
    return dict(S=severe/n,C=sum(x>=1. for x in peak)/n,
                D=sum(map(sum,rows))/(5*n),L=longest,Y=same)


def shard(job):
    name,folder,seal,spec,simulate = job
    file = folder/("_".join(map(str,spec[:2]))+".jsonl.gz")
    if not file.exists():
        row = dict(seal=seal,spec=list(spec),result=simulate(spec))
        save_rows(file,[row])
    row, = load_rows(file)
    require(row["seal"]==seal and row["spec"]==list(spec),"incorrect shard",name)
    return str(file)


def collect(name,seal,specs,simulate,workers):
    folder = HERE/".runtime"/name/seal
    folder.mkdir(parents=True,exist_ok=True)
    if not 1<=workers<=16:
        raise ValueError("worker count")
    jobs = [(name,folder,seal,s,simulate) for s in specs]
    require(len({s[:2] for s in specs})==len(jobs),"identifier collision")
    start = monotonic()
    files = [None]*len(jobs)
    with ProcessPoolExecutor(workers) as pool:
        futures = {pool.submit(shard,job):i for i,job in enumerate(jobs)}
        for n,f in enumerate(as_completed(futures),1):
            files[futures[f]] = f.result()
            if n%8==0 or n==len(jobs):
                print(name,n,len(jobs),round(monotonic()-start,1),"s",flush=True)
    path = HERE/(name+".jsonl.gz")
    save_rows(path,(next(load_rows(f)) for f in files))
    print(path.name,digest(path),flush=True)


def readback(name,seal,specs):
    for row,s in zip(load_rows(HERE/(name+".jsonl.gz")),specs,strict=True):
        require(row["seal"]==seal and row["spec"]==list(s),"study identity",s)
        yield row["result"]
