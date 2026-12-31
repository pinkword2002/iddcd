"""A fixed direct-action competitor and two independent information-value tests.

All optional study runs use a single process. Run with --study for machine-readable
development, held-out and paired-fork results. See rival219.md.
"""
from collections import deque
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from math import fsum, log2
from pathlib import Path
from random import Random
from statistics import fmean
import sys
import unittest

from audit216 import check_cost
from mind218 import Individual218
from rival218 import Rival218
from rival219 import Rival219
from scenes217 import SCENES, World217

DEVELOP = tuple(range(2194130, 2194146))
VALID = tuple(range(2194300, 2194324))
DEV_STEPS, TEST_STEPS = 896, 1024
DRAWS, RANDOM_SEED = 20000, 2194399
HORIZON = 12
OPTIONS = (
    (1.50, 12, 1., True),
    (1.50, 12, 1., False),
    (1.00, 12, 1., True),
    (1.25, 12, 1., True),
    (1.75, 12, 1., True),
    (1.50, 12, 1.35, True),
    (1.25, 12, 1.35, True),
    (1.50, 6, 1., True),
    (1.50, 18, 1., True),
)


def require(ok, *why):
    if not ok:
        raise AssertionError(why)


class Sweep(Rival219):
    """Development-only urgency rescaling of the already compiled bids."""
    def _redirect217(self, o, d, paths, ranked, local):
        super()._redirect217(o, d, paths, ranked, local)
        if self.URGENT != 1.:
            role = max(range(5), key=d.__getitem__)
            for i, (score, site, state, risk) in enumerate(ranked):
                hit = self.wm.service.get(site)
                if hit and hit[0] == role:
                    ranked[i] = (score*self.URGENT, site, state, risk)


def candidate(option):
    a = Sweep(714)
    a.LOCAL_WEIGHT, a.PAUSE, a.URGENT, a.REUSE = option
    return a


def score(row):
    return row["gap"] + .15*row["severe"]


def development():
    trials = []
    for option in OPTIONS:
        digest = sha256()
        gaps, burdens, peaks = [], [], []
        for seed, scene in product(DEVELOP, SCENES):
            a = candidate(option)
            w = World217(seed, scene)
            actions = bytearray()
            g = s = l = p = 0
            for _ in range(DEV_STEPS):
                o, d, rates = w.public, w.gaps, w.rates
                act = a.decide(o, d)
                z = a.last
                require(z["expanded"] <= 6 and z["valued"] <= 7 and not a.scanned
                        and z["calls"] <= 1 and a.queries == a.queries215 == 0,
                        seed, scene, option)
                r = w.step(act, z["tokens"])
                loss, severe = check_cost(o, d, rates, act, z["tokens"], r)
                a.receive(r)
                actions.append(act)
                g += loss
                s += severe
                l = l+1 if severe else 0
                p = max(p, l)
            digest.update(actions)
            gaps.append(g/DEV_STEPS)
            burdens.append(s/DEV_STEPS)
            peaks.append(p)
        row = dict(option=list(option), gap=fmean(gaps), severe=fmean(burdens),
                   longest=fmean(peaks), digest=digest.hexdigest())
        trials.append(dict(**row, objective=score(row)))
        print(option, score(row), row["gap"], row["severe"], row["longest"],
              file=sys.stderr, flush=True)
    return trials


if __name__ == "__main__" and sys.argv[1:] == ["--develop"]:
    print(json.dumps(development(), sort_keys=True, indent=2, allow_nan=False))
    raise SystemExit


def two_ticks(h, q, m, amount=F(2, 5)):
    """Exact enumeration: a hidden early block, then an available service.

    The first need pays each action fee and can receive a service of fixed size.
    No exogenous drift or clipping. All other four needs are constant.
    """
    buy = press = F(0)
    meter, fee = F(9, 1000), F(3, 1000)
    for ready, right, read_correct in product((0, 1), repeat=3):
        weight = (h if ready else 1-h)*(q if right else 1-q)*(m if read_correct else 1-m)
        after_one = F(3, 5) + meter
        after_two = after_one + fee - amount*read_correct
        buy += weight * (after_one + after_two)/10
        early = ready and right
        after_one = F(3, 5) + fee - amount*early
        after_two = after_one if early else after_one + fee - amount*(not right)
        press += weight * (after_one + after_two)/10
    expected = (F(12, 1000) + fee*h*q + amount*(2*h*q+1-q-m))/10
    require(buy-press == expected, "counterexample")
    return float(buy-press)


class DisableOne(Rival218):
    """Used on the evaluation copy only. No access to the receipt in choosing."""
    skip_once = False

    def _choose_key(self, o, d, can):
        return super()._choose_key(o, d, can and not self.skip_once)


def build(arm, stream):
    if arm == "direct_only":
        return candidate((1.5, 12, 1., False))
    if arm == "adaptive218":
        return Individual218(714, stream=stream)
    return {"rival218": Rival218, "rival219": Rival219}[arm](714)


class Meter:
    """Physical action, computation and fee accounting outside the controller."""
    def __init__(self):
        self.budgets = [deque(maxlen=32) for _ in range(3)]
        self.peaks = [0, 0, 0]
        self.started = 0

    def step(self, a, w):
        o, d, rates, ready = w.public, w.gaps, w.rates, a.provisional
        old = a.queries215
        k = a.decide(o, d)
        z = a.last
        cross = int(isinstance(a, Individual218) and a._view["started"])
        self.started += cross
        used = (int(k == 6), a.queries215-old, cross)
        for i, v in enumerate(used):
            self.budgets[i].append(v)
            self.peaks[i] = max(self.peaks[i], sum(self.budgets[i]))
            require(v in (0, 1) and self.peaks[i] <= (2, 10, 4)[i], "rolling budget")
        require(z["expanded"] <= 6 and z["valued"] <= 7 and z["calls"] <= 1 and
                len(a.refs) <= 4 and not a.scanned and (o.ready or k not in (4, 5)), "work")
        if o.ready and o.meter is not None:
            require(k == o.meter+4, "meter")
        elif o.ready and ready and ready[0] == o.site:
            require(k == 5-ready[1] and z["kind"] == "trial", "trial")
        if isinstance(a, Rival218):
            require(not a.queries215 and not cross, "unexpected evidence")
        if isinstance(a, Rival219):
            require(not a.queries, "forbidden meter")
        r = w.step(k, z["tokens"])
        loss, severe = check_cost(o, d, rates, k, z["tokens"], r)
        a.receive(r)
        return k, loss, severe, bool(any(r.intake))


def evaluate(seed, scene, stream, arm, steps=TEST_STEPS):
    a, w, ledger = build(arm, stream), World217(seed, scene), Meter()
    run = peak = loss = severe = hits = 0
    actions = bytearray()
    meter_ticks = []
    for i in range(steps):
        k, gap, high, success = ledger.step(a, w)
        actions.append(k)
        if k == 6:
            meter_ticks.append(i+1)
        loss += gap
        severe += high
        run = run+1 if high else 0
        peak = max(peak, run)
        hits += success
    require(a.encoded == a.models.n and a.t == w.t == steps and
            a.queries == len(meter_ticks), "consistency")
    data = dict(gap=loss/steps, severe=severe/steps, longest=peak, service=hits/steps,
                calls=a.calls, tokens=a.tokens, paid=a.queries, reads=a.queries215,
                cross=ledger.started, budget=ledger.peaks, actions=sha256(actions).hexdigest())
    if arm == "rival218":
        data["ticks"] = meter_ticks
    return data


def forks(seed, scene, factual, steps=TEST_STEPS):
    """Replay old policy. Clone the full pre-choice state at paid measurement ticks."""
    w, a, ledger = World217(seed, scene), DisableOne(714), Meter()
    times = set(factual["ticks"])
    real, alternative, factual_sum = [], {}, 0.
    for t in range(1, steps+1):
        if t in times and t+HORIZON-1 <= steps:
            x = deepcopy(a, {id(a.port.bank): a.port.bank})
            u, meter = deepcopy(w), deepcopy(ledger)
            x.skip_once = True
            alt = [meter.step(x, u)]
            x.skip_once = False
            alt.extend(meter.step(x, u) for _ in range(HORIZON-1))
            require(alt[0][0] in (4, 5), "alternative is not a key")
            alternative[t] = alt
        event = ledger.step(a, w)
        require((event[0] == 6) == (t in times), "paid flag mismatch")
        real.append(event)
        factual_sum += event[1]
    require(sha256(bytes(x[0] for x in real)).hexdigest() == factual["actions"]
            and factual_sum/steps == factual["gap"], "factual mismatch")
    rows = []
    for t, immediate in alternative.items():
        buy = real[t-1:t+HORIZON-1]
        require(buy[1][0] in (4, 5), "unexecuted meter")
        def benefit(k):
            return fmean(buy[i][1]-immediate[i][1] for i in range(k))
        rows.append(dict(t=t, key_changed=buy[1][0] != immediate[0][0],
                         command_changed=buy[1][0] != immediate[1][0],
                         service_buy=any(x[3] for x in buy[:2]),
                         service_press=any(x[3] for x in immediate[:2]),
                         gap2=benefit(2), gap12=benefit(HORIZON)))
    return rows


ARMS = ("rival219", "rival218", "direct_only", "adaptive218")
METRICS = ("gap", "severe", "longest")


def draws():
    rng = Random(RANDOM_SEED)
    return [rng.choices(range(len(VALID)), k=len(VALID)) for _ in range(DRAWS)]


def interval(sums, weights, indexes, comparisons):
    def stat(sample):
        n = sum(weights[i] for i in sample)
        require(n > 0, "no eligible observation")
        return fsum(sums[i] for i in sample)/n
    dist = sorted(stat(ix) for ix in indexes)
    lower = DRAWS//(40*comparisons)
    return dict(mean=stat(range(len(VALID))), ci=[dist[lower], dist[-1-lower]])


def summaries(rows):
    require([(r["seed"], r["scene"]) for r in rows] == list(product(VALID, SCENES)),
            "population")
    by_seed = {seed: [r for r in rows if r["seed"] == seed] for seed in VALID}
    table, paired = {}, {}
    indexes = draws()
    for arm in ARMS:
        items = [r[arm] for r in rows]
        table[arm] = {k: fmean(a[k] for a in items)
                      for k in (*METRICS, "service", "calls", "tokens", "paid", "reads", "cross")}
        table[arm]["max_budget"] = [max(a["budget"][i] for a in items) for i in range(3)]
        if arm != "rival219":
            paired[arm] = {}
            for k in METRICS:
                diffs = [fmean(x["rival219"][k]-x[arm][k] for x in batch)
                         for batch in by_seed.values()]
                paired[arm][k] = interval(diffs, [1]*len(VALID), indexes,
                                           len(METRICS)*(len(ARMS)-1))
    records = [[x for r in batch for x in r["forks"]] for batch in by_seed.values()]
    flat = [x for group in records for x in group]
    fn = dict(complete=len(flat), censored=sum(r["rival218"]["paid"] for r in rows)-len(flat))
    for field in ("command_changed", "key_changed", "service_buy", "service_press"):
        fn[field] = sum(row[field] for row in flat)
    for k in ("gap2", "gap12"):
        fn[k] = interval([fsum(x[k] for x in batch) for batch in records],
                         [len(batch) for batch in records], indexes, 2)
        fn[k]["purchase_better"] = sum(x[k] < 0 for x in flat)
        fn[k]["purchase_worse"] = sum(x[k] > 0 for x in flat)
    return dict(means=table, rival_minus_other=paired, purchase_minus_press=fn)


def design():
    return dict(development_seeds=list(DEVELOP), development_steps=DEV_STEPS,
                development_rule="min gap + .15 * severe",
                option_fields=["local_weight", "pause", "urgent", "reuse"],
                validation_seeds=list(VALID), validation_steps=TEST_STEPS, scenes=list(SCENES),
                policies=list(ARMS), paired_seed_bootstrap=DRAWS, control_stream=RANDOM_SEED,
                family_sizes=[9, 2], cluster="world seed, including all scenes and fork times",
                comparison_levels=["rival219 - comparator", "purchase - skip purchase"],
                dev_actions=len(OPTIONS)*len(DEVELOP)*len(SCENES)*DEV_STEPS,
                valid_actions=len(ARMS)*len(VALID)*len(SCENES)*TEST_STEPS)


def selection(dev):
    require([x["option"] for x in dev] == [list(p) for p in OPTIONS] and
            all(score(x) == x["objective"] for x in dev), "development table")
    choose = min(dev, key=score)["option"]
    require(choose == [Rival219.LOCAL_WEIGHT, Rival219.PAUSE, 1., Rival219.REUSE],
            "frozen weights differ from development", choose)
    return choose


def verify(report):
    require(report["design"] == design() and not set(DEVELOP).intersection(VALID),
            "wrong study")
    require(selection(report["development"]) == report["chosen"], "selection")
    stream = Random(RANDOM_SEED)
    for r in report["rows"]:
        require(r["stream"] == stream.getrandbits(64), "stream")
        for arm in ARMS:
            a = r[arm]
            require(0 <= a["gap"] <= 1 and 0 <= a["severe"] <= 1 and
                    0 <= a["longest"] <= a["severe"]*TEST_STEPS and
                    len(a["actions"]) == 64 and
                    all(0 <= x <= y for x, y in zip(a["budget"], (2, 10, 4), strict=True)),
                    "invalid trial")
            if arm != "adaptive218":
                require(a["cross"] == a["reads"] == 0 and a["budget"][1:] == [0, 0],
                        "unwanted query")
            if arm in ("direct_only", "rival219"):
                require(a["paid"] == a["budget"][0] == 0, "unwanted meter")
        ticks = r["rival218"]["ticks"]
        require(len(ticks) == r["rival218"]["paid"] and ticks == sorted(set(ticks))
                and all(1 <= t <= TEST_STEPS for t in ticks), "event count")
        require([f["t"] for f in r["forks"]] == [t for t in ticks if t+HORIZON-1 <= TEST_STEPS],
                "fork coverage")
    require(summaries(report["rows"]) == report["summary"], "summary mismatch")
    require(report["two_tick"] == example(), "example mismatch")


def example():
    return {str(h): two_ticks(F(h), F(7, 10), F(1)) for h in (0, 1)}


def study(dev):
    choose = selection(dev)
    rows = []
    stream = Random(RANDOM_SEED)
    for seed, scene in product(VALID, SCENES):
        coin = stream.getrandbits(64)
        trial = {name: evaluate(seed, scene, coin, name) for name in ARMS}
        cf = forks(seed, scene, trial["rival218"])
        rows.append(dict(seed=seed, scene=scene, stream=coin, **trial, forks=cf))
        if scene == SCENES[-1]:
            print("reviewed", seed, file=sys.stderr, flush=True)
    report = dict(design=design(), development=dev, chosen=choose, rows=rows,
                  summary=summaries(rows), two_tick=example())
    verify(report)
    return report


class TestRival219(unittest.TestCase):
    def test_exact_enumeration(self):
        grid = [F(i, 4) for i in range(5)]
        for h, q, m in product(grid, repeat=3):
            two_ticks(h, q, m)
        self.assertEqual(example(), {"0": -.0268, "1": .02941})

    def test_equal_information_and_equal_key_change_can_reverse_gain(self):
        """Independent analytic extension. No trajectory, tuning or world labels."""
        # Fee and service are charged to different needs. An unavailable first
        # service always produces the same empty observation, independent of K.
        q = F(7, 10)
        fee, meter, supply, first = F(3, 1000), F(9, 1000), F(2, 5), F(1, 5)
        pairs = []
        for second in (F(1, 100), F(35, 100)):
            difference = change = F(0)
            # K=0 is the first choice of the immediate policy. Both worlds
            # return a perfect readout to the purchaser at tick one.
            for key, weight in ((0, q), (1, 1-q)):
                buy1 = first + meter + second
                buy2 = first + meter + fee + max(F(0), second-supply)
                now1 = first + fee + second
                now2 = first + 2*fee + max(F(0), second-supply*(key == 1))
                change += weight*(key != 1)
                difference += weight*((buy1+buy2)-(now1+now2))/10
            self.assertEqual(change, q)
            self.assertEqual(difference, (F(12,1000)-q*min(supply, second))/10)
            pairs.append(difference)
        self.assertEqual(pairs, [F(5, 10000), F(-233, 10000)])
        self.assertAlmostEqual(-q*log2(q)-(1-q)*log2(1-q), .8812908992306927)

    def test_work_limits_and_rejection(self):
        for bad in (dict(cap=7), dict(budget=3), dict(window=33)):
            with self.assertRaises(ValueError):
                Rival219(**bad)
        a = Rival219(actor="review", epoch=3)
        w = World217(2194298, "patch")
        called = []
        for _ in range(240):
            o, d = w.public, w.gaps
            k = a.decide(o, d, lookup=lambda *args: called.append(args))
            state = a.t, a.calls, a.tokens, a.reg.closed, a.queries, a.pending
            self.assertEqual(a.decide(o, d), k)
            self.assertEqual(len(a.perspectives()["six"]), 6)
            r = w.step(k, a.last["tokens"])
            with self.assertRaises(ValueError):
                a.receive(replace(r, serial=r.serial+1))
            self.assertEqual(state, (a.t, a.calls, a.tokens, a.reg.closed, a.queries, a.pending))
            a.receive(r)
            with self.assertRaises(ValueError):
                a.receive(r)
            if a.last["kind"] == "trial" and not any(r.intake):
                self.assertEqual(a.hold[r.site], a.t+a.PAUSE)
        self.assertEqual(called, [])
        self.assertEqual(a.queries, 0)
        self.assertEqual(a.queries215, 0)
        self.assertEqual(a.reg.score_count, 0)
        a.enter()
        self.assertEqual((a.epoch, a.hold, a.reg.closed), (4, {}, 0))

    def test_no_fictitious_evidence(self):
        a, w = Rival219(), World217(2194297, "switch")
        a.freeze()
        live = Meter()
        for _ in range(70):
            live.step(a, w)
        self.assertEqual((a.reg.closed, a.models.n, a.queries), (0, 0, 0))

    def test_competitor_matches_development_candidate(self):
        for scene in SCENES:
            w = World217(2194294, scene)
            selected = candidate((1.75, 12, 1., True))
            deployed = Rival219(714)
            for _ in range(150):
                k = deployed.decide(w.public, w.gaps)
                self.assertEqual(k, selected.decide(w.public, w.gaps))
                self.assertEqual(deployed.last, selected.last)
                receipt = w.step(k, deployed.last["tokens"])
                deployed.receive(receipt)
                selected.receive(receipt)
                self.assertEqual(deployed.hold, selected.hold)

    def test_choice_intervention(self):
        count = 0
        for scene in SCENES:
            row = evaluate(2194296, scene, 2194299, "rival218", 512)
            count += len(forks(2194296, scene, row, 512))
            if count:
                break
        self.assertGreater(count, 0)
        for name in ARMS:
            evaluate(2194295, "outage", 2194299, name, 96)


if __name__ == "__main__":
    if sys.argv[1:] == ["--study"]:
        print(json.dumps(study(development()), sort_keys=True, allow_nan=False,
                         separators=(",", ":")))
    elif sys.argv[1:] == ["--check"]:
        packet = json.loads(Path(__file__).with_name("rival_check219.json").read_text())
        verify(packet)
        # Exploratory description only. Group membership is post-intervention.
        changed = [x["gap12"] for r in packet["rows"] for x in r["forks"]
                   if x["key_changed"]]
        print("Rival219 trial summaries verified. Changed first key", len(changed),
              "purchase worse at 12 ticks", sum(y > 0 for y in changed),
              "better", sum(y < 0 for y in changed))
    else:
        unittest.main()
