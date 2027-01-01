"""Small, deterministic falsification checks; no held-out world is run here."""
import unittest
from types import SimpleNamespace as Box

import audit225 as testbed
import audit225_check as readback
from expiry225 import Quarantine225


class Challenge(unittest.TestCase):
    def test_reproducible_calendars(self):
        for seed in (32589000, 32589003):
            env = testbed.Habitat212(seed, "pristine")
            warm, trials = testbed.design(seed, env.law.copy())
            _, training, futures = readback.calendar(seed)

            def stream(plan):
                return testbed.sha256(b"".join(testbed.fingerprint(law, block)*k
                                               for k, law, block in plan)).hexdigest()
            self.assertEqual(stream(warm), readback.itinerary(training))
            for (stop, scenes, path), (_, shut, checks, continuation) in zip(
                    trials, futures, strict=True):
                self.assertEqual(stream([stop]), readback.itinerary(shut))
                self.assertEqual(path, continuation)
                for k in scenes:
                    self.assertEqual(stream(scenes[k]), readback.itinerary(checks[k]))
                self.assertEqual(checks["quick"][:8], checks["long"][:8])
                self.assertEqual(checks["quick"][8:], checks["flat"][8:])
                self.assertEqual(checks["long"][48:], checks["flat"][48:])
                self.assertEqual(checks["quick16"][:8], checks["long16"][:8])
                self.assertEqual(checks["quick16"][8:], checks["flat"][8:])

    def test_hidden_truth_must_change_receipt_first(self):
        old = Box(action=4, serial=1, site=9, expense=.123, after=9, intake=(0, 1))
        new = Box(action=4, serial=1, site=9, expense=.123, after=9, intake=(1, 0))
        left = ([(3, old)], [(5, 6, 7)])
        right = ([(3, new)], [(5, 6, 7)])
        self.assertEqual(testbed.distinguish(left, right), 1)
        self.assertEqual(testbed.distinguish(left, left), 0)
        with self.assertRaises(AssertionError):
            testbed.distinguish(left, ([(3, new)], [(5, 6, 1)]))
        with self.assertRaises(AssertionError):
            readback.first([(7, 0)]*94, [(9, 1)]*94)

    def test_mask_changes_only_the_role(self):
        s = testbed.SITES212[5]
        book = {s: (3, .4, 701, 1.2)}
        self.assertEqual(testbed.actual_mask(book, {s: (None, .4, 701, 1.2)}), 32)
        self.assertEqual(testbed.actual_mask(book, book), 0)
        for altered in ({}, {s: (None, .4, 700, 1.2)}, {s: (1, .4, 701, 1.2)}):
            with self.assertRaises(AssertionError):
                testbed.actual_mask(book, altered)

    def test_reverification_is_per_version(self):
        record = readback.Expiry()
        record.intake(1018, 1, 0)
        record.intake(1019, 2, 1)
        record.intake(1020, 3, 1)
        record.intake(1024, 1, 1)
        self.assertEqual(record.required(1024, 0, "adaptive225", True), 12)
        self.assertEqual(record.required(1024, 4, "adaptive225", True), 8)
        self.assertEqual(record.required(1024, 0, "release225", True), 0)
        self.assertEqual(record.required(1024, 0, "release225", False), 12)
        record.intake(1025, 2, 1)
        self.assertEqual(record.required(1025, 0, "adaptive225", True), 8)
        self.assertEqual(record.expire[3], (1024, 1031))
        record.intake(1031, 2, -1)
        self.assertEqual(record.required(1031, 0, "adaptive225", True), 0)
        with self.assertRaises(AssertionError):
            readback.selectiveness(record, 1031, 0, "adaptive225", True, 8, 8, 8, 0)

    def test_counter_ledger_with_repeated_exposure(self):
        q, watch = Quarantine225(), readback.Expiry()
        rng = testbed.Random("225/versions")
        book = {}
        for t in range(960, 3000):
            slot = rng.randrange(20)
            s = testbed.SITES212[slot]
            k = rng.randrange(5) if rng.random() < .28 else -1
            previous = book.get(s)
            event = None
            if k >= 0:
                book[s] = (k, .4, t-1, 1.)
                event = s, previous[0] if previous else None, k
            q.observe(t, book, event)
            watch.intake(t, slot, k)
            lens = rng.sample(list(book), min(3, len(book)))
            if t >= 1024:
                self.assertEqual(testbed.bits(q.held(t, book, lens)),
                                 watch.required(t, testbed.bits(lens), "adaptive225", True))

    def test_ablation_is_silent_before_the_first_realized_hold_difference(self):
        plain = (1, 0, 0, 0, 0, 0)
        hold = (1, 4, 0, 4, 4, 0)
        move = (3, 0, 0, 0, 0, 0)
        self.assertEqual(readback.onset([plain, hold, move], [plain]*3),
                         dict(hold=1026, mask=1026, command=1027, wire=1026))
        with self.assertRaises(AssertionError):
            readback.onset([move, hold], [plain]*2)

    def test_adverse_thresholds_use_whole_world_differences(self):
        same = [bytes([0, 1, 2, 3])]*20
        x = [0, 0, 20, 20]
        got = readback.contrast(x, 400, same, 16, .01)
        self.assertEqual(got["mean"], .025)
        self.assertTrue(got["excessive"])
        self.assertFalse(got["passed"])
        y = readback.contrast([0]*4, 1, same, 14)
        self.assertFalse(y["improved"] or y["worse"])
        self.assertEqual(readback.quantile([1, 3, 4], .25), 2)
