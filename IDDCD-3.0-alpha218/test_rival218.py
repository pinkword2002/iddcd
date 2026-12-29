"""Reproduce the independent fixed-rule comparison with the Python standard library.

    python3 -B test_rival218.py
    python3 -B test_rival218.py --study > rival_check218.json

No Alpha 218 learner, benchmark, hidden labels or earlier score files are used.
"""
from collections import Counter, deque
from dataclasses import replace
from hashlib import sha256
import json
from random import Random
from statistics import fmean
import sys
import unittest

from audit216 import check_cost
from audit217 import Mute12
from mind216 import Individual216
from mind217 import Individual217
from rival217 import Rival217
from rival218 import Rival218
from scenes217 import SCENES, World217

DEV = range(2184200, 2184210)
VALID = range(2184350, 2184366)
DEV_T, VALID_T = 640, 768
OPTIONS = ((12, 1.), (12, 1.5), (12, 2.), (12, .8), (6, 1.5), (24, 1.5))
ARMS = dict(rival218=Rival218, mute12=Mute12, rival217=Rival217,
            adaptive217=Individual217)
HORIZON = 6
BOOT_SEED = 2184499


def require(ok, *why):
    if not ok:
        raise AssertionError(why)


class Sweep(Individual216):
    """Pre-freeze candidates. Includes the unchanged 12-tick mute control."""

    def __init__(self, hold, boost):
        super().__init__(714, "mute")
        self.delay, self.bonus = hold, boost

    def _redirect217(self, o, d, paths, ranked, local):
        if local is not None:
            i = local[0]
            value, site, state, risk = ranked[i]
            ranked[i] = (value * self.bonus, site, state, risk)

    def receive(self, r):
        super().receive(r)
        if not self.locked and self.last["kind"] == "trial" and not any(r.intake):
            self.hold[r.site] = self.t + self.delay


def development_trial(a, seed, scene, steps=DEV_T):
    w = World217(seed, scene)
    gap = sev = run = peak = meter = 0
    paid = deque(maxlen=32)
    actions = bytearray()
    for t in range(1, steps + 1):
        o, d, rates = w.public, w.gaps, w.rates
        k = a.decide(o, d)
        z = a.last
        paid.append(int(k == 6))
        meter = max(meter, sum(paid))
        require(meter <= 2 and a.queries215 == 0 and z["expanded"] <= 6 and
                z["valued"] <= 7 and z["calls"] <= 1 and not a.scanned, seed, scene, t)
        r = w.step(k, z["tokens"])
        loss, y = check_cost(o, d, rates, k, z["tokens"], r)
        a.receive(r)
        gap += loss
        sev += y
        run = run+1 if y else 0
        peak = max(peak, run)
        actions.append(k)
    return [gap/steps, sev/steps, peak, meter, sha256(actions).hexdigest()]


def develop():
    return {str(hb): {s: [development_trial(Sweep(*hb), seed, s) for seed in DEV]
                      for s in SCENES} for hb in OPTIONS}


def summarize_dev(records):
    table = []
    for hold, weight in OPTIONS:
        rows = records[str((hold, weight))]
        pooled = [row for scene in SCENES for row in rows[scene]]
        require(len(pooled) == len(DEV)*len(SCENES), "incomplete sweep")
        table.append(dict(pause=hold, local_weight=weight, gap=fmean(x[0] for x in pooled),
                          severe=fmean(x[1] for x in pooled), longest=fmean(x[2] for x in pooled),
                          gap_by_scene={s: fmean(x[0] for x in rows[s]) for s in SCENES},
                          peak_paid=max(x[3] for x in pooled),
                          digest=sha256("".join(x[4] for x in pooled).encode()).hexdigest()))
    pick = min(table, key=lambda row: row["gap"])
    require((pick["pause"],pick["local_weight"]) == (Rival218.PAUSE, Rival218.LOCAL_WEIGHT),
            "frozen setting differs from development selection")
    return table


def arrivals(events, steps):
    """First other-site closed service within 6 ticks of each double miss.

    Overlap is allowed. Discard all incomplete windows including early arrivals.
    An observed failure is evidence too. This is descriptive and policy-specific.
    """
    out = Counter(windows=0, censored=0, by2=0, by4=0, by6=0, hits=0)
    for i, (anchor, origin, served) in enumerate(events):
        if served:
            continue
        if anchor + HORIZON > steps:
            out["censored"] += 1
            continue
        out["windows"] += 1
        for j in range(i+1, len(events)):
            at, other, hit = events[j]
            if at-anchor > HORIZON:
                break
            if other != origin:
                for k in (2, 4, 6):
                    out["by"+str(k)] += int(at-anchor <= k)
                out["hits"] += int(hit)
                break
    return dict(out)


def evaluate(arm, seed, scene, steps=VALID_T):
    a = ARMS[arm](714)
    w = World217(seed, scene)
    gap = severe = run = peak = hits = active = 0
    metering, memory, checks = (deque(maxlen=32) for _ in range(3))
    peak_paid = peak_reads = peak_checks = 0
    events, actions = [], bytearray()
    for t in range(1, steps+1):
        o, d, rates = w.public, w.gaps, w.rates
        old, prior, closed = a.queries215, a.provisional, a.reg.closed
        k = a.decide(o, d)
        z = a.last
        metering.append(int(k == 6))
        memory.append(a.queries215 - old)
        checks.append(int(a._view["started"]) if isinstance(a, Individual217) else 0)
        active += checks[-1]
        peak_paid = max(peak_paid, sum(metering))
        peak_reads = max(peak_reads, sum(memory))
        peak_checks = max(peak_checks, sum(checks))
        require(peak_paid <= 2 and peak_reads <= 10 and peak_checks <= 4 and
                memory[-1] in (0, 1) and len(a.refs) <= 4 and not a.scanned and
                z["expanded"] <= 6 and z["valued"] <= 7 and z["calls"] <= 1,
                "budget", seed, scene, arm, t)
        if o.ready and o.meter is not None:
            require(k == 4 + o.meter, "meter")
        elif prior and o.ready and prior[0] == o.site:
            require(k == 5-prior[1] and z["kind"] == "trial", "retry")
        require(o.ready or k not in (4, 5), "unavailable")
        r = w.step(k, z["tokens"])
        loss, y = check_cost(o, d, rates, k, z["tokens"], r)
        a.receive(r)
        served = any(r.intake)
        ended = served or z["kind"] == "trial"
        require(a.reg.closed-closed == int(ended), "unobserved label")
        if ended:
            events.append((t, r.site, served))
        if arm == "rival218" and ended and not served:
            require(a.hold[r.site] == t+Rival218.PAUSE, "pause")
        gap += loss
        severe += y
        run = run+1 if y else 0
        peak = max(peak, run)
        hits += int(served)
        actions.append(k)
    require(a.t == w.t == steps and len(events) == a.reg.closed, "clock")
    if arm != "adaptive217":
        require(a.queries215 == active == 0, "unexpected retrieval or cross-check")
    data = dict(gap=gap/steps, severe=severe/steps, longest=peak, service=hits/steps,
                paid=a.queries, reads=a.queries215, cross=active, tokens=a.tokens,
                peak_paid=peak_paid, peak_reads=peak_reads, peak_cross=peak_checks,
                actions=sha256(actions).hexdigest())
    if arm != "adaptive217":
        data["uncommitted"] = arrivals(events, steps)
    return data


def aggregate(rows):
    scores = {k: fmean(r[k] for r in rows) for k in
              ("gap", "severe", "longest", "service", "paid", "reads", "cross", "tokens")}
    scores.update({k: max(r[k] for r in rows)
                   for k in ("peak_paid", "peak_reads", "peak_cross")})
    if "uncommitted" in rows[0]:
        x = Counter()
        for row in rows:
            x.update(row["uncommitted"])
        for k in (2, 4, 6):
            x["p"+str(k)] = x["by"+str(k)] / x["windows"] if x["windows"] else None
        scores["uncommitted"] = dict(x)
    return scores


def paired(data, other, metric):
    # Resample complete seeds. The five matched scenes stay together.
    diff = [fmean(data["rival218"][s][i][metric] - data[other][s][i][metric]
                  for s in SCENES) for i in range(len(VALID))]
    rng = Random(BOOT_SEED)
    sample = sorted(fmean(rng.choices(diff, k=len(diff))) for _ in range(10000))
    return dict(delta=fmean(diff), low=sample[249], high=sample[9749],
                better=sum(x < 0 for x in diff), ties=diff.count(0), by_seed=diff)


def study(development):
    sweep = summarize_dev(development)
    data = {arm: {s: [evaluate(arm, seed, s) for seed in VALID] for s in SCENES}
            for arm in ARMS}
    summary = {arm: aggregate([r for s in SCENES for r in data[arm][s]]) for arm in ARMS}
    by_scene = {s: {arm: aggregate(data[arm][s]) for arm in ARMS} for s in SCENES}
    contrasts = {other: {k: paired(data, other, k) for k in ("gap", "severe", "longest")}
                 for other in ARMS if other != "rival218"}
    return dict(name="IDDCD 3.0 Alpha 218 independent fixed-rule control",
                development=dict(seeds=list(DEV), steps=DEV_T, selection="minimum mean gap",
                                 options=sweep),
                validation=dict(seeds=list(VALID), steps=VALID_T, scenes=list(SCENES),
                                summary=summary, by_scene=by_scene,
                                rival_minus_other=contrasts, rows=data),
                bootstrap=dict(seed=BOOT_SEED, unit="paired seed over all five scenes",
                               samples=10000, percentile_ranks=[250, 9750]),
                total_steps=len(SCENES)*(len(DEV)*len(OPTIONS)*DEV_T +
                                         len(VALID)*len(ARMS)*VALID_T))


def verify(report):
    """Recompute every aggregate from the saved held-out trajectory summaries."""
    dev, val = report["development"], report["validation"]
    require(dev["seeds"] == list(DEV) and val["seeds"] == list(VALID) and
            not set(DEV).intersection(VALID), "seed overlap")
    require(dev["steps"] == DEV_T and val["steps"] == VALID_T and
            val["scenes"] == list(SCENES) and report["total_steps"] == 437760, "design")
    pick = min(dev["options"], key=lambda row: row["gap"])
    require((pick["pause"], pick["local_weight"]) ==
            (Rival218.PAUSE, Rival218.LOCAL_WEIGHT), "selection")
    data = val["rows"]
    for arm in ARMS:
        for scene in SCENES:
            rows = data[arm][scene]
            require(len(rows) == len(VALID), "missing seed")
            for row in rows:
                require(0 <= row["gap"] <= 1 and 0 <= row["severe"] <= 1 and
                        row["longest"] <= row["severe"]*VALID_T+1e-9 and
                        row["peak_paid"] <= 2 and row["peak_reads"] <= 10 and
                        row["peak_cross"] <= 4 and len(row["actions"]) == 64, "row")
                if arm != "adaptive217":
                    u = row["uncommitted"]
                    require(row["reads"] == row["cross"] == 0 and
                            0 <= u["by2"] <= u["by4"] <= u["by6"] <= u["windows"]
                            and 0 <= u["hits"] <= u["by6"], "event counts")
            require(aggregate(rows) == val["by_scene"][scene][arm], "scene aggregation")
        require(aggregate([r for s in SCENES for r in data[arm][s]]) == val["summary"][arm],
                "overall aggregation")
        if arm != "rival218":
            for k in ("gap", "severe", "longest"):
                require(paired(data, arm, k) == val["rival_minus_other"][arm][k], "pairing")


class RivalTests(unittest.TestCase):
    def test_caps(self):
        for bad in ({"cap": 7}, {"budget": 3}, {"window": 33}):
            with self.assertRaises(ValueError):
                Rival218(**bad)
        self.assertEqual(Rival218().explain()["rival218"],
                         dict(pause=12, local_weight=1.5))

    def test_local_rescore(self):
        a = Rival218()
        remote = (1.2, (True, 0, 3), (), .5)
        local = (1., (False, 0, 1), (), .2)
        ranked = [remote, local]
        self.assertIsNone(a._redirect217(None, None, None, ranked, None))
        self.assertEqual(ranked, [remote, local])
        self.assertIsNone(a._redirect217(None, None, None, ranked, (1, None, .2, 1)))
        self.assertEqual(ranked, [remote, (1.5, *local[1:])])

    def test_arrival_clock(self):
        # Same-site resolutions do not count. A different double miss at +6 does.
        seq = [(1, "A", False), (3, "A", True), (7, "B", False),
               (9, "C", True), (12, "C", False), (13, "A", True)]
        self.assertEqual(arrivals(seq, 13),
                         dict(windows=2, censored=1, by2=1, by4=1, by6=2, hits=1))
        self.assertEqual(arrivals([(1, "A", False), (8, "B", True)], 9)["by6"], 0)

    def test_repeat_rejection_and_reset(self):
        def forbidden(*args):
            raise AssertionError("episodic lookup")
        a = Rival218(actor="test", epoch=8)
        w = World217(2184281, "patch")
        failed = 0
        for _ in range(240):
            o, d = w.public, w.gaps
            k = a.decide(o, d, lookup=forbidden)
            snapshot = (a.calls, a.queries, a.tokens, a.reg.closed, dict(a.hold), a.trace216)
            self.assertEqual(a.decide(o, d), k)
            self.assertEqual(len(a.perspectives()["six"]), 6)
            r = w.step(k, a.last["tokens"])
            with self.assertRaises(ValueError):
                a.receive(replace(r, serial=r.serial+1))
            self.assertEqual(snapshot, (a.calls, a.queries, a.tokens, a.reg.closed,
                                        a.hold, a.trace216))
            a.receive(r)
            if a.last["kind"] == "trial" and not any(r.intake):
                failed += 1
                self.assertEqual(a.hold[r.site], a.t+12)
            with self.assertRaises(ValueError):
                a.receive(r)
        self.assertGreater(failed, 0)
        self.assertEqual(a.queries215, 0)
        self.assertEqual(a.reg.score_count, 0)
        a.enter()
        self.assertEqual((a.epoch, a.hold, a.reg.closed), (9, {}, 0))

    def test_frozen_learning(self):
        a, w = Rival218(), World217(2184282, "outage")
        a.freeze()
        for _ in range(128):
            k = a.decide(w.public, w.gaps)
            a.receive(w.step(k, a.last["tokens"]))
        self.assertEqual((a.reg.closed, a.queries215, a.models.n), (0, 0, 0))

    def test_identical_to_selected_sweep(self):
        for s in SCENES:
            got = development_trial(Rival218(), 2184283, s, 128)
            expected = development_trial(Sweep(12, 1.5), 2184283, s, 128)
            self.assertEqual(got, expected)

    def test_controls_and_metering(self):
        for arm in ARMS:
            evaluate(arm, 2184284, "switch", 112)


if __name__ == "__main__":
    if sys.argv[1:] == ["--study"]:
        packet = study(develop())
        verify(packet)
        print(json.dumps(packet, sort_keys=True, indent=2, allow_nan=False))
    else:
        unittest.main()
