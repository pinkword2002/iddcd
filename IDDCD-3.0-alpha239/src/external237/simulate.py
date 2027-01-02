"""Single-worker simulation, fresh controller and environment for every arm."""
from collections import Counter
from hashlib import sha256
import json
from struct import Struct


from audit220 import NoWorld
from check218 import require
from horizon224 import pack
from lab225 import monitored, tick, counts
from .bridge import actor, export
from .feed import Local237
from .plan import TASKS, ARMS, draw, encode

FIVE = Struct("<5d")


def trial(seed,task,name,data,packet,*,dev=False,placeholder=False):
    sid,stream = draw(seed,task)
    if placeholder and not dev:
        raise ValueError("a placeholder is not a study controller")
    a = actor(name,stream,packet,dev=placeholder)
    w = Local237(sid,task,data,dev)
    trace,gaps = [],[]
    h = sha256()
    ctrl = Counter()
    try:
        with monitored() as tools:
            NoWorld.test(w)
            for _ in w.rows:
                part = w.release()
                mark = tick(a,w,part,tools)
                trace.append(mark)
                gaps.append(w.gaps)
                h.update(FIVE.pack(*w.gaps))
                if hasattr(a,"counters227"):
                    p = a.network222.program
                    ctrl["live"] += int(p.live)
                    ctrl["local_live"] += int(p.exception_live)
                    if p.live:
                        require(p.checked>=4 and len(p.sites)>=2,
                                "unearned personal clock permission")
                    if name!="source" and p.exception_live:
                        require(p.tests>=1,"unearned exception permission")
        jobs = w.work.finish() if w.work else None
        if jobs:
            require(jobs["batches"]==sum(bool(x&32) for _,x,_ in trace), "delivery mismatch")
        if hasattr(a,"counters227"):
            p = a.network222.program
            ctrl.update(graph_votes=a.network222.stats["external_votes"],checks=p.checked,grants=p.grants,revoked=p.revoked,
                        local_checks=p.tests,local_grants=p.exception_grants,
                        votes=a.counters227["used"],changed=a.counters227["different"],
                        released=a.counters227["accepted"])
        return (dict(sid=sid,stream=stream,path=pack(trace),routes=dict(tools[1]),ctrl=dict(ctrl),
                     score=counts(gaps),early=counts(gaps[:512]),later=counts(gaps[512:]),
                     jobs=jobs,physical=h.hexdigest()),
                export(a) if name=="source" else None)
    finally:
        if w.work:
            w.work.close()


def cohort(seed,data,*,dev=False,placeholder=False):
    source,packet = trial(seed,"weather","source",data,None,dev=dev,placeholder=placeholder)
    packet = json.loads(encode(packet))
    target = {task:{name:trial(seed,task,name,data,packet,dev=dev,placeholder=placeholder)[0] for name in ARMS}
              for task in TASKS}
    return dict(seed=seed,source=source,packet=packet,target=target)
