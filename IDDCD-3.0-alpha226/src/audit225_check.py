"""Read the compressed Alpha 225 challenge using no candidate or simulator code.

Rebuild every service assignment, clock, bill, receipt, record version, expiry
and score. Candidate votes are logged inputs; the checker verifies the effects
of composing those votes with the independently reconstructed protected set.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from copy import deepcopy
import gzip
from hashlib import sha256
from itertools import combinations
import json
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct, pack

from audit_check221 import Calendar, charges, ensure, run_length, signature, step

ROOT = Path(__file__).resolve().parent
SEEDS = list(range(32580000, 32580064))
ARMS = ("adaptive224", "adaptive225", "nohold225", "release225")
KINDS = ("flat", "quick", "long", "local", "quick16", "long16")
PHYSICAL = 1752064
WIRE = Struct("<6I")
DEN = {"S40": 400, "S94": 940, "C94": 940, "D94": 4700, "Y94": 1}
LIMITS = {"S94": .01, "C94": .005, "D94": .005, "Y94": 12.}
MAIN = "adaptive225"


def calendar(seed):
    """Different representation from the experimental runner. A site is an integer."""
    plant = Calendar(seed)
    old = plant.origin
    urn = Random("audit225/target/" + str(seed))
    pre = [tuple(urn.sample(list(range(5)), 2)) for _ in range(8)]
    events = []
    for _ in range(2):
        cycle = urn.sample(list(range(5)), 5)
        events += list(zip(cycle, cycle[1:] + cycle[:1], strict=True))
    urn.shuffle(events)
    resume = [*KINDS, *urn.sample(list(KINDS), 4)]
    urn.shuffle(resume)
    pin = Random("audit225/pin/" + str(seed))
    extra = Random("audit225/noise/" + str(seed))
    ensure(set(Counter(k for k, _ in events).values()) == {2} and
           set(Counter(resume).values()) == {1, 2}, "unbalanced targets")
    stable = (old, 0, 5)
    training = [stable]*128
    trials = []
    for i, (u, v) in enumerate(pre + events):
        left = [s for s in range(20) if old[s] == u]
        right = [s for s in range(20) if old[s] == v]
        denied = sum(1 << s for s in left + right)
        both = list(old)
        for s in left + right:
            both[s] = u+v-old[s]
        block = [(old, denied, u)]*18
        changed = (tuple(both), 0, 5)
        if i < 8:
            training += block + [changed]*48 + [stable]*46
            continue
        partial = list(old)
        a, b = pin.choice(left), pin.choice(right)
        partial[a], partial[b] = v, u
        other = extra.sample(sorted(set(old)-{u,v}), 2)
        double = tuple(sum(other)-k if k in other else k for k in both)
        ensure(Counter(double) == Counter(old) and sum(x != y for x, y in zip(double,old)) == 16,
               "second switch")
        f = {}
        for kind, span in zip(KINDS, [0, 8, 48, 48, 8, 48], strict=True):
            law = (tuple(partial), 0, 5) if kind == "local" else changed
            if kind.endswith("16"):
                law = (double, 0, 5)
            f[kind] = [law]*span + [stable]*(94-span)
        trials.append((u, block, f, resume[i-8]))
    ensure(len(training) == 1024 and len(trials) == 10, "experiment size")
    plant.schedules = {}
    return plant, training, trials


class Expiry:
    """Integer positions + event cohorts. Never import the learner's hold code."""

    def __init__(self):
        self.role = {}
        self.last = {}
        self.expire = {}  # place -> (first missed change, first allowed step)
        self.log = []

    def intake(self, end, s, now):
        old = self.role.get(s)
        verified = None
        if now >= 0:
            if s in self.expire and now == old:
                verified = self.expire[s][0]
            self.expire.pop(s, None)
            self.role[s] = now
            self.last[s] = end
        if self.expire:
            self.expire = {
                k: (start, min(until, end+6) if verified == start and self.role[k] == now else until)
                for k, (start, until) in self.expire.items() if until > end}
        if now >= 0 and old is not None and old != now:
            for k, role in self.role.items():
                if k == s or role not in (old, now):
                    continue
                first, deadline = self.expire.get(k, (end, end+24))
                self.expire[k] = first, min(first+36, max(deadline, end+24))

    def required(self, t, protected, policy, urgent):
        if t < 1024 or policy in ("adaptive224", "nohold225"):
            return 0
        if policy == "release225" and urgent:
            return 0
        mask = 0
        for place, (first, expiry) in self.expire.items():
            ensure(self.last[place] < first <= t < expiry <= first+36, "invalid retained evidence")
            mask |= 1 << place
        return mask & ~protected


def itinerary(ticks):
    return sha256(b"".join(pack("<20BIB", *k, f, j) for k, f, j in ticks)).hexdigest()


def selectiveness(trace, t, lens, policy, urgent, mask, hold, new, votes):
    ensure(mask < 1 << 20 and lens < 1 << 20 and not mask & lens,
           "invalid or overlapping planner masks", t)
    ensure(mask == votes | hold and new == hold & ~votes,
           "inconsistent intervention trace", t)
    ensure(hold == trace.required(t, lens, policy, urgent),
           "isolation does not match paid contacts", policy, t)
    ensure(not (t < 1024 and mask), "active teacher")
    pending = mask | lens
    while pending:
        bit = pending & -pending
        place = bit.bit_length() - 1
        ensure(place in trace.role and (lens & bit or trace.last[place] < t),
               "screen without a past service record", t)
        pending ^= bit


def replay(plant, arm, ticks, t0, state, book, raw, target=None):
    """Step using integer nodes only. No operational event list or latent labels is read."""
    entries = b64decode(raw["log"], validate=True)
    ensure(len(entries) == WIRE.size*len(ticks), "invalid record length")
    ensure(itinerary(ticks) == raw["calendar"], "altered environment", t0)
    plant.schedules[0] = [None]*t0 + ticks
    bill, led, chronology, gaps, stats = Counter(), sha256(), [], [], Counter()
    for j, row in enumerate(WIRE.iter_unpack(entries)):
        t = t0 + j
        s, prev = state[:2]
        code, mask, lens, hold, new, votes = row
        cmd, words = charges(code, book.log, bill, t)
        high = max(prev) >= .75
        selectiveness(book, t, lens, arm, high, mask, hold, new, votes)
        state, served, fill, fee = step(plant, 0, t, state, cmd, words)
        led.update(pack("<IBb7d", code, s, served, *state[1], fill, fee))
        if target is not None:
            chronology.append((row, served))
            gaps.append(state[1])
            stats["added94"] += new.bit_count()
            stats["held94"] += hold.bit_count()
            stats["urgentHeld94"] += hold.bit_count() if high else 0
            stats["activated94"] += int(bool(new))
            if 8 <= j < 48:
                # The exogenous truth first enters this separate accounting pass.
                actual = ticks[j][0]
                stats["S40"] += max(state[1]) >= .75
                stats["target40"] += state[1][target] >= .75
                stats["added40"] += new.bit_count()
                stats["held40"] += hold.bit_count()
                stats["screen40"] += mask.bit_count()
                mismatch = sum(1 << k for k, v in book.role.items()
                               if v != actual[k] and not (1 << k) & lens)
                stats["stale40"] += mismatch.bit_count()
                stats["exposed40"] += (mismatch & ~mask).bit_count()
                stats["false40"] += (mask & ~mismatch).bit_count()
                stats["falseAdded40"] += (new & ~mismatch).bit_count()
                if high:
                    stats["falseUrgent40"] += (new & ~mismatch).bit_count()
        book.intake(t+1, s, served)
    ensure(led.hexdigest() == raw["physical"], "physical ledger mismatch")
    if target is not None:
        stats["S94"] = sum(max(g) >= .75 for g in gaps)
        stats["C94"] = sum(max(g) >= 1. for g in gaps)
        stats["D94"] = fsum(fsum(g) for g in gaps)
        stats["Y94"] = max(run_length(d >= .75 for d in column) for column in zip(*gaps))
        ensure((stats["S40"], stats["S94"], stats["C94"]) ==
               (raw["acute"], raw["severe"], raw["limit"]), "registered outcomes changed")
    return state, chronology, stats


def first(left, right):
    ensure(len(left) == len(right) == 94, "short path")
    for t, ((a, x), (b, y)) in enumerate(zip(left, right, strict=True), 1):
        ensure(a == b, "behavior differed before the first informative feedback", t)
        if x != y:
            ensure(t <= 48 and min(x, y) >= 0, "unexpected receipt divergence", t)
            return t
    return 0


def policy(plant, training, trials, seed, arm, key, sample):
    ensure((seed, arm, key) == (sample["seed"], sample["policy"], sample["key"]),
           "allocation changed")
    book = Expiry()
    state, _, _ = replay(plant, arm, training, 0, plant.root, book, sample["training"])
    pooled = {k: Counter() for k in KINDS}
    witnesses = {a+"/"+b: [] for a, b in combinations(KINDS, 2)}
    for j, ((u, block, frames, keep), row) in enumerate(zip(trials, sample["episodes"], strict=True)):
        ensure(keep == row["keep"] and set(row["branches"]) == set(KINDS), "invalid resume path")
        t = 1024 + j*112
        state, _, _ = replay(plant, arm, block, t, state, book, row["block"])
        outputs = {}
        for kind in KINDS:
            copy = deepcopy(book)
            after, trace, stats = replay(plant, arm, frames[kind], t+18, state, copy,
                                         row["branches"][kind], u)
            worst = stats.pop("Y94")
            pooled[kind].update(stats)
            pooled[kind]["Y94"] = max(pooled[kind]["Y94"], worst)
            outputs[kind] = after, copy, trace
        diff = {a + "/" + b: first(outputs[a][2], outputs[b][2])
                for a, b in combinations(KINDS, 2)}
        ensure(diff == row["first"] and (not diff["quick/long"] or diff["quick/long"] >= 9)
               and (not diff["quick16/long16"] or diff["quick16/long16"] >= 9),
               "bad distinction date")
        for k, d in diff.items():
            witnesses[k].append(d)
        state, book = outputs[keep][:2]
    return {k: dict(c) for k, c in pooled.items()}, witnesses


def world(data, seed, key):
    ensure(data["seed"] == seed and set(data["traces"]) == set(ARMS), "world mismatch")
    plant, training, trials = calendar(seed)
    summaries, differences = {}, {}
    for arm in ARMS:
        raw = data["traces"][arm]
        ensure(raw["training"] == data["traces"]["adaptive224"]["training"], "training differs")
        summaries[arm], differences[arm] = policy(plant, training, trials, seed, arm, key, raw)
    return summaries, differences



def realized(trace):
    """Only the predetermined continuation, including each common outage."""
    for row in trace["episodes"]:
        for section in (row["block"], row["branches"][row["keep"]]):
            yield from WIRE.iter_unpack(b64decode(section["log"], validate=True))


def onset(a, b):
    marks = dict(hold=None, mask=None, command=None, wire=None)
    for t, (x, y) in enumerate(zip(a, b, strict=True), 1025):
        if marks["hold"] is None and x[3] != y[3]:
            marks["hold"] = t
        if marks["mask"] is None and x[1] != y[1]:
            marks["mask"] = t
        if marks["wire"] is None and x != y:
            marks["wire"] = t
        if marks["command"] is None and x[0] & 7 != y[0] & 7:
            marks["command"] = t
    ensure(marks["wire"] == marks["hold"], "ablation affects the decision before treatment")
    return marks


def quantile(ordered, q):
    pos = (len(ordered)-1)*q
    i = int(pos)
    if i == len(ordered)-1:
        return ordered[-1]
    return ordered[i] + (pos-i)*(ordered[i+1]-ordered[i])


def contrast(values, unit, draws, width, margin=None):
    n = len(values)
    ordered = sorted(fsum(map(values.__getitem__, row))/(n*unit) for row in draws)
    q = .025/width
    lo, hi = quantile(ordered, q), quantile(ordered, 1-q)
    out = dict(mean=fmean(values)/unit, interval=[lo, hi], improved=hi<0., worse=lo>0.,
               lower=sum(v < 0 for v in values), same=values.count(0), higher=sum(v > 0 for v in values))
    if margin is not None:
        out.update(margin=margin, passed=hi<=margin, excessive=lo>margin)
    else:
        ranking = sorted(enumerate(values), key=lambda pair: (-pair[1], pair[0]))
        out.update(max_seed=SEEDS[ranking[0][0]], maximum=ranking[0][1]/unit,
                   high7=fmean(v for i, v in ranking[:7])/unit)
    return out


def summarize(rows):
    count = len(rows)
    ensure(count == 64, "wrong number of independent worlds")
    gen = Random(32589997)
    draws = [bytes(gen.randrange(count) for _ in range(count)) for _ in range(50000)]
    rates, tests, safety = {}, {}, {}

    def delta(kind, control, metric="S40"):
        return [m[MAIN][kind][metric] - m[control][kind][metric] for m in rows]

    for scene in KINDS:
        rates[scene] = {}
        for arm in ARMS:
            group = [m[arm][scene] for m in rows]
            rate = {k: fmean(g[k] for g in group)/v for k, v in DEN.items()}
            for k in ("target40", "added40", "held40", "stale40", "screen40", "exposed40",
                      "false40", "falseAdded40", "falseUrgent40", "held94", "added94",
                      "urgentHeld94", "activated94"):
                rate[k] = sum(g.get(k, 0) for g in group)
            ensure(rate["false40"] + rate["stale40"] - rate["exposed40"] == rate["screen40"]
                   and rate["falseAdded40"] <= rate["added40"] <= rate["held40"],
                   "masks not partitioned")
            rates[scene][arm] = rate
            if arm != MAIN:
                tests[scene+"/"+arm] = contrast(delta(scene, arm), 400, draws, 22)
        for metric, margin in LIMITS.items():
            safety[scene+"/"+metric] = contrast(delta(scene, "adaptive224", metric),
                                                  DEN[metric], draws, 24, margin)
    for scene, ref in (("quick", "long"), ("local", "long"), ("quick16", "long16"),
                       ("long16", "long")):
        values = [x-y for x, y in zip(delta(scene, "nohold225"), delta(ref, "nohold225"),
                                     strict=True)]
        tests[scene+"-"+ref+"/nohold225"] = contrast(values, 400, draws, 22)
    ensure(len(tests) == 22 and len(safety) == 24, "incomplete comparisons")
    return dict(rates=rates, tests=tests, safety=safety,
                counts=dict(improved=sum(m["improved"] for m in tests.values()),
                            worse=sum(m["worse"] for m in tests.values()),
                            within=sum(m["passed"] for m in safety.values()),
                            over=sum(m["excessive"] for m in safety.values())))


def verify(source, lock):
    meta = json.loads(lock.read_bytes())
    seal = signature(lock)
    ensure(meta["policies"] == list(ARMS) and meta["cases"] == list(KINDS)
           and meta["seeds"] == SEEDS and meta["key"] == 32589991
           and meta["draw"] == 32589997 and meta["samples"] == 50000
           and meta["physical"] == PHYSICAL, "protocol mismatch")
    for name, value in meta["files"].items():
        ensure((ROOT / name).resolve().is_relative_to(ROOT)
               and signature(ROOT / name) == value, "changed dependency", name)
    rows, signatures = [], {}
    first_action = {arm: [] for arm in ("nohold225", "release225")}
    keys = Random(32589991)
    with gzip.open(source, "rt", encoding="utf8") as fp:
        for seed in SEEDS:
            data = json.loads(next(fp))
            ensure(data["lock"] == seal, "wrong frozen candidate")
            results, contacts = world(data, seed, keys.getrandbits(64))
            rows.append(results)
            traces = data["traces"]
            for control, onset_times in first_action.items():
                onset_times.append(dict(seed=seed, **onset(realized(traces[MAIN]),
                                                         realized(traces[control]))))
            for arm, recordings in contacts.items():
                for pair, times in recordings.items():
                    acc = signatures.setdefault(arm+"/"+pair, Counter())
                    acc.update(times)
        ensure(next(fp, None) is None, "extra observations")
    totals = {k: dict(total=sum(v.values()), never=v[0],
                      earliest=min((x for x in v if x), default=0),
                      latest=max(v)) for k, v in signatures.items()}
    ensure(len(totals) == 60 and all(x["total"] == 640 for x in totals.values()),
           "missing forks")
    result = summarize(rows)
    result.update(lock=seal, archive=signature(source), worlds=64, physical=PHYSICAL,
                  probes=64*4*10*15, windows=64*4*10*6, prefixes=totals, onsets=first_action,
                  by_world=[dict(seed=seed, scores=s) for seed, s in zip(SEEDS, rows, strict=True)])
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=ROOT / "audit225.jsonl.gz")
    cli.add_argument("--report", type=Path, default=ROOT / "audit225.json")
    args = cli.parse_args()
    report = verify(args.data, ROOT / "audit225_lock.json")
    ensure(report == json.loads(args.report.read_bytes()), "verification differs from report")
    print("All independent histories, expiry cohorts and paired intervals matched.", report["counts"])
