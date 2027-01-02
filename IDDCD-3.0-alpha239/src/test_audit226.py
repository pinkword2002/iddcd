"""Small, deterministic challenge tests. Never run a formal subject here."""
from collections import Counter
from random import Random
import unittest
from unittest.mock import patch

import audit226 as runner
import audit226_check as check
from audit221 import fingerprint
from rival222 import Teacher222


class Restoration(unittest.TestCase):
    def test_prespecified_budget_and_disjoint_worlds(self):
        self.assertEqual(runner.PLAN, runner.digest(runner.HERE / "audit226_plan.md"))
        self.assertEqual(runner.PHYSICAL, check.PHYSICAL)
        self.assertFalse(set(runner.DEV) & set(runner.TEST))
        self.assertEqual(tuple(runner.TEST), check.SEEDS)
        self.assertEqual((runner.ARMS, runner.FUTURES), (check.PARENTS, check.KINDS))
        self.assertEqual(len({runner.key_for(s) for s in runner.DEV}), 8)
        with self.assertRaises(AssertionError):
            runner.key_for(32679000)

    def test_independent_calendars(self):
        for seed in runner.DEV[:3]:
            world = runner.Habitat212(seed, "pristine")
            warm, rounds = runner.design(seed, world.law.copy())
            plant, pre, epochs = check.calendar(seed)

            def compare(plan, ticks):
                actual = check.sha256(b"".join(fingerprint(law, shock)*n
                                               for n, law, shock in plan)).hexdigest()
                self.assertEqual(actual, check.itinerary(ticks))

            compare(warm, pre)
            self.assertEqual(Counter(k for _, _, k in rounds), {"quick16": 5, "long16": 5})
            for (stop, futures, keep), (outage, plans, branch) in zip(rounds, epochs, strict=True):
                compare([stop], outage)
                self.assertEqual(keep, branch)
                self.assertEqual(set(futures), set(check.KINDS))
                for kind, plan in futures.items():
                    compare(plan, plans[kind])
                    self.assertEqual(plans[kind][:8], plans["quick16"][:8])
                self.assertEqual(plans["relapse"][:19], plans["quick16"][:19])
                self.assertNotEqual(plans["relapse"][19], plans["quick16"][19])
                self.assertEqual(plans["relapse"][59:], plans["quick16"][59:])
                for name in ("long16", "relapse"):
                    self.assertEqual(sum(x[0] != plant.origin for x in plans[name]), 48)
                for name in ("other8", "mixed8"):
                    self.assertEqual(sum(x[0] != plant.origin for x in plans[name]), 53)

    def test_personal_timer_including_repeated_contradictions(self):
        rng = Random("audit226/timer")
        book, original, raw = check.Book(), Teacher222(), {}
        for t in range(1, 3001):
            site = rng.randrange(20)
            val = rng.randrange(5) if rng.random() < .29 else -1
            if val >= 0:
                original.observe(t, site, book.role.get(site), val)
                raw[site] = (val, 0., t-1, 0.)
            book.intake(t, site, val)
            lens = rng.randrange(1 << 20)
            wanted = sum(1 << k for k in original.mask(t, raw)) & ~lens
            self.assertEqual(book.timer(t, lens), wanted)

    def test_version_and_rights_corruption(self):
        book = check.Book()
        book.intake(1001, 0, 2)
        row = (1, 0, 0, 0, 0, 0, 1, 1, 0, 1, 31)
        book.check(1024, check.MAIN, row)
        for index, change in ((1, 1), (2, 1), (6, 0), (8, 1), (9, 0), (10, 8), (10, 15)):
            altered = list(row)
            altered[index] = change
            with self.assertRaises(AssertionError):
                book.check(1024, check.MAIN, altered)
        with self.assertRaises(AssertionError):
            book.check(1024, check.CLOSED, row)
        book.intake(1024, 0, 2)
        with self.assertRaises(AssertionError):
            book.check(1024, check.MAIN, row)

    def test_identical_histories_until_distinguishing_receipt(self):
        wire = (4, 2, 0, 2, 2, 0, 3, 1, 0, 3, 31)
        common = check.Moment(wire, 0, 0, 0)
        left = [common]*94
        right = [common]*94
        left[19] = check.Moment(wire, 0, 0, 1)
        right[19] = check.Moment(wire, 0, 1, 2)
        a = [((0,), 0, 5)]*94
        b = a[:19] + [((1,), 0, 5)]*40 + a[59:]
        self.assertEqual(check.first(left, right, (a, b)), 20)
        self.assertEqual(check.first(left, left, (a, a)), 0)
        ambiguous = check.dilemma(left, right, 20)
        self.assertEqual(ambiguous["records"], 2)
        self.assertEqual(ambiguous["held"], 1)
        self.assertEqual(ambiguous["opened"], 1)
        self.assertEqual(ambiguous["wrongOpenShort"], 1)
        self.assertEqual(ambiguous["wrongHideShort"], 1)
        right[19] = check.Moment((5, *wire[1:]), 0, 1, 2)
        with self.assertRaises(AssertionError):
            check.first(left, right, (a, b))
        with self.assertRaises(AssertionError):
            check.dilemma(left, right, 20)

    def test_vote_can_block_a_release(self):
        def result(code, hold, released):
            return check.Moment((code, 1, 0, hold, 0, 1, 1, released, 1, 0, 0), 0, 0, 0)
        common = result(1, 1, 0)
        left = [common, result(1, 0, 1)] + [common]*92
        right = [common]*94
        onset = check.onset(left, right)
        self.assertEqual((onset["hold"], onset["mask"], onset["command"]), (2, 0, 0))
        self.assertEqual(onset["opened"], 0)
        left[0] = result(3, 1, 0)
        with self.assertRaises(AssertionError):
            check.onset(left, right)

    def test_resampling_is_paired_at_world_level(self):
        values = [0, 0, 4, 4]
        observed = check.estimate(values, 400, [bytes([1]*4)]*5, 12, .005)
        self.assertEqual(observed["mean"], .005)
        self.assertTrue(observed["worse"] and observed["passed"])
        self.assertFalse(observed["excessive"])
        self.assertEqual(list(check.weights(4, 2)), list(check.weights(4, 2)))
        self.assertTrue(all(sum(q) == 4 for q in check.weights(4, 20)))

    def test_full_families_from_synthetic_zero_data(self):
        ids = tuple(range(96))
        blank = {k: 0 for k in check.UNITS}
        scores = {rule: {name: dict(blank, windows=10) for name in check.KINDS}
                  for pair in check.ARMS.values() for rule in pair}
        rows = [dict(seed=seed, scores=scores, ambiguity={}, worst={k: dict(seed=seed)
                for k in check.KINDS}) for seed in ids]
        with patch.object(check, "SEEDS", ids):
            result = check.summarize(rows, list(check.weights(96, 5)))
        self.assertEqual({k: len(v) for k, v in result["tests"].items()}, check.FAMILIES)
        self.assertEqual(result["passed"], 36)
        self.assertEqual(result["worst"]["relapse"]["seed"], 0)
        for group in result["tests"].values():
            self.assertTrue(all(not m["improved"] and not m["worse"] for m in group.values()))
