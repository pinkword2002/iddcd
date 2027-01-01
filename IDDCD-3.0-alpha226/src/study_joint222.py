"""Exploratory interaction test. The hidden tasks live only in this harness."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from ident222 import act, credited, encode, require
from joint222 import Joint222
from network222 import COST, ChangeMemory, Network222

ROOT = Path(__file__).resolve().parent
SEEDS = range(32271000, 32271012)
TASKS = ("AB", "BC", "noisy_BC", "ABC", "A")
FILES = ("joint222.py", "study_joint222.py", "test_joint222.py", "joint222_plan.md",
         "network222.py", "ident222.py")
RANGES = ((25, 54, 2, 17), (27, 52, 4, 15), (29, 50, 6, 13), (39, 41, 9, 11))


def snapshots(stage, rng):
    r = RANGES[stage]
    batch = []
    for a, b, c, u in product((0, 1), repeat=4):
        age, gap, k = r[a]+u, r[2+c]+u, rng.randrange(5)
        history = ChangeMemory()
        history.observe(100-gap-4, k if b else (k+2)%5, (k+3)%5)
        history.observe(100-gap, k, (k+1)%5)
        x = history.encode(100, (k, None, 99-age, None))
        require((x[4] > 40, x[10], x[0] > 10) == (a, b, c), "snapshot drift")
        batch.append((k, x))
    rng.shuffle(batch)
    return batch


def truth(task, x):
    a, b, c = int(x[4] > 40), x[10], int(x[0] > 10)
    return {"AB": a ^ b, "BC": int(b == c), "noisy_BC": int(b == c),
            "ABC": a ^ b ^ c, "A": a}[task]


def examples(batches, task, seed):
    noise, permute = Random(f"noise/{seed}"), Random(f"shuffle/{seed}")
    real, sham = [], []
    for batch in batches:
        labels = [truth(task, x) ^ int(task == "noisy_BC" and noise.random() < .2)
                  for _, x in batch]
        real.append([(x, y) for (_, x), y in zip(batch, labels)])
        permute.shuffle(labels)
        sham.append([(x, y) for (_, x), y in zip(batch, labels)])
    return real, sham


def export(cls, batches, checks, task):
    net = cls("adaptive222")
    for t, rows in enumerate(batches, 1):
        net.demonstrate(t, rows)
    net.sever(t)
    require(not net.examples and not net.eligible() and not net.packet()["rules"],
            "demonstration authority or retained labels")
    require(all(not p.samples and not p.live for p in net.nodes.values()), "pre-credit")
    for t, (old, x) in enumerate(checks, 11):
        new = (old + truth(task, x)) % 5
        net.feedback(t, ("check", t), old, new, x, None)
    require(all(p.source and credited(p) for _, p in net.eligible()), "unverified rule")
    return json.dumps(net.packet(), sort_keys=True)


def measure(task, packets, rows, probe, flip):
    base = ("empty", "frozen", "joint", "sham")
    arms = {name: Network222("adaptive222") for name in base}
    arms.update(self=Joint222("adaptive222"), both=Joint222("adaptive222"))
    stat = {s: Counter() for s in arms}
    initial = {}
    for s, net in arms.items():
        donor = "joint" if s == "both" else s
        if donor in packets:
            net.transplant(0, json.loads(packets[donor]))
        require(not net.eligible() and not net.receipts and not net.examples, "inherited rights")
        stat[s]["imported"] = len(net.nodes)

    def predict(x):
        answers = {s: act(net, x) for s, net in arms.items()}
        for s, (_, muted) in answers.items():
            control = "empty" if s in base else "self"
            require(muted == answers[control][0], "native baseline drift")
        return {s: d for s, (d, _) in answers.items()}

    for t, (old, x) in enumerate(rows, 1):
        actions = predict(x)
        changed = int(flip and t > 32)
        y = truth(task, x) ^ changed
        for s, net in arms.items():
            d = actions[s]
            if 33 <= t <= 48 or t > 144:
                key = "early" if t <= 48 else "late"
                stat[s][key] += d == y
                stat[s][key+"_cost100"] += round(100*COST) if d else y*100
            net.feedback(t, ("receive", t), old, (old+y)%5, x, d)
            if t == 32:
                initial[s] = [(p, p.revoked) for _, p in net.eligible()]
                require(all(p.operation == "imported" for p, _ in initial[s]), "local early vote")
                stat[s]["live32"] = len(initial[s])
            if t == 80:
                stat[s]["revoked80"] = sum(p.revoked > r for p, r in initial[s])
        if t in (32, 160):
            for _, unseen in probe:
                answers = predict(unseen)
                z = truth(task, unseen) ^ changed
                for s, action in answers.items():
                    stat[s][f"probe{t}"] += action == z
    for s, net in arms.items():
        require(net.stats["teacher_calls"] == 0 and net.stats["tested"] == 160,
                "recipient input leak")
        stat[s]["perfect32"] = int(stat[s]["probe32"] == 16)
        stat[s]["beats_frozen32"] = int(stat[s]["probe32"] > stat["frozen"]["probe32"])
    return stat


def compute():
    totals, sample = {}, {}
    for seed in SEEDS:
        rng = Random(f"joint/{seed}")
        demos = [snapshots(0, rng) for _ in range(10)]
        checks = [r for _ in range(2) for r in snapshots(1, rng)]
        rows = [r for _ in range(10) for r in snapshots(2, rng)]
        probe = snapshots(3, rng)
        for task in TASKS:
            real, sham = examples(demos, task, seed)
            packets = dict(frozen=export(Network222, real, checks, task),
                           joint=export(Joint222, real, checks, task),
                           sham=export(Joint222, sham, checks, task))
            if seed == SEEDS.start:
                sample[task] = json.loads(packets["joint"])
            for flip in (False, True):
                measured = measure(task, packets, rows, probe, flip)
                for arm, c in measured.items():
                    key = f"{task}/{arm}/{'flip' if flip else 'stay'}"
                    totals.setdefault(key, Counter()).update(c)
    return dict(seeds=[SEEDS.start, SEEDS.stop-1], units=len(SEEDS),
                trajectories=len(totals)*len(SEEDS), window=16,
                first_seed_joint=sample, totals=totals)


def main():
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    for name in ("lock", "run", "check"):
        group.add_argument("--"+name, action="store_true")
    args = cli.parse_args()
    lock = ROOT/"joint222_lock.json"
    result = ROOT/"joint222.json"
    manifest = encode({f: sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES})
    if args.lock:
        with lock.open("x", encoding="utf-8") as f:
            f.write(manifest)
        return
    require(lock.read_text(encoding="utf-8") == manifest, "joint222 lock mismatch")
    text = encode(compute())
    if args.run:
        with result.open("x", encoding="utf-8") as f:
            f.write(text)
    else:
        require(text == result.read_text(encoding="utf-8"), "joint222 replay mismatch")
        print("Alpha 222 joint proposal replay verified")


if __name__ == "__main__":
    main()
