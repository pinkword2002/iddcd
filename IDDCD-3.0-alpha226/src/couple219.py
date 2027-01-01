"""Independent study of future authorization coupling. See couple_plan219.md.

Four paths per eligible history. Each is reused intact under two pairings.
The evaluator changes only the future authorization coins after the first
receipt. World innovations, control budgets and the initial offer are fixed.
"""
from argparse import ArgumentParser
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
import json
from math import fsum, isclose, isfinite
from pathlib import Path
from random import Random
from statistics import fmean

from audit217 import Budget, DEFINITIONS, check_fee, check_six, require, usage
from audit218 import clone, record_calls
from scenes217 import SCENES, World217

HERE = Path(__file__).resolve().parent
PLAN = "bec1077ddacb29f11ead929d195dbfb2cfa1a46e46956b99f6ff5c4c787de818"
SEEDS = range(2195600,2195632)
REPS, DRAW = 50_000, 2195699
H, STEPS = 12, 1024
TAGS = ("A","B")
METRICS = ("C","brier","G","mse")


def check_sources():
    for f,digest in {**DEFINITIONS,"couple_plan219.md":PLAN}.items():
        require(sha256((HERE/f).read_bytes()).hexdigest()==digest,"source changed",f)


def fresh(seed,scene):
    from mind219 import Individual219
    return (Individual219(714,mode="adaptive219",stream=seed+40),
            World217(seed,scene),Book(seed+40))


def coins(seed,scene,tick,tag):
    require(tag in TAGS,"invalid label")
    return Random("independent219/future/"+str(seed)+"/"+scene+"/"+str(tick)+"/"+tag)


@dataclass(frozen=True,slots=True)
class Event:
    r: object
    D: float
    assigned: bool
    cross: bool
    chosen: bool
    inputs: tuple | None


class Book:
    def __init__(self,stream):
        self.draw = Random("IDDCD217/benefit/"+str(stream))
        self.cost = Budget()
        self.starts = deque(maxlen=32)
        self.last = -6
        self.trial = None
        self.miss = None

    def step(self,a,w,calls,force=None):
        n,o,d,rates = w.t+1,w.public,w.gaps,w.rates
        reads = a.queries215
        calls.clear()
        action = a.decide(o,d) if force is None else a.decide(o,d,force217=force)
        check_six(a,o,action,n,calls,self.cost.counts)
        paid = self.cost.track(a,o,action,n)
        second = a.last["kind"]=="trial"
        require(second==(self.trial is not None) and
                (not second or action in (4,5) and self.trial==(o.site,9-action)),
                "alternate key not honored",n)
        v = a._view["offer"]
        cross = bool(v and v["kind"]=="cross")
        started = bool(cross and v["chosen"])
        require(force is None or cross,"forced incomplete invitation",n)
        require(a.queries215-reads==int(bool(v and v["kind"]=="recall" and v["chosen"])),
                "unassigned lookup",n)
        if v:
            draw = self.draw.random()
            require(v["start"]==n and .1<=v["p"]<=.9 and
                    v["chosen"]==((draw<v["p"]) if force is None else force),
                    "authorization mismatch",n)
        att = a._choice219
        require(started==a._view["started"] and (att is not None)==cross,
                "inconsistent cross-check",n)
        inputs = None
        if cross:
            require(self.miss==o.site and n-self.last>=6 and (not started or action in (1,2,3)),
                    "ineligible intervention",n)
            self.last = n
            z = a._choice218
            require(att["start"]==n and att["chosen"]==started and att["p"]==v["p"]
                    and 0<=att["p_change"]<=1 and isfinite(att["gain"]) and
                    z["origin"]==o.site and z["target"]!=o.site,
                    "forecast contract",n)
            inputs = (att["p_change"],att["gain"],v["p"],z["target"],v["m0"],v["m1"])
        self.starts.append(int(started))
        require(sum(self.starts)<=4,"rolling launch limit")
        r = w.step(action,paid)
        gap,_ = check_fee(o,d,rates,action,paid,r,n)
        self.trial = (o.site,action) if action in (4,5) and not second and not any(r.intake) else None
        self.miss = o.site if second and not any(r.intake) else None
        a.receive(r)
        require(w.t==n==a.t and self.cost.last==usage(a),"clock or cost mismatch",n)
        return Event(r,gap,bool(v),cross,started,inputs)


def exogenous(w):
    """State that must agree by clock. Position-dependent observations can differ."""
    return (w.t,w.draw,w.rates,w.law,w.edges,w.regime,w.affected,w._state,
            w._shocks.getstate(),w._noise.getstate(),w._rules.getstate(),
            w._map.getstate(),w._phase_rng.getstate())


def follow(state,seed,scene,first,tag,calls):
    a,w,book = state
    t = first.r.serial
    a.benefit.coins = coins(seed,scene,t,tag)
    book.draw = coins(seed,scene,t,tag)
    path = [book.step(a,w,calls) for _ in range(H-1)]
    require(not any(x.cross for x in path[:5]),"overlapping cross invitation")
    settled = a.benefit.last
    gap = fmean([first.D]+[x.D for x in path])
    require(settled and settled["start"]==t and settled["chosen"]==first.chosen
            and isclose(settled["reward"],settled["initial"]-gap,abs_tol=2e-13,rel_tol=0.),
            "misaligned delayed reward")
    return dict(cmd="".join(str(x.r.action) for x in path),D=gap,
                draws=sum(x.assigned for x in path)),exogenous(w)


def fork(pre,seed,scene,expected,calls):
    invariant = None
    p_change,gain,p = expected.inputs[:3]
    event = dict(tick=expected.r.serial,p_change=p_change,gain=gain,
                 p=p,chosen=expected.chosen)
    for force,name in ((False,"skip"),(True,"launch")):
        a,w,book = clone(*pre) if not force else pre
        first = book.step(a,w,calls,force)
        require(first.inputs==expected.inputs,"intervention changed prediction")
        if force==expected.chosen:
            require(first==expected,"selected first step differs")
        lanes = {"first":first.r.action}
        for tag in TAGS:
            state = clone(a,w,book) if tag=="A" else (a,w,book)
            lanes[tag],label = follow(state,seed,scene,first,tag,calls)
            if invariant is None:
                invariant = label
            require(label==invariant,"inconsistent exogenous draw sequence")
        event[name] = lanes
    return event


def trial(seed,scene):
    a,w,b = fresh(seed,scene)
    pairs = []
    with record_calls() as calls:
        fact = [b.step(a,w,calls) for _ in range(STEPS)]
        a,w,b = fresh(seed,scene)
        for i,x in enumerate(fact):
            if x.cross and i+H<=STEPS:
                pairs.append(fork(clone(a,w,b),seed,scene,x,calls))
            require(x==b.step(a,w,calls),"post-fork factual contamination",i+1)
    return dict(seed=seed,scene=scene,
                cmd="".join(str(x.r.action) for x in fact),
                invitations=[x.r.serial for x in fact if x.cross],pairs=pairs)


def score(e,left,right):
    off,on = e["skip"][left],e["launch"][right]
    c = int(off["cmd"]!=on["cmd"])
    g = off["D"]-on["D"]
    return dict(C=c,brier=(e["p_change"]-c)**2,G=g,mse=(e["gain"]-g)**2)


def comparisons(e):
    aa,ab,bb,ba = (score(e,i,j) for i,j in [("A","A"),("A","B"),("B","B"),("B","A")])
    require(abs(aa["G"]+bb["G"]-ab["G"]-ba["G"])<1e-14,"marginal sum changed")
    return aa,ab,bb,ba


def validate(rows):
    require([(r["seed"],r["scene"]) for r in rows]==[(s,c) for s in SEEDS for c in SCENES],
            "incomplete sample")
    for r in rows:
        inv = r["invitations"]
        require(len(r["cmd"])==STEPS and set(r["cmd"])<=set("0123456")
                and all(1<=i<=STEPS for i in inv)
                and all(j-i>=6 for i,j in zip(inv,inv[1:])),"invalid factual schedule")
        require([x["tick"] for x in r["pairs"]]==[j for j in inv if j+H-1<=STEPS],
                "lost assignment")
        for x in r["pairs"]:
            require(.1<=x["p"]<=.9 and 0<=x["p_change"]<=1 and isfinite(x["gain"]),
                    "invalid forecast")
            a = x["launch"] if x["chosen"] else x["skip"]
            require(x["launch"]["first"] in (1,2,3) and
                    a["first"]==int(r["cmd"][x["tick"]-1]),"initial action mismatch")
            for name in ("skip","launch"):
                pair = x[name]
                for tag in TAGS:
                    q = pair[tag]
                    require(len(q["cmd"])==H-1 and set(q["cmd"])<=set("0123456") and
                            0<=q["D"]<=1 and 0<=q["draws"]<H,"invalid lane")
                if not pair["A"]["draws"]:
                    require(pair["A"]==pair["B"],"randomness without coin")
            comparisons(x)


def cluster(values):
    """Each bootstrap observation includes all overlapping windows in five scenes."""
    n = len(SEEDS)
    require(set(values)==set(SEEDS),"missing seed")
    sizes = [len(values[s]) for s in SEEDS]
    require(min(sizes)>0,"at least one seed had no qualifying episode")
    rng = Random(DRAW)
    draws = [bytes(rng.randrange(n) for _ in range(n)) for _ in range(REPS)]
    totals = [sum(sizes[i] for i in draw) for draw in draws]
    tail = int(REPS*.025/len(METRICS))
    require(tail>=1,"insufficient draws")
    out = {}
    for k in METRICS:
        numerators = [fsum(ab[k]-aa[k] for aa,ab,_,_ in values[s]) for s in SEEDS]
        delta = fsum(numerators)/sum(sizes)
        estimates = sorted(fsum(numerators[i] for i in draw)/den
                           for draw,den in zip(draws,totals,strict=True))
        lo,hi = estimates[tail],estimates[-1-tail]
        out[k] = dict(delta=delta,lo=lo,hi=hi,
                      direction="up" if lo>0 else "down" if hi<0 else "open")
    return out


def aggregate(rows):
    validate(rows)
    items = [(r["seed"],r["scene"],e,comparisons(e)) for r in rows for e in r["pairs"]]
    values = {s:[] for s in SEEDS}
    first = None
    for s,c,e,diff in items:
        values[s].append(diff)
        if first is None and diff[0]["C"]!=diff[1]["C"]:
            first = [s,c,e["tick"]]
    def group(*ix):
        return {k:fmean(q[i][k] for _,_,_,q in items for i in ix) for k in METRICS}
    constant = {name:sum(e[name]["A"]["cmd"]!=e[name]["B"]["cmd"] for _,_,e,_ in items)
                for name in ("skip","launch")}
    changed = sum(q[0]["C"]!=q[1]["C"] for _,_,_,q in items)
    altered = sum(q[0]["C"]+q[2]["C"]!=q[1]["C"]+q[3]["C"] for _,_,_,q in items)
    error = max(abs(q[0]["G"]+q[2]["G"]-q[1]["G"]-q[3]["G"]) for _,_,_,q in items)
    return dict(n=len(items),stages=len(rows),factual_steps=len(rows)*STEPS,
                replay_steps=len(rows)*STEPS,branch_steps=len(items)*(2+4*(H-1)),
                censored=sum(len(r["invitations"]) for r in rows)-len(items),
                common=group(0),independent=group(1),tests=cluster(values),
                symmetric_common=group(0,2),symmetric_cross=group(1,3),
                max_identity_error=error,symmetric_changes=altered,
                own_action_changes=constant,changed_labels=changed,first_change=first)


def run():
    check_sources()
    rows = []
    for index,s in enumerate(SEEDS,1):
        rows.extend(trial(s,c) for c in SCENES)
        print("completed",index,"of",len(SEEDS),flush=True)
    return dict(plan=PLAN,draw=DRAW,reps=REPS,stream_offset=40,
                results=aggregate(rows),trajectories=rows)


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quick",action="store_true",help="recompute archived statistics")
    mode.add_argument("--check",action="store_true",help="full fresh simulation and comparison")
    parser.add_argument("--out",type=Path,default=HERE/"couple219.json")
    args = parser.parse_args()
    check_sources()
    if args.quick:
        x = json.loads(args.out.read_text(encoding="utf-8"))
        require((x["plan"],x["draw"],x["reps"],x["stream_offset"])==(PLAN,DRAW,REPS,40),
                "metadata mismatch")
        require(x["results"]==aggregate(x["trajectories"]),"statistics changed")
    else:
        x = run()
        raw = json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,
                         separators=(",",":"))+"\n"
        if args.check:
            require(raw==args.out.read_text(encoding="utf-8"),"simulation changed")
        else:
            args.out.write_text(raw,encoding="utf-8")
    print(json.dumps(x["results"],indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()
