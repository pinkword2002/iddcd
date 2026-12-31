"""Black-box source identification on controlled public histories, Alpha 222.

This exercises the frozen graph, not navigation, physiological needs or people.
Each observation is a new, independent station snapshot. No target flag or
history identifier is passed to the graph. Only the scorer evaluates probes.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from network222 import COST, ChangeMemory, Network222, validate_packet

ROOT = Path(__file__).resolve().parent
SEEDS = range(32270000, 32270024)
TARGETS = ("age", "repeat", "xor")
SOURCES = ("none", "sham", *TARGETS)
LOCK = ("network222.py", "ident222.py", "ident222_plan.md", "test_ident222.py")
# Ages used at demonstration, source check, recipient check and withheld probe.
AGES = {"demo": (17, 41, 2), "check": (18, 42, 2),
        "receive": (25, 37, 1), "probe": (29, 33, 1)}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def block(stage, diagonal, rng):
    """16 station features from fresh public snapshots, no outcome."""
    low, high, step = AGES[stage]
    rows = []
    for a, b, nuisance in product((0, 1), (0, 1), range(4)):
        if diagonal:
            b = a
        age = (high if a else low) + step*nuisance
        gap = 1 + nuisance + 4*(stage in ("check", "probe"))
        k, now = rng.randrange(5), 100
        history = ChangeMemory()
        # Two other sites changed. Only the most recent must concern role k.
        history.observe(now-gap-5, k if b else (k+2)%5, (k+3)%5)
        history.observe(now-gap, k, (k+1)%5)
        x = history.encode(now, (k, None, now-age-1, None))
        require(x[4] == age and x[10] == b, "public history encoding")
        if stage != "probe":
            require((x[4] > 30) == (x[4] > 32), "age twins separable before probe")
        rows.append((k, x))
    rng.shuffle(rows)
    return rows


def hidden(name, x):
    a, b = int(x[4] > 32), x[10]
    return {"age": a, "repeat": b, "xor": a ^ b}[name]


def credited(p):
    return p.live and p.samples >= 4 and len(p.sites) >= 2


def issue(demos, checks, target, donor, seed):
    """The exporter sees demonstrations first, fresh local receipts only later."""
    rng = Random(f"shuffle/{seed}")
    net = Network222("adaptive222")
    for t, batch in enumerate(demos, 1):
        labels = [hidden(target if donor == "sham" else donor, x) for _, x in batch]
        if donor == "sham":
            rng.shuffle(labels)
        net.demonstrate(t, [(x, y) for (_, x), y in zip(batch, labels)])
    net.sever(t)
    require(not net.eligible() and not net.examples and not net.packet()["rules"],
            "demonstrations alone conferred authority")
    for step, (k, x) in enumerate(checks, 11):
        y = hidden(target, x)
        net.feedback(step, ("source", step), k, (k+y)%5, x, None)
    require(all(p.source and credited(p) for _, p in net.eligible()),
            "packet lacks post-severance evidence")
    packet = net.packet()
    require(len(packet["rules"]) == len(net.eligible()), "unexpected export loss")
    return json.dumps(packet, sort_keys=True)


def static_score(packet, probes, target):
    """Interpret the data without authorizing any vote. Conflicts get no credit."""
    rules = validate_packet(json.loads(packet))
    correct = 0
    for _, x in probes:
        signs = {s for s, clauses in rules if any(
            all((x[j] <= value) == le for j, value, le in clause)
            for clause in clauses)}
        correct += signs == {hidden(target, x)}
    return correct


def act(net, x):
    ready = net.eligible()
    decision, voters, _ = net.evaluate(x, ready)
    masked = net.evaluate(x, [(w, p) for w, p in ready if not p.source])[0]
    for uid in filter(None, voters):
        p = net.nodes[uid]
        require(credited(p) and p.eligible(x), "unauthorized vote")
        if p.regions:
            require(any(credited(r) and r.eligible(x) for r in p.regions),
                    "unauthorized fusion region")
    return decision, masked


def recipient(packets, rows, probes, target, flip):
    """Run a fresh native control in parallel with the four packet conditions."""
    models = {s: Network222("adaptive222") for s in SOURCES}
    counts = {s: Counter(rules=0, resolved_correct=0) for s in SOURCES}
    for s, packet in packets.items():
        net = models[s]
        net.transplant(0, json.loads(packet))
        require(not net.eligible() and not net.examples and not net.receipts,
                "recipient inherited credit or raw history")
        counts[s]["rules"] = len(net.nodes)
        counts[s]["resolved_correct"] = static_score(packet, probes, target)
    original = {}

    def predict(x):
        results = {s: act(net, x) for s, net in models.items()}
        baseline = results["none"][0]
        require(all(masked == baseline for _, masked in results.values()),
                "native-only action differs from independent scratch learner")
        return {s: d for s, (d, _) in results.items()}

    for t, (k, x) in enumerate(rows, 1):
        decisions = predict(x)
        y = hidden(target, x) ^ int(flip and t > 32)
        for s, net in models.items():
            d = decisions[s]
            if 33 <= t <= 48 or 113 <= t <= 128:
                tag = "early" if t <= 48 else "late"
                counts[s][tag+"_correct"] += d == y
                counts[s][tag+"_cost100"] += round(COST*100) if d else 100*y
                counts[s][tag+"_pivotal"] += d != decisions["none"]
            net.feedback(t, ("recipient", t), k, (k+y)%5, x, d)
        if t == 32:
            for s, net in models.items():
                require(all(p.operation == "imported" for p in net.nodes.values()),
                        "unexpected local induction before warm probe")
                original[s] = [(p, p.revoked) for _, p in net.eligible()]
                counts[s]["original_live"] = len(original[s])
        if t == 80:
            for s, entries in original.items():
                counts[s]["revoked_by80"] = sum(p.revoked > before for p, before in entries)
        if t in (32, 128):
            tag = "warm" if t == 32 else "final"
            for _, probe in probes:
                actions = predict(probe)
                outcome = hidden(target, probe) ^ int(flip and t > 32)
                for s, d in actions.items():
                    counts[s][tag+"_correct"] += d == outcome
                    counts[s][tag+"_pivotal"] += d != actions["none"]
                    if target == "age":
                        twin = int(probe[4] > 30) ^ int(flip and t > 32)
                        counts[s][tag+"_twin_correct"] += d == twin
    for s, net in models.items():
        require(not net.stats["teacher_calls"] and net.stats["tested"] == 128,
                "recipient information budget")
        counts[s]["revoked_by128"] = sum(p.revoked > old for p, old in original[s])
        counts[s]["local_births"] = net.stats["generated"]
    return counts


def compute():
    totals, examples = {}, {}
    digest = sha256()
    for seed in SEEDS:
        rng = Random(f"recipient/{seed}")
        rows = [r for _ in range(8) for r in block("receive", False, rng)]
        probes = block("probe", False, rng)
        for diagonal in (False, True):
            support = "diagonal" if diagonal else "full"
            rng = Random(f"export/{seed}")
            demos = [block("demo", diagonal, rng) for _ in range(10)]
            checks = [r for _ in range(2) for r in block("check", diagonal, rng)]
            for target in TARGETS:
                packets = {s: issue(demos, checks, target, s, seed) for s in SOURCES[1:]}
                if diagonal:
                    require(packets["age"] == packets["repeat"], "aliased sources differ")
                if seed == SEEDS.start:
                    examples[f"{support}/{target}"] = json.loads(packets[target])
                for flip in (False, True):
                    shift = "flip" if flip else "stay"
                    counts = recipient(packets, rows, probes, target, flip)
                    for s, c in counts.items():
                        c["exact"] = int(c["resolved_correct"] == 16)
                        c["warm_perfect"] = int(c["warm_correct"] == 16)
                        for other in ("none", "sham"):
                            c["warm_beats_"+other] = int(c["warm_correct"] > counts[other]["warm_correct"])
                        key = f"{support}/{target}/{s}/{shift}"
                        totals.setdefault(key, Counter()).update(c)
                        digest.update(json.dumps([seed, key, c], sort_keys=True).encode())
    return dict(subject="Network222 controlled snapshots, no agent rollout",
                seeds=[SEEDS.start, SEEDS.stop-1], units=len(SEEDS), probes_per_unit=16,
                window_per_unit=16, trajectories=len(SEEDS)*len(totals), cost=COST,
                seed_summary_sha256=digest.hexdigest(), matched_first_seed_packets=examples,
                totals=totals)


def encode(data):
    return json.dumps(data, sort_keys=True, indent=2) + "\n"


def main():
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--lock", action="store_true")
    group.add_argument("--out", type=Path)
    group.add_argument("--check", action="store_true")
    args = cli.parse_args()
    lock = ROOT / "ident222_lock.json"
    fingerprint = encode({f: sha256((ROOT/f).read_bytes()).hexdigest() for f in LOCK})
    if args.lock:
        with lock.open("x", encoding="utf-8") as f:
            f.write(fingerprint)
        return
    require(lock.read_text(encoding="utf-8") == fingerprint, "ident222 lock mismatch")
    result = encode(compute())
    if args.check:
        require(result == (ROOT/"ident222.json").read_text(encoding="utf-8"), "mismatch")
        print("Alpha 222 controlled identification replay verified")
    elif args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
