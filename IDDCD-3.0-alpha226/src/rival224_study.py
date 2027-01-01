"""Predeclared 2 x 2 duration challenge to 224 and a one-threshold comparator."""
from argparse import ArgumentParser
import ast
from collections import Counter
import json
from pathlib import Path
from random import Random
from statistics import fmean, median
from time import process_time_ns
from unittest.mock import patch

import audit221
from audit217 import check_six
from audit218 import record_calls
import bench222 as b
import bench223 as b223
from check218 import require
from data219 import HERE, digest, jsonline, save_json, load_rows, save_rows
from mind223 import Individual223
from network222 import Network222
from prev212 import Habitat212
from rival224 import Expiry224, Rival224, FLOOR
from rival224_check import verify_block
from scenarios221 import Segment, signature
from signals221 import cached
from stats220 import paired, resamples

R,A,B,C,F = MODES = ("rival224","adaptive224","adaptive223","adaptive222","nodirection224")
CASES = ("8-8","8-32","32-8","32-32")
WORLD = range(52410000,52410040)
T, WARM = 2240, 1024
N = T-WARM
COINS, BOOT, COUNT = 52419001,52419002,50_000
LIMITS = {"C":.005,"D":.005,"L":25,"Y":12}
CONTRASTS = ((R,A),(R,B),(R,C),(R,F),(A,B))
LOCK = HERE/"rival224_lock.json"
BASE = HERE/"rival224_prelock.json"


def sources(attach=True):
    queue = ["rival224.py","rival224_plan.md","rival224_study.py",
             "rival224_check.py","test_rival224.py","test_rival224_study.py",
             "scenarios221.py","audit221.py","audit_check221.py","prev212.py",
             "rival222.py","signals221.py","network222.py","mind222.py","stats220.py",
             "bench216.py","bench221.py","belief221.py","check218.py","physical221.py"]
    if attach:
        require(json.loads(BASE.read_bytes()) == sources(False), "expired preliminary lock")
        queue.extend(["mind224.py",BASE.name])
    files = {}
    while queue:
        name = queue.pop()
        if name in files:
            continue
        files[name] = digest(HERE/name)
        if name.endswith("224.py"):
            for node in ast.walk(ast.parse((HERE/name).read_bytes())):
                if isinstance(node,ast.ImportFrom) and node.module:
                    linked = [node.module+".py"]
                elif isinstance(node,ast.Import):
                    linked = [m.name+".py" for m in node.names]
                else:
                    continue
                queue.extend(Path(f).name for f in linked if "224" in f and (HERE/f).is_file())
    require(files["rival224.py"] == "45b0d0fd914389b02f51028f21d255d6fb05e5990130533f68e7dfe92147e1ea"
            and files["rival224_plan.md"] == "5bf1b96c029af1f0a482219f9717f0a3048bca2c04b6307944e984d9efbdcfb6",
            "rival or plan changed")
    return dict(files=files,predecessor=b223.lock(),seeds=list(WORLD),random=[COINS,BOOT,COUNT],
                cases=list(CASES),modes=list(MODES),steps=T,warm=WARM)


def verify_lock():
    require(json.loads(LOCK.read_bytes()) == sources(), "frozen inputs changed")
    return digest(LOCK)


class FreeSign(Expiry224):
    """The fitted comparator, removing direction matching alone."""
    def evaluate(self,x,ready,record=False):
        valid = not (self.disabled or self.urgent or self.duration is None)
        keep = [(w,p) for w,p in ready if not p.source or valid and p.live and p.margin > FLOOR]
        return Network222.evaluate(self,x,keep,record)


class Ablation(Rival224):
    def _reset222(self):
        super()._reset222()
        self.network222 = FreeSign()


def actor(mode,stream):
    if mode == A:
        from mind224 import Individual224
        return Individual224(714,mode=mode,stream=stream,teacher_steps=WARM)
    if mode == R:
        return Rival224(714,stream=stream)
    if mode == F:
        return Ablation(714,stream=stream)
    if mode == B:
        return Individual223(714,stream=stream)
    require(mode == C,"unknown controller")
    return b.make(C,stream)


def habitat(k,scene,n):
    require(scene in CASES and n == T, "unknown held-out calendar")
    early, late = map(int,scene.split("-"))
    w = Habitat212(k,"pristine")
    original = w.law.copy()
    parts = [Segment(192,original)]
    for j,e in enumerate(audit221.phases(k,original)):
        active = early if j < 9 else late
        parts.extend((Segment(18,original,e.closed),Segment(12,e.lead,e.hidden),
                      Segment(active,e.pair),Segment(66-active,original)))
    parts.append(Segment(128,original))
    require(sum(p.count for p in parts) == T, "calendar length")
    return w,parts


def jobs():
    rng = Random(COINS)
    for i,k in enumerate(WORLD):
        coin = rng.getrandbits(64)
        for j,c in enumerate(CASES):
            yield k,c,coin,(i*4+j)%len(MODES)


def trial(k,c,key,m):
    with cached(),record_calls() as audit:
        a = actor(m,key)
        decide, feedback = a.decide,a.receive
        cpu = [0,0]
        paths = Counter()
        def step(o,d):
            phase = int(a.t >= WARM)
            start = process_time_ns()
            cmd = decide(o,d)
            cpu[phase] += process_time_ns()-start
            check_six(a,o,cmd,a.t+1,audit,paths)
            audit.clear()
            return cmd

        def receive(r):
            phase = int(a.t >= WARM)
            start = process_time_ns()
            feedback(r)
            cpu[phase] += process_time_ns()-start

        with patch.object(a,"decide",step),patch.object(a,"receive",receive), \
                patch.object(b,"world",habitat),patch.object(b,"make",return_value=a):
            row = b.trial(k,c,key,T,m)
        row["routes"] = dict(paths)
        if m in (R,F):
            row["duration"] = a.network222.duration
        if m == R:
            row["meter"] = a.meter224()
    return row,cpu


def precompute(cache):
    """Run only those arms preceding A in the fixed order. Freeze A separately."""
    require(json.loads(BASE.read_bytes()) == sources(False), "preliminary inputs changed")
    stamp = digest(BASE)
    cache.mkdir(exist_ok=True,parents=True)
    for j,job in enumerate(jobs()):
        if LOCK.exists():
            break
        k,c,key,i = job
        path = cache/f"prefix-{k}-{c}.jsonl.gz"
        if path.exists():
            continue
        arms,cost = {},{}
        for m in MODES[i:]+MODES[:i]:
            if m == A:
                break
            arms[m],cost[m] = trial(k,c,key,m)
        save_rows(path,[dict(job=list(job),arms=arms,ns=cost,stamp=stamp)])
        if j%4==3:
            print("precomputed",j//4+1,flush=True)
    require(json.loads(BASE.read_bytes()) == sources(False), "preliminary inputs changed")


def play(job,stamp,cache=None):
    k,c,key,i = job
    arms,cost = {},{}
    order = MODES[i:]+MODES[:i]
    path = cache/f"prefix-{k}-{c}.jsonl.gz" if cache else None
    if path and path.exists():
        pre, = load_rows(path)
        arms,cost = pre["arms"],pre["ns"]
        require(pre["job"] == list(job) and pre["stamp"] == digest(BASE) and
                set(arms) == set(cost) == set(order[:order.index(A)]), "unknown prefix")
    for m in order:
        if m not in arms:
            arms[m],cost[m] = trial(k,c,key,m)
    return dict(seed=k,case=c,stream=key,order=i,lock=stamp,arms=arms,
                calendar=signature(habitat(k,c,T)[1])),dict(seed=k,case=c,order=i,ns=cost)


def identity(raw,cpu,job,stamp):
    k,c,_,i = job
    require((raw["seed"],raw["case"],raw["stream"],raw["order"]) == job
            and raw["lock"] == stamp and set(raw["arms"]) == set(MODES),"unmatched run")
    require((cpu["seed"],cpu["case"],cpu["order"]) == (k,c,i)
            and set(cpu["ns"]) == set(MODES) and
            all(len(p)==2 and all(type(x) is int and x>0 for x in p)
                for p in cpu["ns"].values()), "unmatched timer")


def simulate(folder,cache):
    stamp = verify_lock()
    require(not any((folder/f).exists() for f in
            ("rival224.jsonl.gz","rival224.json","rival224_cost.json")), "choose new output")
    cache.mkdir(exist_ok=True,parents=True)
    times = []
    def rows():
        for step,job in enumerate(jobs(),1):
            key,c,*_ = job
            path = cache/f"{key}-{c}.jsonl.gz"
            if not path.exists():
                save_rows(path,play(job,stamp,cache))
            raw,cpu = load_rows(path)
            identity(raw,cpu,job,stamp)
            times.append(cpu)
            yield raw
            if step%4 == 0:
                print("world",step//4,len(WORLD),flush=True)
        require(verify_lock() == stamp, "inputs changed while running")
    path = folder/"rival224.jsonl.gz"
    save_rows(path,rows())
    timing = {m:dict(total=median(sum(q["ns"][m])/T/1000 for q in times),
                     post=median(q["ns"][m][1]/N/1000 for q in times)) for m in MODES}
    save_json(folder/"rival224_cost.json",dict(lock=stamp,archive=digest(path),samples=times,
                                              median_us=timing))


def inference(worlds):
    draws = resamples(len(WORLD),BOOT,COUNT)

    def value(left,right,field,interaction=False):
        deltas = []
        for block in worlds:
            def metric(case,method):
                x = block[case][method]["post"][field]
                return round(N*x) if field in ("C","S") else x
            scale = 2*N if field in ("S","C") else 2
            change = [metric(c,left)-metric(c,right) for c in CASES]
            s = change[1]+change[2]
            if interaction:
                s -= change[0]+change[3]
            deltas.append(s/scale)
        result = paired(deltas,draws,6 if field=="S" else 20,LIMITS.get(field,0.),
                        strict=field=="S")
        if field=="S":
            exact = [round(x*2*N) for x in deltas]
            total = sum(exact)
            stable = all((total-v)*total>0 for v in exact)
            result["stable"] = stable
            result["confirmed"] = (stable and len(exact)-exact.count(0) >= 12
                                   and (result["improved"] or result["worse"]))
        return result

    primary,safety,advantages = {},{},[]
    for u,v in CONTRASTS:
        pair = u+"-"+v
        q = primary[pair] = value(u,v,"S")
        checks = safety[pair] = {field:value(u,v,field) for field in LIMITS}
        if q["confirmed"] and q["improved"] and all(z["passed"] for z in checks.values()):
            advantages.append(pair)
    primary["interaction"] = value(R,A,"S",True)
    return dict(primary=primary,safety=safety,protected=advantages)


def analyze(folder):
    stamp = verify_lock()
    raw = folder/"rival224.jsonl.gz"
    timing = json.loads((folder/"rival224_cost.json").read_bytes())
    require(timing["archive"] == digest(raw) and timing["lock"] == stamp,"timer archive")
    groups,rows = [],[]
    totals = Counter()
    gates = Counter()
    differences = Counter()
    for job,row,ns in zip(jobs(),load_rows(raw),timing["samples"],strict=True):
        identity(row,ns,job,stamp)
        rows.append(row)
        arm = row["arms"][R]
        gates.update({k:v for k,v in arm["meter"].items() if type(v) is int and k!="duration"})
        gates["external_votes"] += arm["network"]["external_votes"]
        gates["external_pivotal"] += arm["network"]["external_pivotal"]
        leading = b.decode(arm["actions"],T)[3*WARM::3]
        for m in (A,B,C,F):
            trace = b.decode(row["arms"][m]["actions"],T)[3*WARM::3]
            differences[m] += any((a&7) != (z&7) for a,z in zip(leading,trace,strict=True))
        if len(rows) == 4:
            totals.update(verify_block(rows))
            groups.append({x["case"]:x["arms"] for x in rows})
            rows = []
    require(len(groups) == len(WORLD) and not rows and totals["steps"] == 1792000, "cohort")
    timing_check = {m:dict(total=median(sum(q["ns"][m])/T/1000 for q in timing["samples"]),
                     post=median(q["ns"][m][1]/N/1000 for q in timing["samples"])) for m in MODES}
    require(timing_check == timing["median_us"], "timing estimates")

    def averages(cases):
        return {m:{f:fmean(block[c][m]["post"][f] for block in groups for c in cases)
                     for f in ("S","D","C","L","Y","fees","paid","hits")} for m in MODES}
    duration = {c:[block[c][R]["duration"] for block in groups] for c in (CASES[0],CASES[-1])}
    require(all(g[CASES[0]][R]["duration"] == g[CASES[1]][R]["duration"]
                and g[CASES[2]][R]["duration"] == g[CASES[3]][R]["duration"] for g in groups),
            "future condition contaminated the duration fit")
    return dict(lock=stamp,archive=digest(raw),worlds=len(groups),audited=dict(totals),
                cases={c:averages([c]) for c in CASES},changed=averages(CASES[1:3]),
                unchanged=averages(CASES[::3]),duration=duration,different_actions=dict(differences),
                gates=dict(gates),**inference(groups))


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("task",choices=("prelock","prime","freeze","run","check","replay"))
    cli.add_argument("--out",type=Path,default=HERE)
    cli.add_argument("--cache",type=Path)
    options = cli.parse_args()
    if options.task == "prelock":
        require(not BASE.exists(),"inputs already frozen")
        save_json(BASE,sources(False))
        print(digest(BASE))
    elif options.task == "prime":
        precompute(options.cache or options.out/".runtime"/"rival224")
    elif options.task == "freeze":
        require(not LOCK.exists(),"already frozen")
        save_json(LOCK,sources())
        print(verify_lock())
    elif options.task == "replay":
        stamp = verify_lock()
        sample = load_rows(options.out/"rival224.jsonl.gz")
        target = next(x for x in sample if x["case"] == "32-8")
        job = next(q for q in jobs() if q[1] == "32-8")
        require(jsonline(play(job,stamp)[0]) == jsonline(target),"failed exact replay")
        print(job,"reproduced")
    else:
        report = options.out/"rival224.json"
        if options.task == "run":
            cache = options.cache or options.out/".runtime"/"rival224"
            simulate(options.out,cache)
        output = analyze(options.out)
        if options.task == "run":
            save_json(report,output)
        else:
            require(json.loads(report.read_bytes()) == output, "different statistics")
        print(jsonline(output["primary"]),jsonline(output["audited"]))
