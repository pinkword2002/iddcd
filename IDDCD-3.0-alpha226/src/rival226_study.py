"""Paired withdrawal test under return of prior roles and persistent reassignment."""
from argparse import ArgumentParser
import ast
from base64 import b64encode
from collections import Counter
from hashlib import sha256
import json
from random import Random
from statistics import fmean, median
from struct import pack

from audit219 import Shock
from audit220 import NoWorld
from calibrate221 import world
from check218 import require
from data219 import HERE, digest, load_rows, save_json, save_rows
from kernel225 import FILES
from lab225 import bind, bitmask, clone, contract, monitored, receipt, tick
from mind224 import Individual224
from mind225 import Individual225
from prev212 import SITES212
import rival225
import rival226
from rival225_check import WIRE
from rival226_check import (ABLATE, ARMS, BASE, CASES, CONTROLS, CUT, EXTRA,
                            LENGTH, NEW, OLD, inspect)
from scenarios221 import Segment
from stats220 import paired, resamples
from stats223 import integer_pair

DEV, FIRST, COUNT = 32670000, 32671000, 112
COINS, BOOT, DRAWS = 32679001, 32679002, 50_000
STEPS = 3*CUT + len(ARMS)*len(CASES)*LENGTH
TARGETS = (OLD, "timer", "anchor")
COMPARE = [(a,b,c) for c in ("both", *CASES)
           for a,b in ([(NEW,k) for k in (*TARGETS,*ABLATE)] + [("anchor","timer")])]
COMPARE += [(NEW,m,"both") for m in (BASE,"local","plain")]
COMPARE += [(m,"timer","shift") for m in (NEW,"anchor")]
GUARDS = [(m, k, "both", margin) for m in TARGETS for k,margin in
          (("C",.005), ("D",.005), ("L",25), ("Y",12))]
GUARDS += [(m,"S",c,.01) for m in TARGETS for c in CASES]

ARCHIVE = HERE/"rival226.jsonl.gz"
REPORT = HERE/"rival226.json"
TEMP = HERE/".runtime"/"rival226"


def jobs():
    coins = Random(COINS)
    return [(s, coins.getrandbits(64)) for s in range(FIRST,FIRST+COUNT)]


def lock(final=False, freeze=False):
    if final:
        visit, found = ["mind226.py"], {}
        while visit:
            name = visit.pop()
            if name in found:
                continue
            found[name] = digest(HERE/name)
            for node in ast.walk(ast.parse((HERE/name).read_bytes())):
                if isinstance(node,ast.Import):
                    modules = [k.name for k in node.names]
                elif isinstance(node,ast.ImportFrom) and node.module:
                    modules = [node.module]
                else:
                    continue
                visit.extend(m+".py" for m in modules if "226" in m and (HERE/(m+".py")).is_file())
        return bind("rival226", dict(base=lock(), candidate=found), freeze)
    sources = ("rival226_plan.md", "rival226.py", "rival226_study.py", "rival226_check.py",
               "rival226_cross.py", "test_rival226.py", "rival225.py", "rival225_check.py", "rival222.py",
               "prev212.py", "audit219.py", "bench216.py", *FILES)
    design = dict(worlds=jobs(), dev=[DEV,DEV+7], steps=STEPS, arms=ARMS, scenes=CASES,
                  tests=COMPARE, protection=GUARDS, bootstrap=[BOOT,DRAWS])
    return bind("rival226_pre", contract(sources,design), freeze)


def opening(seed):
    env, parts = world(seed, "cycle", CUT + LENGTH)
    return env, [p for p in parts for _ in range(p.count)][:CUT]


def later(seed, start, case):
    """Private to the evaluator. Every phase keeps four stations per purpose."""
    require(case in CASES, "case")
    rng, base, parts = Random(seed+3000), start, []
    widths = [5,13,23,41,61]*2
    rng.shuffle(widths)
    for width in widths:
        order = list(range(5))
        rng.shuffle(order)
        blocked = frozenset(s for s, (k,_) in base.items() if k in order[:3:2])
        parts.append(Segment(18, base, Shock(blocked,order[0])))
        fast = set()
        for k in range(5):
            fast.update(rng.sample([s for s in SITES212 if base[s][0] == k], 2))
        def shifted(by, exempt):
            return {s:(k if s in exempt else order[(order.index(k)+by)%5], button)
                    for s, (k,button) in base.items()}
        parts.extend((Segment(width, shifted(1,())), Segment(11, shifted(1,fast))))
        if case == "remap":
            base = shifted(2, fast)
        parts.append(Segment(85-width, base))
    parts.append(Segment(76, base))
    line = [p for p in parts for _ in range(p.count)]
    require(len(line) == LENGTH, "duration")
    return line


def signature(parts):
    h = sha256()
    for p in parts:
        k = p.shock.pressure
        h.update(pack("<20BIB", *(p.law[s][0] for s in SITES212),
                      bitmask(p.shock.blocked), k if k is not None else 5))
    return h.hexdigest()


def build(mode, stream):
    args = dict(seed=714, stream=stream, teacher_steps=CUT)
    if mode == BASE:
        return Individual224(mode=mode, **args)
    if mode == OLD:
        return Individual225(mode=mode, **args)
    if mode in rival225.RULES:
        return rival225.Rival225(rule=mode, **args)
    if mode in rival226.RULES:
        return rival226.Rival226(rule=mode, **args)
    from mind226 import Individual226
    return Individual226(mode=mode, **args)


def walk(agent, env, parts, tools, hits=None):
    wire = bytearray()
    for p in parts:
        if hits is None:
            packet = tick(agent, env, p, tools)
        else:
            packet, event = receipt(agent, env, p, tools)
            if event is not None:
                hits.append((agent.t, *event))
        wire.extend(WIRE.pack(*packet, bitmask(agent._lens221)))
    return b64encode(wire).decode("ascii")


def generate(job, include=True):
    seed, stream = job
    prefix, histories = None, {}
    with monitored() as tools:
        for name in ((BASE,OLD,NEW) if include else (BASE,OLD)):
            env, prior = opening(seed)
            NoWorld.test(env)
            base = env.law.copy()
            actor, hits = build(name,stream), []
            wire = walk(actor,env,prior,tools,hits)
            require(actor.t == CUT and actor.network222.block is None and
                    not actor.network222.delayed, "unfinished prefix")
            if prefix is not None:
                require(wire == prefix and histories[BASE][2] == hits, "prefix disagreement", name)
            histories[name] = actor, env, hits
            prefix = wire
        branches = {}
        for case in CASES:
            line = later(seed,base,case)
            logs = {}
            for name in (ARMS if include else CONTROLS):
                source = NEW if name in ABLATE else name if name in histories else BASE
                root, env, hits = histories[source]
                actor, branch = clone(root,env)
                if name in rival226.RULES:
                    rival226.attach(actor, name, hits)
                elif name in rival225.RULES:
                    rival225.attach(actor, name, hits)
                elif name in ABLATE:
                    actor.mode226 = name
                logs[name] = walk(actor,branch,line,tools)
            branches[case] = dict(logs=logs,calendar=signature(prior+line))
    return dict(seed=seed,stream=stream,prefix=prefix,routes=dict(tools[1]),branches=branches)


def from_start(row):
    """Full reproduction with fresh instances for every arm and every scenario."""
    with monitored() as tools:
        for case, entry in row["branches"].items():
            for mode,expected in entry["logs"].items():
                env, prior = opening(row["seed"])
                tail = later(row["seed"],env.law.copy(),case)
                actor = build(mode,row["stream"])
                require(walk(actor,env,prior,tools) == row["prefix"], "fresh prefix",mode)
                require(walk(actor,env,tail,tools) == expected,"fresh trajectory",mode,case)
    return sum(tools[1].get(r,0) for r in ("familiar","normal","direct"))


def run():
    seal = lock(True)
    def records():
        for n, job in enumerate(jobs(), 1):
            path = TEMP/seal/(str(job[0])+".gz")
            if not path.exists():
                row = generate(job)
                inspect(job,row)
                save_rows(path,[dict(row,seal=seal)])
            row, = load_rows(path)
            require(row["seal"] == seal and job == (row["seed"],row["stream"]), "wrong shard")
            yield row
            if not n % 4:
                print("checked trajectories",n,"/",COUNT,flush=True)
        require(lock(True) == seal, "protocol changed")
    save_rows(ARCHIVE,records())


def pool(rows):
    require(len(COMPARE) == 23 and len(GUARDS) == 18, "family size")
    draws = resamples(len(rows), BOOT, DRAWS)

    def estimate(a,b,c,k,family,bound=None):
        def delta(row, case):
            metrics = row["branches"][case]["metrics"]
            return metrics[a][k] - metrics[b][k]
        units = 2 if c == "both" else 1
        if c == "shift":
            differences = [delta(r, "remap") - delta(r, "return") for r in rows]
        elif c == "both":
            differences = [sum(delta(r,case) for case in CASES) for r in rows]
        else:
            differences = [delta(r,c) for r in rows]
        if k == "D":
            return paired([d/units for d in differences], draws, family, bound)
        scale = units*(LENGTH if k in ("C","S") else 1)
        return integer_pair(differences,scale,draws,family,bound or 0.,strict=bound is None)

    tests = {f"{a}-{b}/{c}":estimate(a,b,c,"S",len(COMPARE)) for a,b,c in COMPARE}
    safety = {f"{m}/{c}/{k}":estimate(NEW,m,c,k,len(GUARDS),z) for m,k,c,z in GUARDS}
    outcomes, routes = {}, {}
    for scope in ("both", *CASES):
        branches = [r["branches"][c] for r in rows for c in (CASES if scope=="both" else (scope,))]
        scores, changed = {}, {}
        for m in ARMS:
            sample = [b["metrics"][m] for b in branches]
            scores[m] = {k:fmean(x[k] for x in sample)/(LENGTH if k in ("S","C") else 1)
                         for k in ("S","C","D","Y","L")}
            scores[m].update({k:sum(x[k] for x in sample) for k in EXTRA})
            if m == NEW:
                continue
            diffs = [b["moves"][m] for b in branches]
            changed[m] = dict(paths=len(diffs), actions=sum(bool(x["commands"]) for x in diffs),
                              any_logged_difference=sum(x["difference"] is not None for x in diffs))
            if m == ABLATE[0]:
                pairs = [x["distance"] for x in diffs if "distance" in x]
                changed[m].update(shared=len(pairs), closer=sum(a<b for a,b in pairs),
                                  tie=sum(a==b for a,b in pairs), farther=sum(a>b for a,b in pairs),
                                  exact=sum(a==0 for a,b in pairs), mute_exact=sum(b==0 for a,b in pairs))
        outcomes[scope], routes[scope] = scores,changed

    def pooled(m):
        return tests[f"{NEW}-{m}/both"]["passed"]
    risk = all(x["passed"] for x in safety.values())
    wins = all(pooled(m) for m in TARGETS)
    delta = []
    for row in rows:
        metrics = [v["metrics"] for v in row["branches"].values()]
        diff = sum(v[NEW]["S"] - v["timer"]["S"] for v in metrics)/(len(CASES)*LENGTH)
        delta.append((diff,row["seed"]))
    reveal = {}
    for m in ARMS:
        times = [r["reveal"][m] for r in rows if r["reveal"][m] is not None]
        reveal[m] = dict(seen=len(times),median=median(times) if times else None)
    return dict(outcomes=outcomes, movement=routes, first_evidence=reveal,
                contrasts=tests, protection=safety, examples=[list(min(delta)),list(max(delta))],
                verdict=dict(benefit=wins,safety=risk,supported=risk and wins,
                             authorization=pooled(ABLATE[0]),opening=pooled(ABLATE[1])))


def verify():
    seal = lock(True)
    rows, counts = [], Counter()
    for job,row in zip(jobs(),load_rows(ARCHIVE),strict=True):
        require(row["seal"] == seal,"unregistered data")
        rows.append(inspect(job,row))
        counts.update(row["routes"])
    return dict(stamp=seal,archive=digest(ARCHIVE),worlds=COUNT,steps=COUNT*STEPS,
                routes=dict(counts),details=rows,**pool(rows))


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("dev","dev-full","freeze-base","freeze",
                                         "check","run","verify","sample"))
    what = cli.parse_args().action
    if what in ("dev","dev-full"):
        spec = (DEV,DEV+1)
        data = generate(spec,what == "dev-full")
        inspect(spec,data,ARMS if what == "dev-full" else CONTROLS)
        print("replayed developer histories", *spec, from_start(data))
    elif what in ("freeze-base","freeze","check"):
        print(lock(what != "freeze-base", what != "check"))
    elif what == "sample":
        first = next(load_rows(ARCHIVE))
        require(first["seal"] == lock(True) and first["seed"] == FIRST,"wrong sample")
        print("fresh decisions matched",from_start(first))
    else:
        if what == "run":
            run()
        result = verify()
        if what == "run":
            save_json(REPORT,result)
        else:
            require(json.loads(REPORT.read_bytes()) == result,"changed result")
        print(result["worlds"],result["steps"],result["verdict"])


if __name__ == "__main__":
    main()
