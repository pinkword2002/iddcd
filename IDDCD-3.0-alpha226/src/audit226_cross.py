"""Supplementary arithmetic check, written after preregistration.

No study imports, simulator or controller. Read the locked archive directly
and verify all registered contrasts by resampling lists of world indices.
Use raw recorded severities, caps, decisions and open masks. R40, D94 and
true-role errors still require the separate physics replay in audit226_check.
No new hypothesis, sample or contrast is introduced here.
"""
from base64 import b64decode
from collections import Counter
from gzip import open as gzopen
from hashlib import sha256
import json
from math import fsum, isfinite
from pathlib import Path
from random import Random
from statistics import quantiles
from struct import iter_unpack

ROOT = Path(__file__).resolve().parent
LOCK = "e0d528e209ff2f65d103802cb8c8d709cd001482bad8f5b5127a0d8a73b82500"
STUDY = "4c236738d1fc598e6c0ec5541239007d22bba21dc796d67e9850cd5cbcca62cc"
ARMS = ("adaptive226", "adaptive225", "timer", "noopen226", "nohold225")
SCENES = ("quick16", "long16", "island", "other8", "mixed8", "relapse")
DEN = {"S40": 400, "R40": 400, "S94": 940, "C94": 940, "D94": 4700}


def check(ok, *where):
    if not ok:
        raise AssertionError(where)


def contacts(path):
    return list(iter_unpack("<6I", b64decode(path["log"], validate=True)))


def appearances(path, control):
    a, b = contacts(path), contacts(control)
    extra = list(iter_unpack("<4IB", b64decode(path["policy"], validate=True)))
    check(len(a) == len(b) == len(extra) == 94, "wrong duration")
    open_count = suppressed = released = 0
    switch = different = 0
    for (_, mask, _, _, _, votes), (_, active, old, proposal, rights) in zip(a, extra, strict=True):
        released += active.bit_count()
        suppressed += (votes & active).bit_count()
        open_count += (active & ~mask).bit_count()
        switch += bool(rights & 8)
        different += bool(rights & 8) and old != proposal
    first = {}
    for name, ix in (("command", 0), ("mask", 1), ("hold", 3)):
        def value(w):
            return w[ix] if ix else w[ix] % 8
        first[name] = next((i for i in range(1, 95) if value(a[i-1]) != value(b[i-1])), 0)
    return dict(opened=open_count, released=released, vetoed=suppressed, programSteps=switch,
                programChanged=different, activeWindow=int(released > 0), openedWindow=int(open_count > 0),
                **{k+"Diff": int(v > 0) for k, v in first.items()}), first


def readback(data, report):
    totals = {q: Counter() for q in SCENES}
    worst = {q: (-10., None) for q in SCENES}
    aligned = 0
    with gzopen(data, "rt", encoding="utf8") as stream:
        for seed, line in enumerate(stream, 32680000):
            world = json.loads(line)
            result = report["by_world"][seed-32680000]
            check(seed == world["seed"] == result["seed"] and world["lock"] == LOCK, "world")
            for index, arm in enumerate(ARMS):
                parent = ARMS[(index-3) if index >= 3 else index]
                events = world["history"][parent]["episodes"]
                check(len(events) == 10, "missing events")
                for kind in (SCENES[:2] if arm == ARMS[-1] else SCENES):
                    collection = [r["output"][arm]["paths"][kind] for r in events]
                    terms = result["scores"][arm][kind]
                    aligned += len(collection)
                    for field, measure in (("acute", "S40"), ("severe", "S94"), ("limit", "C94")):
                        check(sum(x[field] for x in collection) == terms[measure],
                              "severity mismatch", seed, kind, arm, field)
                    if index:
                        continue
                    episodes = []
                    for r, path in zip(events, collection, strict=True):
                        control = r["output"]["noopen226"]["paths"][kind]
                        detail, first = appearances(path, control)
                        totals[kind].update(detail)
                        episodes.append((path["acute"]-control["acute"], first))
                    delta = sum(x[0] for x in episodes)/400
                    if delta > worst[kind][0]:
                        j = max(range(10), key=lambda i: episodes[i][0])
                        worst[kind] = delta, (seed, j+1, *episodes[j])
    check(aligned == report["windows"] == 24960, "missing windows")
    for q in SCENES:
        direct = report["counts"][q]["adaptive226"]
        for k, v in totals[q].items():
            check(v == direct[k], "presentation count", q, k, v)
        stored = report["worst"][q]
        delta, (seed, number, severity, first) = worst[q]
        check((delta, seed, number, severity) ==
              (stored["worldDelta"], stored["seed"], stored["episode"], stored["extra"]),
              "extreme selection", q)
        check(all(stored["first"][k] == v for k, v in first.items()), "first difference", q)
    return aligned


def comparisons():
    for kind in SCENES:
        for k in (1, 2):
            yield "whole", 12, kind, 0, k, "S40", None
        yield "intervention", 8, kind, 0, 3, "S40", None
        for k in (1, 3):
            for metric, limit in (("S94", .01), ("C94", .005), ("D94", .005)):
                yield "protection", 36, kind, 0, k, metric, limit
    yield "intervention", 8, "relapse", 0, 3, "R40", None
    yield "intervention", 8, "quick16-long16", 0, 3, "S40", None
    for kind in ("quick16", "long16", "quick16-long16"):
        yield "replication", 3, kind, 1, 4, "S40", None


def arithmetic(report):
    rng = Random(32689997)
    draws = [bytes(rng.randrange(96) for _ in range(96)) for _ in range(50000)]
    worst = 0.
    n = passed = over = 0
    for family, width, name, a, b, metric, margin in comparisons():
        check(len(report["tests"][family]) == width, "wrong multiplicity", family)
        label = f"{name}/{ARMS[a]}-{ARMS[b]}/{metric}"
        obj = report["tests"][family][label]
        values = []
        for r in report["by_world"]:
            scores = r["scores"]
            def contrast(scene):
                return scores[ARMS[a]][scene][metric] - scores[ARMS[b]][scene][metric]
            change = contrast(name) if "-" not in name else contrast("quick16")-contrast("long16")
            values.append(change/DEN[metric])
        check(len(values) == 96, "world count")
        means = (fsum(map(values.__getitem__, sample))/96 for sample in draws)
        cut = quantiles(means, n=40*width, method="inclusive")
        lo, hi = cut[0], cut[-1]
        actual = (fsum(values)/96, lo, hi)
        expected = (obj["mean"], *obj["interval"])
        errors = [abs(u-v) for u, v in zip(actual, expected, strict=True)]
        check(all(isfinite(x) and x < 2e-14 for x in errors), "wrong interval", label, errors)
        check((obj["lower"], obj["same"], obj["higher"]) ==
              (sum(x < 0 for x in values), values.count(0), sum(x > 0 for x in values)),
              "unpaired signs", label)
        check(obj["improved"] == (hi < 0) and obj["worse"] == (lo > 0), "direction", label)
        if margin is not None:
            check(obj["margin"] == margin and obj["passed"] == (hi <= margin)
                  and obj["excessive"] == (lo > margin), "risk", label)
            passed += hi <= margin
            over += lo > margin
        n += 1
        worst = max(worst, *errors)
    check(n == 59 and passed == report["passed"] and over == report["excessive"], "totals")
    return n, worst


def main():
    data = ROOT / "audit226.jsonl.gz"
    report = json.loads((ROOT / "audit226.json").read_bytes())
    check(sha256((ROOT / "audit226_lock.json").read_bytes()).hexdigest() == report["lock"] == LOCK
          and sha256(data.read_bytes()).hexdigest() == report["archive"]
          and report["study"] == STUDY, "wrong archive")
    windows = readback(data, report)
    count, error = arithmetic(report)
    print(windows, "windows,", count, "contrasts, largest arithmetic deviation", error)


if __name__ == "__main__":
    main()
