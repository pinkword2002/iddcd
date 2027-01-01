"""Exploratory, locked follow-up on the XOR mismatch in ident222.json."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from random import Random

from ident222 import ROOT, act, block, encode, hidden, issue, require
from network222 import Network222

SEEDS = range(32270100, 32270124)
FILES = ("network222.py", "ident222.py", "ident222.json", "ident222_follow.py",
         "ident222_follow_plan.md")
MODES = ("adaptive222", "nosplit222", "nofusion222")


def orders(checks):
    """Change the order, preserving every public row and its associated outcome."""
    by_cell = {(a, b): [] for a in (0, 1) for b in (0, 1)}
    for r in checks:
        x = r[1]
        by_cell[hidden("age", x), hidden("repeat", x)].append(r)
    same = [(0, 0), (1, 1)]
    different = [(0, 1), (1, 0)]
    yield "random", checks
    for name, order in (("same_first", same+different), ("different_first", different+same)):
        arranged = [by_cell[cell][i] for i in range(8) for cell in order]
        require(Counter(arranged) == Counter(checks), "source check multiset changed")
        yield name, arranged


def trial(packet, mode, rows, probes):
    net = Network222(mode)
    if packet:
        net.transplant(0, json.loads(packet))
    require(not net.eligible() and not net.receipts, "premature transfer")
    count = Counter(exported=len(net.nodes))
    for t, (k, x) in enumerate(rows, 1):
        action, native = act(net, x)
        y = hidden("xor", x)
        if t > 112:
            count["late_correct"] += action == y
            count["late_native_correct"] += native == y
        net.feedback(t, ("new", t), k, (k+y)%5, x, action)
    count["children"] = net.stats["differentiated"]
    count["fusions"] = net.stats["fused"]
    ready = net.eligible()
    original = [(w, p) for w, p in ready if not p.source or p.operation == "imported"]
    for _, x in probes:
        d, native = act(net, x)
        kept = net.evaluate(x, original)[0]
        signs = {p.sign for w, p in ready
                 if p.source and p.operation == "differentiated" and p.eligible(x)}
        y = hidden("xor", x)
        count["final_correct"] += d == y
        count["native_correct"] += native == y
        count["original_correct"] += kept == y
        count["derived_pivotal"] += kept != d
        count["correct_child_only"] += signs == {y}
        count["wrong_child_present"] += 1-y in signs
    return count


def compute():
    totals = {}
    for seed in SEEDS:
        rng = Random(f"recipient/{seed}")
        rows = [r for _ in range(8) for r in block("receive", False, rng)]
        probes = block("probe", False, rng)
        rng = Random(f"export/{seed}")
        demos = [block("demo", False, rng) for _ in range(10)]
        checks = [r for _ in range(2) for r in block("check", False, rng)]
        baseline = trial(None, "adaptive222", rows, probes)
        totals.setdefault("scratch", Counter()).update(baseline)
        for order, ordered in orders(checks):
            for source in ("age", "repeat", "xor"):
                for field in ("age", "repeat"):
                    for value in (0, 1):
                        ys = [hidden("xor", x) for _, x in ordered if hidden(field, x) == value]
                        require((len(ys), sum(ys)) == (16, 8), "branch not balanced")
                packet = issue(demos, ordered, "xor", source, seed)
                results = {m: trial(packet, m, rows, probes) for m in MODES}
                for mode, c in results.items():
                    require(c["native_correct"] == baseline["final_correct"] and
                            c["late_native_correct"] == baseline["late_correct"], "native drift")
                    c["late_beats_nosplit"] = int(c["late_correct"] > results["nosplit222"]["late_correct"])
                    c["late_loses_nosplit"] = int(c["late_correct"] < results["nosplit222"]["late_correct"])
                    key = f"{order}/{source}/{mode}"
                    totals.setdefault(key, Counter()).update(c)
    return dict(label="post-discovery XOR follow-up, fixed new order seeds",
                seeds=[SEEDS.start, SEEDS.stop-1], units=len(SEEDS),
                trajectories=len(SEEDS)*len(totals), totals=totals)


def main():
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--lock", action="store_true")
    group.add_argument("--run", action="store_true")
    group.add_argument("--check", action="store_true")
    args = cli.parse_args()
    lock = ROOT/"ident222_follow_lock.json"
    result = ROOT/"ident222_follow.json"
    manifest = encode({f: sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES})
    if args.lock:
        with lock.open("x", encoding="utf-8") as f:
            f.write(manifest)
        return
    require(lock.read_text(encoding="utf-8") == manifest, "follow-up lock mismatch")
    text = encode(compute())
    if args.run:
        with result.open("x", encoding="utf-8") as f:
            f.write(text)
    else:
        require(text == result.read_text(encoding="utf-8"), "follow-up mismatch")
        print("Alpha 222 controlled XOR follow-up replay verified")


if __name__ == "__main__":
    main()
