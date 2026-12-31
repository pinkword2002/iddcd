"""The independent audit can be tested without importing the new candidate."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch
import unittest

import audit224 as run
import audit224_check as check


class Audit224(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = run.DEV.start
        cls.calendar = check.calendar(cls.seed)
        frozen = run.Individual223(714, stream=run.stream(cls.seed))
        with patch.object(run, "create", return_value=frozen):
            cls.example = run.trial(cls.seed, "full")

    def test_supply_and_calendar(self):
        for seed in run.DEV:
            w = run.Habitat212(seed, "pristine")
            train, suffix, target = run.schedule(seed, w.law.copy())
            independent = check.calendar(seed)
            self.assertEqual(independent.target, target)
            for name, intervals in dict(prefix=train, **suffix).items():
                value = b"".join(run.fingerprint(law, shock)*n for n, law, shock in intervals)
                self.assertEqual(sha256(value).hexdigest(), independent.signature[name])

    def test_reconstruction(self):
        prefix = check.validate_row(self.calendar, self.example)
        self.assertEqual(len(prefix), 1024)
        self.assertTrue(self.example["selected"])
        for scene in run.SCENES:
            args = self.seed, self.example["forks"], scene, self.example["selected"]
            first = run.diagnostic(*args)
            second = check.diagnose(self.seed, args[-1], args[1], scene, Counter())
            self.assertEqual(first, second)
            self.assertTrue(first["receipts"])

    def test_physical_failure(self):
        for field in ("meter", "bill", "actions", "ledger", "calendar", "stats", "first"):
            row = deepcopy(self.example)
            item = row["forks"]["mute"]["scenes"]["hold"]
            if field == "meter":
                item[field]["external_votes"] = 10
            if field == "bill":
                item[field]["tokens"] += 1
            if field == "actions":
                item[field][1] ^= 1
            if field in ("ledger", "calendar"):
                item[field] = "case"
            if field == "stats":
                item[field]["S"] += .1
            if field == "first":
                row["forks"]["mute"]["first"] = 1
            with self.assertRaises(AssertionError):
                check.validate_row(self.calendar, row)

    def test_selection_forecast_or_rights_failure(self):
        for field in ("selection", "margin", "live", "votes", "gain", "samples", "flag"):
            edit = deepcopy(self.example)
            card = edit["cards"][0]
            record = edit["forks"]
            if field == "selection":
                edit["selected"].pop()
            if field == "margin":
                card["margin"] += .01
            if field == "live":
                card["live"] = not card["live"]
            if field == "votes":
                record["restrict"]["scenes"]["flip"]["ballots"].append([1200, 1])
            if field == "gain":
                record["full"]["scenes"]["hold"]["forecasts"][0][1] += 1
            if field == "samples":
                card["samples"] += 10
            if field == "flag":
                edit["cards"][0]["tests"] = [[(0, 200, 1)]]
            with self.assertRaises(AssertionError):
                check.validate_row(self.calendar, edit)

    def test_selection_boundary(self):
        row = dict(live=True, margin=.11, samples=6, sites=2)
        invalid = [dict(row, **{k: v}) for k, v in
                   (("margin", .10), ("samples", 5), ("sites", 1), ("live", False))]
        self.assertEqual(run.strong(invalid + [row]), [row])

    def test_intervals_and_sign(self):
        for positive, negative in ((0, 0), (5, 0), (0, 5), (48, 48), (41, 54), (1, 8)):
            self.assertAlmostEqual(run.sign_test([1]*positive + [-1]*negative + [0]*3),
                                   check.two_sided(positive, negative), places=14)
        self.assertEqual(run.sign_test([0, 1, 1, 1, 1, 1]), .0625)
        self.assertFalse(run.effect([0, 0], [bytes((0, 1))]*20, 3, scale=1216)["passed"])
        panel = self.example["forks"] | {"previous": self.example["forks"]["full"]}
        items = list(check.vectors([panel]))
        self.assertEqual(len(items), 29)
        self.assertEqual({k: sum(1 for x in items if x[0] == k) for k in check.FAMILIES},
                         check.FAMILIES)

    def test_disjoint(self):
        seeds = list(run.DEV) + list(run.SEEDS)
        self.assertEqual(len(seeds), len({run.stream(k) for k in seeds}))
        self.assertEqual(len(run.SEEDS)*(2*1024 + 2*4*1216), 1_130_496)
        with self.assertRaises(AssertionError):
            run.stream(42499001)


if __name__ == "__main__":
    unittest.main()
