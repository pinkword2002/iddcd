"""Read-only second calculator for cadence220, independent of the model and simulator.

D is a per-run input here. Use cadence220.py --rebuild for direct physical checks.
S is counted from the binary ledger. Interval endpoints use inclusive quantiles.
"""
from argparse import ArgumentParser
from base64 import b64decode
import gzip
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import quantiles
import zlib

CASES = ("sync5", "spread5", "sync20", "spread20")
ARMS = ("adaptive220", "wait0", "wait12", "oldreturn220")
SEEDS = range(2206000, 2206064)
LOCK = dict(script="3d84187d252a44d2b735530bbc8095e8c5dea2151ebfb9c8ae5e96e7871d73e5",
            plan="1348a22d823c3d0050945a8c2609fbd0d346ca41add9be4dbe9d884fb40b2fbe",
            freeze="0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975")
ROOT = Path(__file__).resolve().parent


def check(test, *info):
    if not test:
        raise AssertionError(info)


def calendars(seed):
    rng = Random("fixed-pause220/" + str(seed))
    phase = rng.randrange(80)
    order = rng.sample(range(20), 20)
    result = {}
    for name in CASES:
        width = 5 if name.endswith("5") else 20
        period = width * 4
        pulse = bytearray(period * 20)
        for rank, site in enumerate(order):
            start = (rank * (width // 5) if name.startswith("spread") else 0) - phase
            for i in range(start, start + width):
                pulse[(i % period) * 20 + site] = 1
        data = bytes(160*20) + pulse * (1280//period) + bytes(96*20)
        check(len(data) == 1536*20 and sum(data) == 20*320, "margins")
        result[name] = sha256(data).hexdigest()
    return result


def decode(blob, size):
    obj = zlib.decompressobj()
    data = obj.decompress(b64decode(blob, validate=True), size + 1)
    check(obj.eof and not obj.unused_data and len(data) == size, "archive")
    return data


def paired_row(row, seed, auth):
    check((row["seed"], row["stream"]) == (seed, auth), "seed or authorization")
    check(row["calendars"] == calendars(seed), "outage schedules")
    group = row["records"]
    check(set(group) == set(CASES), "environments")
    backgrounds = set()
    prefixes = {}
    for name in CASES:
        check(set(group[name]) == set(ARMS), "arms")
        for arm, rec in group[name].items():
            backgrounds.add(rec["background"])
            data = decode(rec["ledger"], 4*1536)
            waits = decode(rec["waits"], 1536)
            marks = decode(rec["marks"], 1536)
            before = tuple(data[j:j+160] for j in range(0, 4*1536, 1536))
            pre = before + (waits[:160], marks[:160])
            check(pre == prefixes.setdefault(arm, pre), "pre-period", seed, arm, name)
            info = data[2*1536:3*1536]
            scores = rec["outcomes"]
            for start, stop, metric in ((0, 160, "warm_S"), (160, 1440, "S"),
                                        (1440, 1536, "post_S")):
                n = sum(x & 1 for x in info[start:stop])
                check(n / (stop - start) == scores[metric], "severe count", metric)
            if arm in ("wait0", "wait12"):
                due = 1 if arm == "wait0" else 13
                for s, flag, wait in zip(data[3*1536:], info, waits, strict=True):
                    set_now = (s & 96) == 64 or ((flag >> 4) & 7) == 4
                    check(wait == due * set_now, "fixed hold", arm)
    check(len(backgrounds) == 1, "unmatched background", seed)
    return group


def estimates(batches, left, right, metric, fixed):
    coefficients = {name: [int(x == name) for x in CASES] for name in CASES}
    if fixed:
        coefficients.update(spread_minus_sync5=(-1, 1, 0, 0), spread_minus_sync20=(0, 0, -1, 1))
    else:
        coefficients["mean"] = (.25,) * 4
    coefficients["interaction"] = (1, -1, -1, 1)
    outputs = {name: [] for name in coefficients}
    for group in batches:
        scale = 1280 if metric == "S" else 1
        def value(case, arm):
            x = group[case][arm]["outcomes"][metric]
            return round(x * scale) if metric == "S" else x
        delta = [value(name, left) - value(name, right) for name in CASES]
        for label, weights in coefficients.items():
            outputs[label].append(fsum(w*x for w, x in zip(weights, delta, strict=True)) / scale)
    return outputs


def raw_values(batches, left, right, scene, metric):
    """Replicate floating-point evaluation order before the integer S check."""
    values = []
    for group in batches:
        diff = [group[name][left]["outcomes"][metric] - group[name][right]["outcomes"][metric]
                for name in CASES]
        short, long = diff[1] - diff[0], diff[3] - diff[2]
        extra = dict(spread_minus_sync5=short, spread_minus_sync20=long,
                     interaction=long-short, mean=fsum(diff)/4)
        values.append(extra[scene] if scene in extra else diff[CASES.index(scene)])
    return values


def signs(values):
    return [sum(n < 0 for n in values), values.count(0), sum(n > 0 for n in values)]


def descriptive(batches, results):
    check(set(results) == set(CASES), "descriptive results")
    for case, by_arm in results.items():
        check(set(by_arm) == set(ARMS), "descriptive controls")
        for arm, actual in by_arm.items():
            records = [group[case][arm] for group in batches]
            metrics = {k: fsum(row["outcomes"][k] for row in records)/64
                       for k in records[0]["outcomes"]}
            scores = [row["progress220"] for row in records]
            total = sum(q["returns"] for q in scores)
            metrics["full_revisits"] = total
            for field in ("prior", "brier"):
                metrics[field+"_mean"] = fsum(q[field+"_sum"] for q in scores)/total if total else None
            check(metrics == actual, "descriptive statistics", case, arm)


def audit(folder):
    report = json.loads((folder / "cadence220.json").read_bytes())
    check(report["design"] == dict(**LOCK, arms=list(ARMS), cases=list(CASES), seeds=list(SEEDS),
                                   steps=1536, warm=160, intervention=1280, post=96, per_site=320,
                                   actions=1572864, authorization=2206970, bootstrap_seed=2206971,
                                   bootstrap=50000, families=[14, 36]), "design")
    stream = Random(2206970)
    with gzip.open(folder / "cadence220.jsonl.gz", "rt", encoding="utf8") as data:
        batches = [paired_row(json.loads(line), seed, stream.getrandbits(64))
                   for seed, line in zip(SEEDS, data, strict=True)]
    descriptive(batches, report["means"])
    rng = Random(2206971)
    samples = [bytes(rng.randint(1,64) - 1 for _ in SEEDS) for _ in range(50_000)]
    secondary = report["adaptive_minus"]
    check(set(secondary) == set(ARMS[1:]), "competitors")
    total = {14: 0, 36: 0}
    rounded = []
    replicated, dominant = {}, {}
    trials = [("wait12", "wait0", report["fixed_12_minus_0"], 14)]
    trials += [(ARMS[0], right, item, 36) for right, item in secondary.items()]
    for left, right, data, family in trials:
        wins = []
        for metric in ("D", "S"):
            values = estimates(batches, left, right, metric, family == 14)
            check(values.keys() == data.keys(), "contrasts")
            bounds = {}
            for scene, x in values.items():
                check(set(data[scene]) == {"D", "S"}, "outcomes")
                item = data[scene][metric]
                draws = (fsum(map(x.__getitem__, ids))/64 for ids in samples)
                cuts = quantiles(draws, n=40*family, method="inclusive")
                bounds[scene] = cuts[0], cuts[-1]
                for a, b in zip((fsum(x)/64, cuts[0], cuts[-1]),
                                (item["mean"], *item["interval"]), strict=True):
                    check(isclose(a, b, abs_tol=2e-12, rel_tol=0), "estimate", scene, a, b)
                exact = signs(x)
                given = [item[k] for k in ("lower", "equal", "higher")]
                raw = raw_values(batches, left, right, scene, metric)
                check(given == signs(raw), "paired signs", scene)
                if given != exact:
                    # A contrast involving several S counts may turn an exact tie
                    # into a signed rounding residual in the floating-point ledger.
                    ties = [(s, r) for s, r, e in zip(SEEDS, raw, x) if r and not e]
                    check(metric == "S" and given[1] + len(ties) == exact[1]
                          and all(abs(r) < 2e-15 for _, r in ties), "signs", given, exact)
                    rounded.append((left, right, scene, given, exact, ties))
                total[family] += 1
            if family == 14:
                replicated[metric] = (bounds["spread5"][0] > 0 and bounds["spread20"][1] < 0
                                      and bounds["interaction"][1] < 0)
            else:
                wins.extend(bounds[scene][1] < 0 for scene in CASES)
        if wins:
            dominant[right] = all(wins)
    check(total == {14: 14, 36: 36} and report["replication"] == replicated
          and report["dominant"] == dominant, "decisions")
    print("paired seeds", len(batches), "contrasts", total, "exact S sign revisions", rounded)
    print("replication", replicated, "dominance", dominant)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--out", type=Path, default=ROOT)
    audit(cli.parse_args().out)
