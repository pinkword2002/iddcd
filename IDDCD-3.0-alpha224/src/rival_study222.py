"""One-process paired competition and action-only audit of the frozen external rule."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

import bench221 as bench
from audit_check221 import SCENES
from calibrate221 import calendar, world
from check218 import physical, require
from data219 import HERE, digest, jsonline, load_rows, save_rows, save_json
from mind220 import Individual220
from physical221 import SHORT, replay
from rival222 import Rival222, Teacher222
from scenarios221 import SITE, signature
from stats220 import paired, resamples

START, N, DRAW, REPS = 32280000, 12, 32280902, 50_000
GROUPS = dict(relation=SCENES, wide48=("wide48",), single12=("single12",), stable=("stable",))
RIVAL, CONTROLS = "rival222", ("local", "adaptive221")
ARMS = (RIVAL,) + CONTROLS
LOCK = HERE / "rival_lock222.json"


def identity():
    files = ("rival222.py", "rival_dev222.py", "rival_dev222.json", "test_rival222.py",
             "rival_study222.py", "rival_plan222.md", "audit221.py", "audit_check221.py",
             "calibrate221.py", "physical221.py", "stats220.py")
    chosen = json.loads((HERE / "rival_dev222.json").read_bytes())["selected"]
    require(chosen == [Teacher222.span, Teacher222.tail] == [24, 6], "changed teacher")
    return dict(parent=bench.frozen(), files={k: digest(HERE / k) for k in files})


def specs():
    rng = Random("222/teacher/holdout")
    for k in range(START, START + N):
        stream = rng.getrandbits(64)
        for name, scenes in GROUPS.items():
            for scene in scenes:
                yield k, stream, scene, 2240 if name == "relation" else 3600


def record_masks():
    """Measure what the actual planner gets without changing any actor state."""
    navigate = Individual220._navigate
    tape = bytearray()

    def read(actor, o, d):
        require(len(tape) == 3 * actor.t, "missing or duplicate planning view")
        mask = sum(1 << SITE[s] for s, entry in actor.wm.service.items() if entry[0] is None)
        tape.extend(mask.to_bytes(3, "little"))
        return navigate(actor, o, d)

    return read, tape


def inspect_masks(root, ticks, codes):
    """Replay the timing rule from physical admissions, with integer station IDs."""
    facts, alarms = {}, {}
    tape = bytearray()
    active = entries = shortened = 0
    state = root
    for t, ((mark, _), tick) in enumerate(zip(SHORT.iter_unpack(codes), ticks, strict=True)):
        alarms = {j: clock for j, clock in alarms.items() if clock[1] > t}
        hidden = [s for s, (j, when) in facts.items() if j in alarms and when < alarms[j][0]]
        tape.extend(sum(1 << s for s in hidden).to_bytes(3, "little"))
        active += bool(hidden)
        entries += len(hidden)
        site = state[0]
        state, _, _, hit, _, _, add, _ = physical(state, tick, t, mark & 7, (mark >> 3) & 511)
        if not hit:
            continue
        j = add.index(max(add))
        step = t + 1
        if site in facts:
            old, earlier = facts[site]
            if old != j:
                for role in (old, j):
                    start, end = alarms.get(role, (0, 0))
                    keep = end > step and earlier < start
                    alarms[role] = (start if keep else step, step + 24)
            elif j in alarms:
                start, end = alarms[j]
                if earlier < start and end > step + 6:
                    alarms[j] = (start, step + 6)
                    shortened += 1
        facts[site] = j, step
    return dict(mask_digest=sha256(tape).hexdigest(), active=active,
                entries=entries, shortened=shortened)


def run(spec, lock):
    k, stream, scene, n = spec
    parts = world(k, scene, n)[1]
    read, tape = record_masks()
    with patch.object(bench, "setup", world):
        actor = Rival222(714, stream=stream)
        with patch.object(bench, "agent", return_value=actor), patch.object(Individual220, "_navigate", read):
            own = bench.trajectory(k, scene, stream, n, "local")
        arms = {RIVAL: own, **{a: bench.trajectory(k, scene, stream, n, a) for a in CONTROLS}}
    require(len(tape) == 3 * n, "incomplete mask trace")
    return dict(seed=k, stream=stream, scene=scene, n=n, build=lock, arms=arms,
                schedule=signature(parts), mask_digest=sha256(tape).hexdigest())


def audit(row, spec, lock):
    k, stream, scene, n = spec
    require((row["seed"], row["stream"], row["scene"], row["n"], row["build"]) == (*spec, lock)
            and set(row["arms"]) == set(ARMS), "changed study")
    root, ticks, openings, schedule = calendar(k, scene, n)
    require(schedule == row["schedule"], "schedule")
    codes = {a: replay(a, row["arms"][a], root, ticks, openings) for a in ARMS}
    prefix = 3 * (row["arms"][RIVAL]["first"] or n)
    require(len({v[:prefix] for v in codes.values()}) == 1, "premature divergence")
    measures = inspect_masks(root, ticks, codes[RIVAL])
    require(measures["mask_digest"] == row["mask_digest"], "view mismatch")
    if scene == "stable":
        require(not row["arms"][RIVAL]["first"] and not measures["active"]
                and len(set(codes.values())) == 1, "negative control")
    return measures


def summarize(raw, lock):
    series = {}
    steps = 0
    counts = dict(active=0, entries=0, shortened=0)
    for row, spec in zip(load_rows(raw), specs(), strict=True):
        check = audit(row, spec, lock)
        for key in counts:
            counts[key] += check[key]
        steps += row["n"] * len(ARMS)
        series.setdefault(row["scene"], []).append(row["arms"])
    require(steps == 711360, "incomplete")
    draw = resamples(N, DRAW, REPS)
    groups = {}
    for name, scenes in GROUPS.items():
        lines = list(zip(*(series[scene] for scene in scenes), strict=True))
        require(len(lines) == N, "paired seeds")
        means = {a: {k: fmean(s[a][k] for line in lines for s in line)
                     for k in ("S", "D", "C", "L", "Y", "fees", "cross")} for a in ARMS}
        tests = {}
        if name != "stable":
            for ref in CONTROLS:
                results = {}
                for metric in ("S", "D"):
                    field = "high" if metric == "S" else "D"
                    scale = (2240 if name == "relation" else 3600) if metric == "S" else 1
                    delta = [fmean(r[RIVAL][field] - r[ref][field] for r in line) / scale
                             for line in lines]
                    results[metric] = paired(delta, draw, 12, 0. if metric == "S" else .005,
                                             strict=metric == "S")
                results["passes"] = all(results[m]["passed"] for m in ("S", "D"))
                tests[ref] = results
        groups[name] = dict(means=means, rival_minus=tests)
    return dict(actions=steps, seeds=N, family=12, groups=groups, masks=counts,
                bootstrap=REPS, draw=DRAW, archive=digest(raw), build=lock)


def main():
    parser = ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    for option in ("freeze", "check", "sample", "demo"):
        mode.add_argument("--" + option, action="store_true")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    if args.demo:
        for case, n in (("split", 2240), ("single12", 3600), ("stable", 3600)):
            trial = (32281000, 9989, case, n)
            print(case, audit(run(trial, "dev"), trial, "dev"), flush=True)
        return
    if args.freeze:
        require(not LOCK.exists(), "already frozen")
        save_json(LOCK, identity())
        print(digest(LOCK))
        return
    require(json.loads(LOCK.read_bytes()) == identity(), "changed study files")
    lock = digest(LOCK)
    raw, summary = (args.out / ("rival222" + suffix) for suffix in (".jsonl.gz", ".json"))
    if args.sample:
        spec = next(specs())
        require(jsonline(run(spec, lock)) == jsonline(next(load_rows(raw))), "first sample")
        print("first scenario matched")
        return
    if not args.check:
        require(not raw.exists() and not summary.exists(), "use a new --out directory")

        def batch():
            for i, spec in enumerate(specs(), 1):
                yield run(spec, lock)
                if i % 7 == 0:
                    print(i // 7, "/", N, flush=True)
        save_rows(raw, batch())
    result = summarize(raw, lock)
    if args.check:
        require(result == json.loads(summary.read_bytes()), "different summary")
    else:
        save_json(summary, result)
    print(result["actions"], digest(summary))


if __name__ == "__main__":
    main()
