"""Local parent intervention. Withdraw G for two reorganization opportunities.

The comparison starts at the first accepted external birth after detachment.
Parent votes are untouched. The third arm removes only the newborns' D ceiling.
"""
from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter
from copy import deepcopy
import json
from random import Random
from unittest.mock import patch

from audit218 import record_calls
from audit220 import NoWorld
from calibrate221 import world
from check218 import require
from data219 import HERE, digest, load_rows, save_rows, save_json
from fork223 import step
import horizon224 as h
from prev212 import Habitat212
from rights223 import G, D, ALL, loss
from signals221 import cached

FIRST, N, GENERATOR = 62410000,48,62419000
SCENES = ("pair","relay")
END, CUT, FOLLOW, PAUSE = 2240,1024,192,96
LIMIT = END-FOLLOW
ARMS = ("free","pause","child")
PLAN = HERE/"horizon224_growth_lock.json"
ARCHIVE = HERE/"horizon224_growth.jsonl.gz"
REPORT = HERE/"horizon224_growth.json"
FOLDER = HERE/".runtime"/"horizon224-growth"


def lock(freeze=False):
    files = ("horizon224_growth_plan.md","horizon224_growth.py","horizon224_growth_check.py")
    spec = dict(v224=h.check(224), files={s:digest(HERE/s) for s in files})
    if freeze and not PLAN.exists():
        save_json(PLAN, spec)
    require(json.loads(PLAN.read_bytes()) == spec, "changed intervention")
    return digest(PLAN)


def specs():
    rng = Random(GENERATOR)
    for k in range(FIRST,FIRST+N):
        stream = rng.getrandbits(64)
        for scene in SCENES:
            yield k,scene,stream


def copy_pair(actor, env):
    return deepcopy((actor,env),{id(actor.port.bank):actor.port.bank})


def newborns(g, t):
    """Only accepted external offspring. Nodes must still exist at this boundary."""
    return [[p.uid,p.operation,list(p.parents)] for p in g.nodes.values()
            if p.source and p.born == t and p.parents]


def candidates(record):
    require(bool(record), "no accepted birth")
    uid = min(record[0][2])
    cohort = [i for i,_,parents in record if uid in parents]
    return uid,cohort


def statuses(g, ids):
    return [int(i in g.nodes)+int(i in g.nodes and g.nodes[i].live) for i in ids]


def follow(a,w,t,line,calls,routes,arm,uid,cohort):
    g = a.network222
    events = [[t,newborns(g,t)]]
    tracked = [uid] + ([] if arm=="pause" else cohort)
    if arm == "child":
        for i in cohort:
            require(g.profile[i]["cap"] == ALL, "unexpected child ceiling")
            a.ceiling223(i, ALL & ~D)
    status = [[0,statuses(g,tracked)]]
    trace = bytearray()
    openings, classified = [], []
    out, costs = [], []
    for j in range(1,FOLLOW+1):
        # The first tick affected by G is the triggering receipt itself (j=0).
        if arm == "pause" and j == PAUSE and uid in g.nodes:
            require(g.profile[uid]["cap"] == ALL & ~G, "lost intervention")
            a.ceiling223(uid, ALL)
        out.append(step(a,w,line[t+j-1],calls,routes))
        costs.append(loss(w.gaps))
        rights = dict(g.trace["rights"])
        if g.opened:
            openings.append([j,list(g.opened["ids"]),list(g.opened["z"])])
        if g.last_settlement and g.last_settlement["start"]>t:
            x = g.last_settlement
            classified.append([x["start"]-t,list(x["action"])])
        trace.extend(rights.get(i,0) for i in tracked)
        if j % 48 == 0:
            born = newborns(g,t+j)
            events.append([t+j,born])
            if arm == "pause" and j < PAUSE:
                require(all(uid not in record[2] for record in born), "unauthorized child")
        if arm == "child":
            require(all(not (rights.get(i,0)&D) for i in cohort), "forbidden child vote")
        if arm == "pause" and j < PAUSE:
            require(not rights.get(uid,0)&G, "parent's growth was not suspended")
        if j in (96,192):
            status.append([j,statuses(g,tracked)])
    return dict(log=h.pack(out), events=events, status=status, tracked=tracked,
                openings=openings, classified=classified,
                rights=b64encode(trace).decode("ascii"), means=[sum(costs[:j])/j for j in (48,96,192)])


def run(spec):
    seed, scene, stream = spec
    routes = Counter()
    scanned, prefix = [], []
    answer = None
    with cached(), record_calls() as calls, patch.object(Habitat212,"__getattribute__",NoWorld.read):
        a = h.make(224,stream)
        w,parts = world(seed,scene,END)
        line = [v for v in parts for _ in range(v.count)]
        NoWorld.test(w)
        for t in range(1,LIMIT+1):
            watch = t > CUT and t%48==0
            if watch:
                require(a.teacher222 is None and t-a.network222.epoch==48, "unexpected schedule")
                alt,env = copy_pair(a,w)
            mark = step(a,w,line[t-1],calls,routes)
            prefix.append(mark)
            if not watch:
                continue
            actual = newborns(a.network222,t)
            scanned.append([t,actual])
            if not actual:
                continue
            uid,cohort = candidates(actual)
            g = alt.network222
            require(uid in g.nodes and g.profile[uid]["cap"]==ALL and g.develop(uid,t),
                    "parent missing before reorganization")
            alt.ceiling223(uid, ALL & ~G)
            require(step(alt,env,line[t-1],calls,routes) == mark and env.gaps == w.gaps and
                    env.site == w.site, "intervention altered triggering action or cost")
            require(not any(uid in row[2] for row in newborns(g,t)), "forbidden birth")
            child,other = copy_pair(a,w)
            paths = {}
            for name,(agent,stage) in zip(ARMS,((a,w),(alt,env),(child,other)),strict=True):
                paths[name] = follow(agent,stage,t,line,calls,routes,name,uid,cohort)
            answer = dict(at=t, parent=uid, children=cohort, paths=paths)
            break
    return dict(seed=seed, scene=scene, stream=stream, scan=scanned, trigger=answer,
                prefix=h.pack(prefix), routes=dict(routes))


def execute():
    tag = lock()
    paths = []
    for i,spec in enumerate(specs(),1):
        output = FOLDER/f"{tag[:12]}-{spec[0]}-{spec[1]}.gz"
        if not output.exists():
            save_rows(output,[dict(run(spec),lock=tag)])
        record, = load_rows(output)
        require((record["seed"],record["scene"],record["stream"]) == spec and
                record["lock"] == tag, "wrong cache")
        paths.append(output)
        if i==1 or i%8==0:
            print(i,N*len(SCENES),output.name,flush=True)
    require(lock()==tag, "program changed")
    save_rows(ARCHIVE,(next(load_rows(x)) for x in paths))
    print(digest(ARCHIVE))


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("test","freeze","run","replay"))
    args = cli.parse_args()
    if args.action=="freeze":
        print(lock(True))
    elif args.action=="test":
        for i,scene in enumerate(SCENES):
            row = run((62419910+i,scene,1624+i))
            save_rows(FOLDER/f"dev{i}.gz",[row])
            print(scene,len(row["scan"]),row["trigger"] and row["trigger"]["children"],flush=True)
    elif args.action=="replay":
        spec = next(specs())
        require(dict(run(spec),lock=lock()) == next(load_rows(ARCHIVE)), "replay mismatch")
        print("First parent intervention reproduced",spec)
    else:
        execute()
