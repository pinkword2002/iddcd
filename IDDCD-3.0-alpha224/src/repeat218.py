"""Independent held-out environments to recheck the short-run penalty.

Only the assignment stream changes between the two replicas of adaptive218.
This supplement does not alter the main trial or the controller.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

from reference218 import bench218 as study
from bench216 import check

HERE = Path(__file__).resolve().parent
LOCK = {
    "repeat_plan218.md": "23ada82bb125501769240005f3b8911e4f773993b9d021355e99d9e8dd1c820e",
    "reference218/bench218.py": "3e4b51923bb76e7171b42e944ec767a30229ce69557836f9068138e5c454bb85",
    "mind218.py": "9e64a54259e51870d4d894efbf32ba6a3b500793bc83b89f3985fe21cd52ca09",
    "foresight218.py": "1bd9513fda7f006fd177ef506a17b16329281c250d0e6c3574e8e67bd4a20684",
}
SEEDS = tuple(range(2189100, 2189228))
STEPS = 1024
SCENES = ("clean", "switch", "burst", "outage", "patch")
ARMS = {"old": ("adaptive217", 0), "shared": ("adaptive218", 0),
        "independent": ("adaptive218", 1)}
FIELDS = ("gap", "severe", "longest", "cross", "reads", "fees")
REPS = 50_000
DRAW_SEED = 2189232


def plan(seeds=SEEDS):
    for f, expected in LOCK.items():
        check(sha256((HERE / f).read_bytes()).hexdigest() == expected, "study drift", f)
    check(tuple(study.SCENES) == SCENES, "scene order")
    rng = (Random(2189230), Random(2189231))
    rows = [(s, w, tuple(r.getrandbits(64) for r in rng)) for s in seeds for w in SCENES]
    check(len({p for _, _, ab in rows for p in ab}) == 2 * len(rows), "duplicate stream")
    return rows


def simulate(job):
    seed, scene, ab = job
    results = {name: study.trajectory(seed, scene, mode, ab[j], STEPS)
               for name, (mode, j) in ARMS.items()}
    return dict(seed=seed, scene=scene, streams=list(ab), results=results)


def measure(rows, seeds=SEEDS, reps=REPS):
    expected = plan(seeds)
    check(len(expected) == len(rows), "incomplete replication")
    for r, (seed, scene, ab) in zip(rows, expected, strict=True):
        check((r["seed"], r["scene"], tuple(r["streams"])) == (seed, scene, ab)
              and set(r["results"]) == set(ARMS), "missing or mispaired", seed, scene)
        for name, (mode, _) in ARMS.items():
            study.validate(mode, r["results"][name], STEPS)
    summary = {}
    for scene in ("all", *SCENES):
        cases = [r["results"] for r in rows if scene in ("all", r["scene"])]
        summary[scene] = {
            arm: {k: fmean(c[arm][k] for c in cases) for k in FIELDS} for arm in ARMS
        }
    # Resample whole seeds; five environments and both 218 arms stay paired.
    size = len(seeds)
    width = len(SCENES)
    rng = Random(DRAW_SEED)
    draws = [bytes(rng.randrange(size) for _ in seeds) for _ in range(reps)]
    tests = {}
    for arm in ("shared", "independent"):
        delta = [x[arm]["gap"]-x["old"]["gap"] for x in (r["results"] for r in rows)]
        pairs = [fmean(delta[i:i + width]) for i in range(0, len(rows), width)]
        values = (fsum(map(pairs.__getitem__, sample))/size for sample in draws)
        q = quantiles(values, n=80, method="inclusive")
        tests[arm] = dict(mean=fmean(pairs), interval=[q[0], q[-1]],
                          worse=sum(x > 0 for x in pairs), tied=pairs.count(0.),
                          better=sum(x < 0 for x in pairs))
    return dict(plan=LOCK["repeat_plan218.md"], seeds=size, reps=reps, draw_seed=DRAW_SEED,
                actions=len(rows)*STEPS*len(ARMS), means=summary, tests=tests,
                penalty=all(t["interval"][0] > 0 for t in tests.values()),
                reversal=all(t["interval"][1] < 0 for t in tests.values()))


def read(root=HERE):
    with (root / "repeat218.jsonl").open(encoding="utf-8") as f:
        return [json.loads(row) for row in f]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        report = measure(read(args.out))
        check(report == json.loads((args.out / "repeat218.json").read_bytes()), "repeat results")
    else:
        rows = []
        jobs = plan()
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for i, result in enumerate(pool.map(simulate, jobs), 1):
                rows.append(result)
                if i % 25 == 0:
                    print("repeat", i, len(jobs), flush=True)
        report = measure(rows)
        study.save(args.out, "repeat218", rows, report)
    print(report["actions"], "replication", report["tests"], flush=True)


if __name__ == "__main__":
    main()
