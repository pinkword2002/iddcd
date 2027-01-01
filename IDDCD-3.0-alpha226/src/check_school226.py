"""Audit demonstration assignment, held-history fidelity and live access.

No fitted program, count or clock from the candidate is used as an answer.
The evaluator reconstructs the demonstration tape after the experiment.
Only rival rules outside the timing language use their own mask functions.
"""
from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
import json
from unittest.mock import patch

from analysis225 import finalize
from calibrate221 import calendar
from calendar226 import numeric, CUT
from check225 import measured, replay
from data219 import HERE, digest, jsonline
from factor_verify225 import Reader, mask
from horizon224 import unpack
from lab225 import require, readback
import proof226 as proof
import bench226 as b
import school226 as sc


def verify_world(seed,scene):
    root,ticks,*_ = numeric(seed)
    if scene=="dense":
        initial,prior,*_ = calendar(seed,"relay",2240)
        require(initial==root,"different plants")
        ticks[:CUT] = prior[:CUT]
    return root,ticks[:sc.N]


def sources(events):
    """Audit-only masks on the reference recipient's actual paid history."""
    programs = {k:proof._Clock((2,0,span,tail)) for k,(span,tail) in sc.TIMES.items()}
    others = {k:sc.source(k) for k in sc.TUTORS if k not in programs}
    steps = {x.t:x for x in proof._hits(events,sc.N)}
    book = {}
    last = -64
    views = {k:{} for k in sc.TUTORS}
    for t in range(1,sc.N):
        h = steps.get(t)
        if h is not None:
            site = h.bit.bit_length()-1
            if h.old is not None and h.old!=h.new:
                last = t
            for alg in programs.values():
                alg.update(h)
            for alg in others.values():
                alg.observe(t,site,h.old,h.new)
            book[site] = h.new, 0, t-1, 0
        if t<=CUT and (t%4 or t-last>=64):
            if t<CUT:
                continue
        for k in sc.TUTORS:
            val = programs[k].mask(t) if k in programs else mask(others[k].mask(t,book))
            views[k][t] = val,len(book)
    return steps,views


def lessons(steps, views, seed, stream):
    gold = proof._labels(steps,CUT,"adaptive226",stream)
    require({t:views["standard"][t] for t in gold}==gold,"inconsistent labels")
    channels = {k:{t:views[k][t] for t in gold} for k in views}
    channels["sham"] = proof._labels(steps,CUT,"sham226",stream)
    panel = sc.order(seed)
    selected = [{t:channels[k][t] for t in gold if t//4%3==j} for j,k in enumerate(panel)]
    require(sum(map(len,selected))==len(gold),"duplicated panel data")

    def fit(labels):
        # _training uses the same grammar through proof's independent bitset
        # interpreter. Its sham mode permits a teacher outside this language.
        with patch.object(proof,"_labels",return_value=labels):
            return proof._training(steps,CUT,"sham226",stream)
    single = {k:fit(x) for k,x in channels.items()}
    single["self"] = proof._training(steps,CUT,"native226",stream)
    rows = [fit(x) for x in selected]
    merged = {t:v for r in selected for t,v in r.items()}
    stats = dict(teacher_calls=len(merged),teacher_labels=sum(n for _,n in merged.values()),
                 teacher_positive=sum(m.bit_count() for m,_ in merged.values()),
                 teacher_receipts=sum(t<=CUT for t in steps))
    return single,rows,stats


def choose(name,map_,options,stats):
    if name not in sc.PANEL:
        chosen = map_["standard" if name=="timer" else name]
        return deepcopy(chosen),0 if chosen[0] else None
    keep = sc.SLOTS.index(name) if name in sc.SLOTS else None
    tab = []
    for j,(_,_,test,p,_,_) in enumerate(options):
        active = (keep is None or j==keep)
        score = (test.correct-.47*test.checked)/(test.checked+6.)**.5
        tab.append((j,p["expr"] if active else None,test.checked,test.correct,
                    score,active and test.live))
    eligible = [(score,-j) for j,_,_,_,score,live in tab if live and score>0.]
    selected = -max(eligible)[1] if eligible else None
    clock,winner,e,p,_,_ = deepcopy(options[selected or 0])
    if selected is None:
        clock = None
        p["expr"] = None
        e.live = False
        if keep not in (None,0):
            p["cap"] = 0
            e.grants = 0
    return (clock,winner,e,p,tab,stats),selected


def fidelity(steps,views,model):
    """The proposed timing expression before adjudication, on a single trajectory."""
    clock = deepcopy(model[0])
    counts = {k:Counter() for k in views}
    for t in range(CUT,sc.N):
        if t>CUT and t in steps and clock is not None:
            clock.update(steps[t])
        actual = 0 if clock is None else clock.mask(t)
        for k,source in views.items():
            target,n = source[t]
            out = counts[k]
            out["n"] += n
            out["target"] += target.bit_count()
            out["pred"] += actual.bit_count()
            out["tp"] += (target&actual).bit_count()
            out["error"] += (target^actual).bit_count()
    return counts


def events_and_plans(root,ticks,warm,path,item):
    reader = Reader(root)
    events = []
    plans = list(b.plans(item,path))
    for t,(mark,tick) in enumerate(zip(warm+path,ticks,strict=True)):
        if t>=CUT:
            row = plans[t-CUT]
            require(row["high"]==reader.high() and row["lens"]==mask(reader.scope()),
                    "bad teacher signal access",t)
        if mark[1]&32:
            s = reader.state[0]
            prev = reader.versions.book.get(s,(None,))[0]
            events.append((t+1,s,prev,tick[2][s]))
        reader.advance(mark,tick)
    return events,plans


def direct_timer(root,ticks,head,path):
    rd = Reader(root)
    tape = []
    lenses = []
    for t, (mark,tick) in enumerate(zip(head+path,ticks,strict=True)):
        s = rd.state[0]
        if mark[1]&32:
            past = rd.versions.book.get(s,(None,))[0]
            tape.append((t+1,s,past,tick[2][s]))
        if t>=CUT:
            lenses.append(mask(rd.scope()))
        rd.advance(mark,tick)
    history = {e.t:e for e in proof._hits(tape,sc.N)}
    node = proof._Clock((2,0,24,6))
    for t in range(1,sc.N):
        if t in history:
            node.update(history[t])
        if t>=CUT:
            require(path[t-CUT][2]==node.mask(t)&~lenses[t-CUT],"direct timer mask")


def check_one(spec,row):
    seed,group,stream = spec
    root,ticks = verify_world(seed,group)
    order = sc.order(seed)
    require(tuple(row["order"])==order and set(row["arms"])==set(sc.ARMS),"sources")
    head = unpack(row["prefix"],CUT)
    later,_,_ = replay(head,root,ticks)
    first = row["arms"]["self"]
    ref = unpack(first["actions"],sc.N-CUT)
    paid,ref_plans = events_and_plans(root,ticks,head,ref,first)
    steps,views = sources(paid)
    fixed,options,stats = lessons(steps,views,seed,stream)
    report = {}
    for k in sc.ARMS:
        item = row["arms"][k]
        path = unpack(item["actions"],sc.N-CUT)
        measured(item,path,head,CUT,ticks,later)
        if k=="timer":
            direct_timer(root,ticks,head,path)
            continue
        if k=="self":
            events,plans = paid,ref_plans
        else:
            events,plans = events_and_plans(root,ticks,head,path,item)
        require([v for v in events if v[0]<=CUT]==[v for v in paid if v[0]<=CUT],
                "different tutoring histories")
        model,idx = choose(k,fixed,options,stats)
        clock,_,test,p,tab,teacher = model
        pre = item["pre"]
        checks = dict(p,confidence=test.confidence,checked=test.checked,correct=test.correct,
                      live=test.live,grants=test.grants,revoked=test.revoked,rights=int(clock is not None))
        proof._compare(pre,dict(program=checks,selected=idx,sources=tab),"withdrawal")
        require(pre["selected"]==item["new"]["selected"],"source changed")
        copy = dict(item["new"],selected=0 if clock else None)
        if k in (*sc.TUTORS,"panel","sham"):
            report[k] = fidelity(steps,views,model)
        with patch.object(proof,"_training",return_value=model):
            proof.verify(events,plans,steps=sc.N,mode="mute226" if k=="mute" else "adaptive226",
                         final=copy,teacher=item["teacher"])
    whom = row["arms"]["panel"]["pre"]["selected"]
    slot = sc.SLOTS[whom] if whom is not None else "self"
    require(row["arms"]["panel"]["actions"]==row["arms"][slot]["actions"] and
            first["actions"]==row["arms"]["mute"]["actions"],"selection intervention")
    return report


if __name__=="__main__":
    a = ArgumentParser()
    a.add_argument("--write",action="store_true")
    a.add_argument("--dev",action="store_true")
    args = a.parse_args()
    if args.dev:
        for s in (32600300,32600303):
            spec,row = json.loads((HERE/".runtime"/f"school{s}.json").read_text())
            print(spec,check_one(spec,row)["standard"]["standard"],flush=True)
    else:
        tasks = sc.specs()
        sample = {}
        for spec,row in zip(tasks,readback(sc.NAME,sc.check(),tasks),strict=True):
            tag = spec[1]+"-"+str(spec[0]%2)
            if tag not in sample:
                require(jsonline(sc.simulate(spec,False))==jsonline(row),"unequal cold control",spec)
                sample[tag] = spec
        finalize("sample_school226.json",dict(sample=sample,paid=len(sample)*sc.N*len(sc.ARMS),
                 lock=sc.check(),archive=digest(HERE/(sc.NAME+".jsonl.gz"))),args.write)
