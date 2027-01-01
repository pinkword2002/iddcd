"""Pre-birth prediction evaluated on a child's first nomination, without survival selection.

Only the evaluation code knows the independent continuations. The real trajectory
uses the frozen policy, including its original random stream and learning rule.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import zip_longest
import json
from math import sqrt
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from calibrate221 import calendar
from check218 import require
from check224 import expected, predictions, same
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
import horizon224 as h
import horizon224_check as hc
from horizon224_v224 import external
from rights224 import Rights224
from stats220 import paired, resamples

FIRST, SIZE, DRAW, REPS = 32470000, 64, 32470993, 50000
CASES = ("pair", "relay")
LOCK = HERE/"birth224_lock.json"
FOLDER = HERE/".runtime"/"birth224"
DATA = HERE/"birth224.jsonl.gz"
RESULT = HERE/"birth224.json"


def specs():
    rng = Random("IDDCD/224/pre-birth")
    for seed in range(FIRST, FIRST+SIZE):
        stream = rng.getrandbits(64)
        for scene in CASES:
            yield seed, scene, stream


def contract():
    files = ("birth224.py","birth224_plan.md","check224.py","stats220.py",
             "calibrate221.py","check218.py","horizon224_check.py")
    return dict(horizon=h.check(224), first=FIRST, size=SIZE, seed=DRAW, reps=REPS,
                files={f:digest(HERE/f) for f in files})


def check():
    require(contract()==json.loads(LOCK.read_bytes()), "pre-birth contract changed")
    return digest(LOCK)


def select(events, kids):
    """Times count completed actions. No assignments, scores or future survival used."""
    seen = set()
    for t, ids, *_ in events:
        if t+h.FOLLOW>h.STEPS:
            break
        targets = [i for i in ids if i in kids and i not in seen]
        if targets:
            yield t, targets
        seen.update(ids)


def simulate(spec):
    # Observe exactly one unmodified natural trajectory. No observer on its
    # duplicate, on its branches or on later uses of the controller.
    births, opened, settled = [], [], []
    add, begin, end, roll = Rights224._add, Rights224._open, Rights224._finish, h.roll

    def new(g, *args, **kw):
        node = add(g, *args, **kw)
        if node is not None and node.parents and node.source:
            births.append([node.uid,node.born,node.operation,node.sign,list(node.parents),
                           g.profile[node.uid]["prebirth"]])
        return node

    def start(g, *args, **kw):
        result = begin(g, *args, **kw)
        opened.append([[i, list(info[2]), info[3]] for i,info in
                       zip(g.opened["ids"],g.opened["young"],strict=True)])
        return result

    def finish(g, b, t, late):
        info = end(g,b,t,late)
        if late:
            settled.append([b["start"]-1,external(info)])
        return info

    def observe(actor, env, line, calls, tally, version, event=None, code=None):
        if event is not None:
            return roll(actor,env,line,calls,tally,version,event,code)
        with patch.object(Rights224,"_add",new), patch.object(Rights224,"_open",start), \
             patch.object(Rights224,"_finish",finish):
            result = roll(actor,env,line,calls,tally,version)
            g=actor.network222
            require(g.meter["external_births"]==len(births) and g.meter["starts"]==len(opened)
                    and g.counts224["delayed"]==len(settled), "observer missed a birth or window")
            return result

    def sampling(events):
        return select(events, {b[0] for b in births})

    with patch.object(h,"roll",observe), patch.object(h,"sample",sampling):
        row = h.run(spec,224)
    return dict(row,births=births,proposals=opened,settled=settled)


def forecasts(births, updates):
    """Independent event ledger. Birth precedes the same-clock settlement."""
    history = {}
    result = {}
    agenda = [(b[1],0,b) for b in births]+[(t,1,values) for t,values in updates]
    for t,kind,record in sorted(agenda,key=lambda item:item[:2]):
        if not kind:
            uid,born,how,sign,parents,pred = record
            require(uid not in result and how in ("differentiated","fused") and
                    sign in (0,1) and parents and all(0<i<uid for i in parents),
                    "invalid birth")
            def mean(key):
                w,x = history.get(key,(0.,0.))
                return x/(10+w)
            require(same(pred,mean((how,sign))),"leaked family forecast",uid,born)
            result[uid] = dict(born=born,family=pred,pooled=mean("all"),zero=0.,
                               operation=how,sign=sign)
        else:
            for uid,credit in record:
                if uid not in result:
                    continue
                parent = result[uid]
                for key in ((parent["operation"],parent["sign"]),"all"):
                    w,x = history.get(key,(0.,0.))
                    history[key] = (.93*w+1,.93*x+credit)
    return result


def accounting(row, states, costs):
    path, births, late = row["path"], row["births"], row["settled"]
    events = path["events"]
    meta = {b[0]:b for b in births}
    require(len(meta)==len(births),"duplicate birth")
    seen = set()
    first = {}
    for event,data in zip(events,row["proposals"],strict=True):
        t,ids = event[:2]
        require(ids==[q[0] for q in data],"stale identities")
        for uid,parents,pred in data:
            if parents:
                require(uid in meta and meta[uid][1]<=t and meta[uid][4:]==[parents,pred],
                        "changed frozen child prediction")
                first.setdefault(uid,t)
                seen.add(uid)
            else:
                require(uid not in meta and pred is None,"missing family membership")
    gaps = [s[1] for s in states]
    burden = [hc.burden(gaps[0]),*costs]
    baselines = predictions(burden,gaps,[e[0]+1 for e in events])
    complete = [e for e in events if e[0]+48<=h.STEPS]
    updates = []
    for (at,info),event in zip(late,complete,strict=True):
        t,ids,p,z,tape = event
        require(t==at and z in info["match"] and set(info["match"])<=set(h.arms(len(ids))) and
                len(set(info["match"]))==len(info["match"]), "invalid settlement")
        members = [sum(1<<j for j,x in enumerate(word) if x=="1") for word in info["match"]]
        b = baselines[t+1,48]
        correct = expected(costs[t:t+48],48,p,members,b)
        require(same(correct,(info["mean"],info["credit"],info["synergy"])) and
                same(b,info["anchor"]) and same(burden[t],info["origin"]),"wrong credit",t)
        updates.append((t+48,list(zip(ids,info["credit"],strict=True))))
    counts = Counter(born=len(meta),never=len(meta)-len(seen),nominated=len(seen),
                     too_late=sum(t>h.STEPS-h.FOLLOW for t in first.values()),
                     settlements=len(late),scenes=1)
    return forecasts(births,updates), first, counts


def inspect(row,spec):
    seed,scene,stream = spec
    require(tuple(row[x] for x in ("seed","scene","stream","version"))==(*spec,224),
            "wrong birth sample")
    initial,ticks,*_ = calendar(seed,scene,h.STEPS)
    known,states,costs = hc.verify(row["path"],initial,ticks,stream)
    book,first,counts = accounting(row,states,costs)
    events = row["path"]["events"]
    offsets = {}
    prior = 0
    for event in events:
        offsets[event[0]] = event,prior
        prior += len(event[1])
    due = {uid:t for uid,t in first.items() if t<=h.STEPS-h.FOLLOW}
    observed = {}
    items = []
    used = set()
    for trial in row["forks"]:
        t,pool = trial["at"],trial["paths"]
        event,skip = offsets[t]
        require(t not in used and trial["tags"] and pool[event[3]]["events"]==
                [e for e in events if t<=e[0]<t+h.FOLLOW],"wrong branch schedule")
        used.add(t)
        detail = hc.examine(pool,event,t,known,states,ticks,stream,skip,224)
        counts.update(branches=len(pool),openings=1)
        for uid in trial["tags"]:
            require(uid not in observed and uid in event[1] and due.get(uid)==t,
                    "late or repeated child")
            observed[uid]=t
            j=event[1].index(uid)
            eff = {str(k):detail["contrast"][k]["nodes"][j]["truth"] for k in (48,192)}
            items.append(dict(book[uid],id=uid,step=t+1,scene=scene,effects=eff))
    require(observed==due and len(due)==counts["nominated"]-counts["too_late"],
            "missing first nomination")
    counts.update(tested=len(items),nonzero=sum(q["family"]!=0 for q in items),
                  scenes_with_child=int(bool(items)),scenes_with_forecast=int(any(q["family"] for q in items)))
    counts["physical_steps"]=h.STEPS+h.FOLLOW*counts["branches"]
    counts["executed_steps"]=counts["physical_steps"]+h.STEPS
    require(sum(row["routes"].get(v,0) for v in ("normal","direct","familiar"))==
            counts["executed_steps"],"route count")
    return items,counts


def squared(item,k,key):
    return (item[key]-item["effects"][k])**2


def difference(scene,k,base):
    return fmean(squared(x,k,"family")-squared(x,k,base) for x in scene) if scene else 0.


def summarize(groups):
    require(len(groups)==SIZE and all(len(w)==2 for w in groups),"unpaired birth scenes")
    draws = resamples(SIZE,DRAW,REPS)
    all_items = [x for w in groups for scene in w for x in scene]
    tests,desc = {},{}
    for k in ("48","192"):
        for base in ("zero","pooled"):
            diffs = [fmean(difference(s,k,base) for s in world) for world in groups]
            tests[k+"-"+base] = dict(paired(diffs,draws,4,strict=True),by_world=diffs)
        delta = [(x["family"],x["effects"][k]) for x in all_items if x["family"]]
        scores = {key:sqrt(fmean(squared(x,k,key) for x in all_items)) if all_items else None
                  for key in ("zero","pooled","family")}
        desc[k] = dict(rmse=scores,correct=sum(x*y>0 for x,y in delta),
            opposite=sum(x*y<0 for x,y in delta),tie=sum(y==0 for x,y in delta),
            nonzero_effect=sum(x["effects"][k]!=0 for x in all_items))
    return dict(tests=tests,descriptive=desc,
                supported=all(tests["48-"+base]["passed"] for base in ("zero","pooled")))


def analyze(source):
    tag = check()
    people = {}
    counts = Counter()
    for spec,row in zip_longest(specs(),load_rows(source)):
        require(spec and row and row["lock"]==tag,"incomplete or mismatched birth archive")
        sample,totals = inspect(row,spec)
        counts.update(totals)
        people.setdefault(str(spec[0]),[]).append(sample)
    counts.update(worlds=len(people),worlds_with_child=sum(any(x) for x in people.values()))
    return dict(lock=tag,archive=digest(source),coverage=dict(counts),items=people,
                **summarize(list(people.values())))


def generate(base,dest):
    tag = check()
    base.mkdir(parents=True,exist_ok=True)
    parts = []
    for i,spec in enumerate(specs(),1):
        name = base/(tag[:12]+"-"+str(spec[0])+"-"+spec[1]+".gz")
        if not name.exists():
            save_rows(name,[dict(simulate(spec),lock=tag)])
        row, = load_rows(name)
        require(row["lock"]==tag and tuple(row[k] for k in ("seed","scene","stream"))==spec,
                "inconsistent resume")
        parts.append(name)
        if i%8==0:
            print(i,2*SIZE,flush=True)
    require(check()==tag,"changed sources")
    save_rows(dest,(next(load_rows(name)) for name in parts))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("task",choices=("freeze","run","check","replay"))
    p.add_argument("--folder",type=Path,default=FOLDER)
    p.add_argument("--source",type=Path,default=DATA)
    p.add_argument("--out",type=Path,default=RESULT)
    args=p.parse_args()
    if args.task=="freeze":
        if not LOCK.exists():
            save_json(LOCK,contract())
        print(check())
    elif args.task=="replay":
        first=next(specs())
        require(dict(simulate(first),lock=check())==next(load_rows(args.source)),"birth replay")
        print(first,"matched")
    else:
        if args.task=="run":
            require(not args.source.exists() and not args.out.exists(),"choose fresh files")
            generate(args.folder,args.source)
        report=analyze(args.source)
        if args.task=="run":
            save_json(args.out,report)
        else:
            require(report==json.loads(args.out.read_bytes()),"changed birth results")
        print(jsonline(report["coverage"]),report["supported"])
