"""The supplemental path check uses synthetic ledgers only in these tests."""
from collections import Counter
from fractions import Fraction
from random import Random
from types import SimpleNamespace
import unittest

from audit225_check import contrast
import audit225_path as path


class AdditionalAudit(unittest.TestCase):
    def test_reweighting_is_integer_paired_resampling(self):
        gen = Random(32589997)
        ordered = [bytes(gen.randrange(64) for _ in range(64)) for _ in range(901)]
        weights = path.weights()
        freq = [next(weights) for _ in ordered]
        self.assertEqual([list(b) for b in freq],
                         [[row[i] for i in range(64)] for row in map(Counter, ordered)])
        for scores, divisor, family in (([j-22 for j in range(64)], 400, 22),
                                        ([.01*j-1.6 for j in range(64)], 4700, 24)):
            mean, lo, hi = path.independent_interval(scores, divisor, family, freq)
            target = contrast(scores, divisor, ordered, family)
            for a, b in zip((mean, lo, hi), (target["mean"], *target["interval"]), strict=True):
                self.assertAlmostEqual(float(a), b, places=13)
        self.assertEqual(path.interpolation([-4, 1, 22], Fraction(1,8)), Fraction(-11,4))

    def fixture(self, hold, control, *, t=0, high=False):
        law = ((0, 2, 4) + (1,)*17, 1<<2, 5)
        plant = SimpleNamespace(schedules={"actual": [law]*2144},
                                draw=[((0.,)*5,0,0,0.,0)]*2144,
                                graph=[[0,0,0]])
        state = (0,(.75 if high else .35,)*5,(0,1025)+(0,)*18,0)
        book = {1: (2, 989), 2: (1, 980)}
        other = [(0,0,0,0,0,0)]*1120
        full = other.copy()
        full[t] = hold
        other[t] = control
        return plant, state, book, full, other

    def test_isolation_classified_without_outcome_or_availability_filter(self):
        empty = (0,0,0,0,0,0)
        for mask, group in ((0,"never"), (2,"correct"), (4,"expired"), (6,"mixed")):
            item = self.fixture((int(bool(mask)),mask,0,mask,mask,0), empty)
            report = path.first_exclusion(*item, "nohold225")
            self.assertEqual(report["group"], group)
            self.assertEqual(report["changed"], bool(mask))
            if mask == 6:
                self.assertTrue(report["affected"][0]["cooling"])
                self.assertTrue(report["affected"][1]["blocked"])
                self.assertEqual(report["future"]["48"]["excess"], 0)
        blocks = self.fixture((0,2,0,2,0,2), (0,2,0,0,0,2), high=True)
        self.assertEqual(path.first_exclusion(*blocks, "release225")["group"], "covered")

    def test_censoring_and_pretreatment_falsifications(self):
        empty = (0,0,0,0,0,0)
        item = self.fixture((0,2,0,2,2,0), empty, t=1100)
        report = path.first_exclusion(*item, "nohold225")
        self.assertEqual(report["tick"], 2125)
        self.assertEqual(set(report["future"]), {"12"})
        with self.assertRaises(AssertionError):
            path.first_exclusion(*item, "release225")
        item[3][1099] = (0,0,1,0,0,0)
        with self.assertRaises(AssertionError):
            path.first_exclusion(*item, "nohold225")
        contaminated = self.fixture((0,2,0,2,2,0), (0,4,0,0,0,4))
        with self.assertRaises(AssertionError):
            path.first_exclusion(*contaminated, "nohold225")

    def test_examples_prefer_largest_harm_or_largest_gain_then_lowest_id(self):
        rows = []
        for seed, surplus, chosen in ((8,2,True), (5,2,True), (2,-3,True), (1,4,False)):
            for category in ("correct", "expired"):
                rows.append(dict(seed=seed, group=category, changed=chosen,
                                 affected=[], future={"48": dict(excess=surplus)}))
        result = path.grouped(rows)
        self.assertEqual(result["examples"]["correct"]["seed"], 5)
        self.assertEqual(result["examples"]["expired"]["seed"], 2)
        self.assertEqual(result["groups"]["mixed"]["48"]["n"], 0)
        self.assertIsNone(result["groups"]["correct"]["12"]["delta"])
