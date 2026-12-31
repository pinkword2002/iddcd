"""Unit and trajectory tests. Development environments only, 2180740–2180789."""
from base64 import b64decode
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch
import zlib

import bridge218 as b
from mind217 import Individual217


class EarlyGate(Individual217):
    """Independent oracle. Close the gate before bidding, not at assignment."""
    last_invitation = -100

    def _redirect217(self, *args):
        if self.t + 1 - self.last_invitation < 6:
            # In this method the 217 passive switch follows commitments but
            # forbids new bids. Restore the original policy before memory access.
            self.arm = "passive217"
            try:
                return super()._redirect217(*args)
            finally:
                self.arm = b.OLD
        result = super()._redirect217(*args)
        if self._view["offer"]:
            self.last_invitation = self.t + 1
        return result


class GateTests(TestCase):
    def test_sources(self):
        b.check_lock()

    def offer(self, a, tick, choice=False, kind="cross"):
        a._view, a.t, a._forced217 = {"offer": None}, tick-1, choice
        return a._assign([.2]*5, (kind, "local", False), .25)

    def test_accepted_and_declined_close_five_ticks_without_coin(self):
        for choice in (True, False):
            a = b.Bridge217(2180740)
            self.assertEqual(self.offer(a, 20, choice), choice)
            rng = a.benefit.coins.getstate()
            for i in range(21, 26):
                with self.assertRaises(b._Suppressed):
                    self.offer(a, i)
                self.assertIsNone(a._view["offer"])
                self.assertEqual(a.suppressed_at, i)
                self.assertEqual(a.benefit.coins.getstate(), rng)
                self.assertEqual(a.benefit.offered, 1)
                self.assertEqual(len(a.benefit.cross_ticks), int(choice))
            self.assertTrue(self.offer(a, 26, True))
            self.assertEqual(a.until, 31)

    def test_recall_at_suppression_does_not_extend_lock(self):
        a = b.Bridge217(2180741)
        self.offer(a, 3)
        with self.assertRaises(b._Suppressed):
            self.offer(a, 5)
        self.assertTrue(self.offer(a, 5, True, "recall"))
        self.assertEqual(a.until, 8)
        self.assertEqual(a.benefit.starts, dict(cross=0, recall=1))
        self.assertTrue(self.offer(a, 9, True))

    def test_no_block_no_drift(self):
        seed = 2180742
        x = b.trajectory(seed, "clean", seed, 132)
        self.assertEqual(x["stats"]["blocked"], 0)
        self.assertEqual(x["result"], b.bench.trajectory(seed, "clean", b.OLD, seed, 132))

    def test_errors_not_swallowed(self):
        a = b.Bridge217(2180741)
        with patch.object(Individual217, "_redirect217", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                a._redirect217()


class LedgerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job = (2180743, "switch", 2180743)
        cls.row = b.trajectory(*cls.job, 1024)
        cls.stats = cls.row["stats"]
        cls.raw = zlib.decompress(b64decode(cls.row["trace"]))

    def test_independent_oracle(self):
        k, scene, stream = self.job
        oracle = EarlyGate(714, b.OLD, stream=stream)
        with patch.object(b.bench, "make", lambda *args: oracle):
            ref = b.bench.trajectory(k, scene, b.OLD, stream, 1024)
        self.assertEqual(ref, self.row["result"])
        self.assertGreater(ref["verified"], 0)
        self.assertGreater(ref["progress"]["credited"], 0)

    def test_retains_real_recall_and_refusals(self):
        self.assertGreater(self.stats["after_yes"], 0)
        self.assertGreater(self.stats["after_no"], 0)
        self.assertGreater(self.stats["recall_same"], 0)
        self.assertEqual(self.stats["blocked"], self.stats["after_yes"] + self.stats["after_no"])
        self.assertEqual(sum(self.stats[k] for k in ("next_6", "next_7_11", "next_12_plus")),
                         self.row["result"]["progress"]["offered"]["cross"]-1)
        b.check_row(self.row, self.job, 1024)

    def test_stream_mismatch(self):
        with self.assertRaises(AssertionError):
            b.check_row(self.row, (*self.job[:2], 2180744), 1024)

    def test_high_and_suppression_tamper(self):
        for flag in (64, 128):
            with self.assertRaises(AssertionError):
                b.inspect_trace(bytes([self.raw[0]^flag])+self.raw[1:], self.row["result"])

    def test_unmatched_credit_and_count(self):
        row = deepcopy(self.row)
        row["stats"]["blocked"] += 1
        with self.assertRaises(AssertionError):
            b.check_row(row, self.job, 1024)
        row = deepcopy(self.row)
        row["result"]["progress"]["credited"] += 1
        with self.assertRaises(AssertionError):
            b.check_row(row, self.job, 1024)

    def test_short_trace(self):
        with self.assertRaises(AssertionError):
            b.inspect_trace(self.raw[:-1], self.row["result"])


class PairedTests(TestCase):
    def test_whole_seeds_not_individual_scenes(self):
        # Opposite changes in pairs of scenes cancel exactly within each seed.
        rows = []
        for seed in range(4):
            for offset in (3, -3, 4, -4, 0):
                rows.append({arm:dict.fromkeys(b.FIELDS, v) for arm, v in
                             zip(b.ARMS, (10 + seed, 8 + seed + offset, 7 + seed))})
        result = b.paired(rows, 2000, 2180745, reps=1200)
        self.assertEqual(b.FAMILY, 24)
        for block, delta in zip(result.values(), (-2, -1, -3), strict=True):
            self.assertEqual(block["cross"]["ci"], [delta/2]*2)
            self.assertEqual(block["longest"]["mean"], delta)
            self.assertEqual(block["high"]["ci"], [delta/2000]*2)
            self.assertEqual(block["gap"]["direction"], "减少")

    def test_zero_not_improvement(self):
        rows = [{arm:dict.fromkeys(b.FIELDS, 5) for arm in b.ARMS}]*10
        r = b.paired(rows, 1000, 2180746, reps=1200)
        self.assertTrue(all(f["direction"] == "未定" for s in r.values() for f in s.values()))

    def test_incomplete_cluster(self):
        with self.assertRaises(AssertionError):
            b.paired([{}]*11, 1024, 2180747)


if __name__ == "__main__":
    main()
