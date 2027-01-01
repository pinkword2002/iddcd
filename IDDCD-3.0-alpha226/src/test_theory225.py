"""Independent checks for Alpha 225's constructed examples."""
from fractions import Fraction as Q
from itertools import product
import json
import unittest

import theory225 as t


def lattice(k, total, h):
    """Expected duration by counting severe ticks on a uniform finite population."""
    result = []
    for valid, invalid in ((10, 10), (98, 2), (14, 14), (6, 70)):
        count = sum((i < valid)*k + (i < invalid)*(total-k) for i in range(h))
        result.append(Q(count, total))
    return result


def brute_stopping(cap, price):
    """Exhaustive optimization on ordered evidence strings, with integer masses."""
    def visit(weight_high, weight_low, left):
        gain = max(0, weight_high-weight_low)
        if not left:
            return gain
        cost = price*(weight_high+weight_low)/2
        yes = visit(weight_high*31, weight_low*29, left-1)
        no = visit(weight_high, weight_low*3, left-1)
        return max(gain, (yes+no)/32-cost)
    return visit(Q(1), Q(1), cap)


class FourBranches(unittest.TestCase):
    def test_opening(self):
        self.assertEqual([t.plan(a) for a in t.ARMS], list("BACD"))
        for v, r in product((0, 1), repeat=2):
            allowed = list("ABDC")
            if v:
                allowed.remove("A")
                allowed.remove("B")
            if not r:
                allowed = [s for s in allowed if s not in ("A", "D")]
            self.assertEqual(t.plan(f"{v}{r}"), allowed[0])

    def test_exact_durations_and_four_edges(self):
        for k in range(33):
            for h in (1, 2, 6, 10, 12, 14, 48, 70, 97, 98, 192):
                c = t.contrasts(Q(k, 32), h)
                b, a, f, d = lattice(k, 32, h)
                self.assertEqual(list(c["steps"].values()), [b, a, f, d])
                self.assertEqual(c["release_without_vote"], b-a)
                self.assertEqual(c["vote_with_release"], a-d)
                self.assertEqual(c["vote_under_freeze"], b-f)
                self.assertEqual(c["release_with_vote"], f-d)
                self.assertEqual(c["joint"], b-d)
                self.assertEqual(c["interaction"], c["vote_with_release"]-c["vote_under_freeze"])
                self.assertEqual(c["interaction"], c["release_with_vote"]-c["release_without_vote"])

    def test_horizon_and_thresholds(self):
        self.assertEqual([t.contrasts(Q(1, 8), h)["release_without_vote"] for h in (12, 48, 192)],
                         [Q(27, 4), Q(9, 4), -4])
        self.assertEqual(t.contrasts(Q(1, 12))["release_without_vote"], 0)
        self.assertEqual(t.contrasts(Q(7, 8))["release_with_vote"], 0)
        self.assertEqual(t.contrasts(Q(15, 16))["joint"], 0)
        for k in range(97):
            p = Q(k, 96)
            onset = t.contrasts(p)
            self.assertEqual(onset["release_without_vote"], 8-96*p)
            self.assertEqual(onset["joint"], 64*p-60)
            self.assertEqual(onset["interaction"], 160*p-64)

    def test_identifiability_and_negative_transfer(self):
        for arm in ("00", "10"):
            self.assertEqual(t.law(t.REGIMES[0], 192, arm), t.law(t.REGIMES[1], 192, arm))
        self.assertNotEqual(t.law(t.REGIMES[0], 192, "11"), t.law(t.REGIMES[1], 192, "11"))
        for p, delta in zip(t.REGIMES, (2, -2), strict=True):
            y = t.contrasts(p)
            self.assertGreater(y["interaction"], 0)
            self.assertGreater(y["joint_vs_best_single"], 0)
            self.assertEqual(y["joint"], delta)


class Measurement(unittest.TestCase):
    def test_metric_implementation(self):
        from rights223 import loss
        grid = (0, Q(1, 3), Q(749, 1000), Q(3, 4), 1)
        for gaps in product(grid, repeat=5):
            value, severe = t.one_step(gaps)
            self.assertAlmostEqual(float(value), loss(tuple(map(float, gaps))), places=14)
            self.assertEqual(severe, int(max(gaps) >= Q(3, 4)))
            low, high = t.bounds(value)
            self.assertLessEqual(low, severe)
            self.assertGreaterEqual(high, severe)

    def test_metric_conflict(self):
        data = t.metric_example()
        self.assertLess(data["brief"]["mean_loss"], data["below"]["mean_loss"])
        self.assertGreater(data["brief"]["severe"], data["below"]["severe"])

    def test_equal_budget_calibrated_forecasts(self):
        data = t.compute()["calibration"]
        for name, mse, gain in (("first", Q(3, 8), Q(7, 12)), ("second", Q(7, 6), Q(3, 4))):
            r = data[name]
            self.assertEqual(r["approval"], Q(1, 2))
            self.assertEqual(r["mse"], mse)
            self.assertEqual(r["gain"], gain)
            self.assertEqual(r["regret"], Q(3, 4)-gain)
            self.assertEqual(r["actual"], [3, 1, Q(1, 2), Q(-1, 2), -1, -3])
            for score in set(r["scores"]):
                block = [y for y, z in zip(r["actual"], r["scores"], strict=True) if z == score]
                self.assertEqual(sum(block), score*len(block))


class ProbeValue(unittest.TestCase):
    def test_independent_tree(self):
        for budget in (0, 1, 2, 5, 8, 12):
            for price in (Q(0), Q(1, 64), Q(1, 16), Q(1, 4)):
                value, policy = t.optimize(budget, price)
                self.assertEqual(value, brute_stopping(budget, price))
                self.assertEqual(t.apply_policy(policy, price)["net"], value)
                self.assertGreaterEqual(value, max(t.fixed(n, price) for n in range(budget+1)))

    def test_ordered_receipts(self):
        result = t.checking()
        price = Q(1, 64)
        self.assertEqual(result["best_fixed_count"], 9)
        for n in range(13):
            surplus = 0
            for bits in product((0, 1), repeat=n):
                hi = 31**sum(bits)
                lo = 29**sum(bits) * 3**(n-sum(bits))
                surplus += max(0, hi-lo)
            self.assertEqual(result["fixed_net"][n], Q(surplus, 32**n)-n*price)
        _, policy = t.optimize(12, price)
        for (n, k), act in policy.items():
            self.assertEqual(act, "hold" if n > k else ("allow" if n == 12 else "probe"))
        a = result["adaptive"]
        expected = sum(p**i for p in t.REGIMES for i in range(12))/2
        self.assertEqual(a["expected_probes"], expected)
        self.assertEqual(a["allow_by_type"], [p**12 for p in t.REGIMES])
        self.assertGreater(a["net"], max(result["fixed_net"]))

    def test_same_evidence_twice(self):
        report = t.checking()
        self.assertEqual(report["copied"]["net"], Q(-117, 1024))
        self.assertEqual(report["copied_deduplicated"]["net"], Q(3, 64))
        self.assertEqual(report["copied"]["gross"], report["copied_deduplicated"]["gross"])
        self.assertEqual(report["copied"]["expected_probes"], Q(181, 16))
        self.assertEqual(t.checking(0)["adaptive"]["net"], 0)

    def test_validation_and_exactness(self):
        with self.assertRaises(ValueError):
            t.forecast(((1, 2, 3), (2, 4, 5)))
        with self.assertRaises(ValueError):
            t.contrasts(2)
        with self.assertRaises(TypeError):
            t.optimize(3, 0.05)
        with self.assertRaises(ValueError):
            t.optimize(2, -1)
        with self.assertRaises(ValueError):
            t.law(0, 0, "00")
        with self.assertRaises(ValueError):
            t.plan("20")
        with self.assertRaises(ValueError):
            t.one_step((1, 1, 1))
        json.loads(t.serialized(), parse_float=lambda value: self.fail(f"unexpected float {value}"))


if __name__ == "__main__":
    unittest.main()
