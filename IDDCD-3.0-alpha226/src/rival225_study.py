"""Two matched recovery calendars. Development and held-out worlds are disjoint.

Freeze the reference arm code before any held-out trajectories. A second
manifest adds the locked candidate, which receives no earlier outcomes.
Run with CPython 3.12 and the standard library.
"""
from argparse import ArgumentParser
import ast
from base64 import b64encode
from collections import Counter
from copy import deepcopy
from itertools import zip_longest
import json
from random import Random
from statistics import fmean
from unittest.mock import patch

from audit218 import record_calls
from audit219 import Shock
from audit220 import NoWorld
import bench224
from calibrate221 import world
from check218 import require
from data219 import HERE, digest, load_rows, save_json, save_rows
from fork223 import step
from mind224 import Individual224
from prev212 import Habitat212, SITES212
from rival225 import attach, Quorum225, RULES
from rival225_check import ALL, AT, BASE, CANDIDATE, CASES, CUT, END, LENGTH, WIRE, inspect
from scenarios221 import Segment, SITE
from signals221 import cached
from stats220 import paired, resamples
from stats223 import integer_pair

FIRST, COUNT = 32571000, 48
COINS, BOOT, DRAWS = 32579001, 32579002, 50_000
DEVELOP = 32570001
CONTROL = HERE / "rival225_prelock.json"
FINAL = HERE / "rival225_lock.json"
ARCHIVE = HERE / "rival225.jsonl.gz"
REPORT = HERE / "rival225.json"
CACHE = HERE / ".runtime" / "rival225"
COST = {"C": .005, "D": .005, "L": 25, "Y": 12}
TARGETS = ("adaptive224","timer","local")
PRIMARY = ([(CANDIDATE, b, c) for c in ("both", *CASES) for b in TARGETS]
           + [("local", b, "both") for b in ("timer", "plain", "hold")]
           + [("local", "hold", "sensitivity")])


class Hold(Quorum225):
    """Remove only the release by positive independent evidence."""
    def observe(self, t, site, old, new):
        if old == new:
            self.last[site] = t
        else:
            super().observe(t, site, old, new)


def jobs():
    rng = Random(COINS)
    for seed in range(FIRST, FIRST+COUNT):
        yield seed, rng.getrandbits(64)


def issue():
    files = ("rival225_plan.md", "rival225_study.py", "rival225.py", "rival225_check.py",
             "test_rival225.py", "check218.py", "audit_check221.py", "audit217.py",
             "audit218.py", "audit219.py", "audit220.py", "audit221.py",
             "bench224.py", "fork223.py", "stats220.py",
             "stats223.py", "rival222.py", "data219.py", "calibrate221.py",
             "scenarios221.py", "mind221.py", "mind222.py", "mind223.py", "mind224.py",
             "signals221.py", "handoff224.py", "prev212.py")
    return dict(base=bench224.verify_lock(), files={p:digest(HERE/p) for p in files},
                references=BASE, planned=ALL, cohort=list(jobs()), resampling=(BOOT,DRAWS),
                contrasts=PRIMARY, margins=COST, stages=AT)


def candidate_code():
    # Lock transitive local Alpha 225 source files. Older code has frozen
    # cross-version contracts. Never scan unrelated files in the workspace.
    stack = ["mind225.py"]
    visited = set()
    while stack:
        name = stack.pop()
        if name in visited:
            continue
        visited.add(name)
        for q in ast.walk(ast.parse((HERE/name).read_bytes())):
            modules = []
            if isinstance(q, ast.ImportFrom) and q.module:
                modules.append(q.module)
            if isinstance(q, ast.Import):
                modules.extend(x.name for x in q.names)
            stack.extend(m+".py" for m in modules if "225" in m and (HERE/(m+".py")).is_file())
    return {k:digest(HERE/k) for k in sorted(visited)}


def lock(final=False, write=False):
    if not final:
        current = issue()
        path = CONTROL
    else:
        current = dict(protocol=lock(), candidate=candidate_code())
        path = FINAL
    if write and not path.exists():
        save_json(path, current)
    require(json.loads(path.read_bytes()) == json.loads(json.dumps(current)), "contract mismatch", path)
    return digest(path)


def opening(seed):
    w, phases = world(seed, "cycle", END)
    line = [p for p in phases for _ in range(p.count)][:CUT]
    return w, line


def later(seed, original, case):
    """No subject may see this schedule, IDs, or private assignments."""
    require(case in CASES, "unknown case")
    phases = []
    rng = Random(f"rival225/shift/{seed}")
    for _ in range(12):
        deck = list(range(5))
        rng.shuffle(deck)
        roles = deck[:4]
        mapping = dict(zip(roles, roles[1:]+roles[:1], strict=True))
        shift = {s:(mapping.get(j,j), code) for s,(j,code) in original.items()}
        test = original.copy()
        for j in roles:
            pool = [s for s in SITES212 if original[s][0] == j]
            s = rng.choice(pool)
            test[s] = shift[s]
        closure = Shock(frozenset(s for s,(j,_) in original.items() if j in roles[::2]), roles[0])
        phases.extend((Segment(12, original, closure), Segment(24, shift),
                       Segment(36, original if case == "full" else test), Segment(24, original)))
    phases.append(Segment(64, original))
    line = [p for p in phases for _ in range(p.count)]
    require(len(line) == LENGTH, "suffix length")
    return line


def calendar_id(line):
    from hashlib import sha256
    from struct import pack
    h = sha256()
    for p in line:
        h.update(pack("<20BIB", *(p.law[s][0] for s in SITES212),
                      sum(1 << SITE[s] for s in p.shock.blocked),
                      p.shock.pressure if p.shock.pressure is not None else 5))
    return h.hexdigest()


def take_over(actor, name, receipts):
    if name in RULES:
        return attach(actor, name, receipts)
    if name == "hold":
        attach(actor, "local", receipts)
        actor.judge225 = Hold()
        for item in receipts:
            actor.judge225.observe(*item)
    return actor


def walk(actor, env, line, calls, counts, receipts=None):
    wire = bytearray()
    for p in line:
        if receipts is not None:
            s = env.public.site
            old = actor.wm.service.get(s)
        mark, flags, mask = step(actor, env, p, calls, counts)
        lens = sum(1 << SITE[s] for s,_ in actor._report221["lens"])
        wire.extend(WIRE.pack(mark, flags, mask, lens))
        if receipts is not None and flags & 32:
            receipts.append((actor.t, s, old[0] if old else None, actor.wm.service[s][0]))
        if actor.t >= CUT:
            require(actor.teacher222 is None and not actor.network222.examples and
                    not actor.network222.imitation, "teacher persisted")
    return b64encode(wire).decode("ascii")


def trajectories(job, candidate=False):
    seed, stream = job
    if candidate:
        from mind225 import Individual225
        root = Individual225(seed=714, mode=CANDIDATE, stream=stream, teacher_steps=CUT)
    else:
        root = Individual224(714, mode="adaptive224", stream=stream, teacher_steps=CUT)
    w, initial = opening(seed)
    original = w.law.copy()
    observations, counts, data = [], Counter(), {}
    with cached(), record_calls() as calls, patch.object(Habitat212, "__getattribute__", NoWorld.read):
        NoWorld.test(w)
        prefix = walk(root, w, initial, calls, counts, observations)
        require(root.t == CUT and not root.pending and root.network222.block is None and
                not root.network222.delayed, "unsettled boundary")
        for case in CASES:
            tail = later(seed, original, case)
            arms = {}
            for name in ((CANDIDATE,) if candidate else BASE):
                actor, env = deepcopy((root,w), {id(root.port.bank):root.port.bank})
                require(actor.network222 is not root.network222 and actor.wm.service is not root.wm.service,
                        "cross-branch state")
                actor = take_over(actor, name, observations)
                arms[name] = walk(actor, env, tail, calls, counts)
            data[case] = dict(calendar=calendar_id(initial+tail), arms=arms)
    return dict(seed=seed, stream=stream, prefix=prefix, checked=dict(counts), conditions=data)


def combine(row, new):
    require(all(row[k] == new[k] for k in ("seed", "stream", "prefix")), "prefix changed")
    out = deepcopy(row)
    out["checked"] = dict(Counter(row["checked"])+Counter(new["checked"]))
    for case in CASES:
        a = out["conditions"][case]
        b = new["conditions"][case]
        require(a["calendar"] == b["calendar"] and set(a["arms"]) == set(BASE) and
                set(b["arms"]) == {CANDIDATE}, "contamination")
        a["arms"].update(b["arms"])
    return out


def path(job, stamp):
    return CACHE / (stamp[:12]+"-"+str(job[0])+".gz")


def existing(job, stamp):
    item, = load_rows(path(job, stamp))
    require(item["stamp"] == stamp and (item["seed"], item["stream"]) == job, "wrong shard")
    return item


def run(final, out=ARCHIVE):
    stamp = lock(final)
    controls = lock()
    for i, job in enumerate(jobs(), 1):
        destination = path(job, stamp)
        if not destination.exists():
            if final:
                reference = existing(job, controls)
                trial = combine(reference, trajectories(job, True))
            else:
                trial = trajectories(job)
            inspect(job, trial, ALL if final else BASE)
            trial["stamp"] = stamp
            save_rows(destination, [trial])
        existing(job, stamp)
        if i % 4 == 0:
            print("sealed trajectories", i, "/", COUNT, flush=True)
    require(lock(final) == stamp, "protocol changed during run")
    if final:
        save_rows(out, (existing(job, stamp) for job in jobs()))


def pool(rows):
    draws = resamples(COUNT, BOOT, DRAWS)
    def get(r, c, m, k):
        return r["conditions"][c]["metrics"][m][k]

    def difference(a, b, scene, k):
        def delta(r, c):
            return get(r,c,a,k) - get(r,c,b,k)
        if scene == "sensitivity":
            return [delta(r,"partial")-delta(r,"full") for r in rows], 1
        if scene == "both":
            return [sum(delta(r,c) for c in CASES) for r in rows], 2
        return [delta(r,scene) for r in rows], 1

    def summaries(cases):
        result = {}
        for name in ALL:
            points = [r["conditions"][c]["metrics"][name] for r in rows for c in cases]
            result[name] = {k:fmean(r[k] for r in points)/(LENGTH if k in ("S","C") else 1)
                            for k in ("S","C","L","Y","D","fee")}
            for k in ("reentry","wrong","pressing","pressing_wrong","mask_steps","hidden","urgent_masks"):
                result[name][k] = sum(p[k] for p in points)
        return result
    outcomes = {k:summaries((k,)) for k in CASES}
    outcomes["both"] = summaries(CASES)
    tests, safety = {}, {}
    for first, second, scene in PRIMARY:
        v, units = difference(first, second, scene, "S")
        tests[f"{first}-{second}/{scene}"] = integer_pair(v, units*LENGTH, draws, len(PRIMARY))
    for control in TARGETS:
        for k, bound in COST.items():
            v, units = difference(CANDIDATE, control, "both", k)
            family = len(COST)*len(TARGETS)
            if k == "D":
                test = paired([x/units for x in v], draws, family, bound)
            else:
                scale = units*(LENGTH if k == "C" else 1)
                test = integer_pair(v, scale, draws, family, bound, strict=False)
            safety[f"{CANDIDATE}-{control}/{k}"] = test
    eligible = all(tests[f"{CANDIDATE}-{c}/both"]["passed"] for c in TARGETS)
    guard = all(result["passed"] for result in safety.values())
    unchanged = {}
    for key in rows[0]["conditions"][CASES[0]]["commands"]:
        moments = [x["conditions"][c]["commands"][key][0] for x in rows for c in CASES]
        unchanged[key] = sum(v == 0 for v in moments)
    return dict(outcomes=outcomes, differences=tests, safety=safety, unchanged=unchanged,
                superiority=eligible, protected=guard, supported=guard and eligible)


def verify(archive=ARCHIVE):
    stamp = lock(True)
    rows = []
    for job, row in zip_longest(jobs(), load_rows(archive)):
        require(job and row and row["stamp"] == stamp, "incomplete archive")
        rows.append(inspect(job, row))
    return dict(lock=stamp, archive=digest(archive), steps=COUNT*(2*CUT+2*len(ALL)*LENGTH),
                worlds=COUNT, details=rows, **pool(rows))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("dev", "dev-both", "freeze-base", "freeze",
                                           "controls","run","check","verify","sample"))
    args = parser.parse_args()
    cmd = args.command
    if cmd in ("freeze-base", "freeze"):
        print(lock(cmd == "freeze", True))
    elif cmd in ("dev","dev-both"):
        job = (DEVELOP, 32570001)
        item = trajectories(job)
        if cmd == "dev-both":
            item = combine(item, trajectories(job, True))
        result = inspect(job, item, ALL if cmd == "dev-both" else BASE)
        print("development replay passed", result["seed"])
    elif cmd in ("controls","run"):
        run(cmd == "run")
        if cmd == "run":
            result = verify()
            save_json(REPORT, result)
            print("held-out replay passed", result["worlds"], result["steps"])
    elif cmd == "sample":
        job = next(jobs())
        row = combine(trajectories(job), trajectories(job,True))
        previous = next(load_rows(ARCHIVE))
        require(dict(row,stamp=lock(True)) == previous, "fresh controller mismatch")
        print("all six policy histories matched on both calendars", job[0])
    elif cmd == "check":
        print(lock(True))
    else:
        require(verify() == json.loads(REPORT.read_bytes()), "archived results differ")
        print("worlds, budgets, independent masks, statistics and summaries matched")


if __name__ == "__main__":
    main()
