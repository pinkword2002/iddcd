"""Regressions for the independent 218 falsification challenge."""
from copy import deepcopy
from dataclasses import replace
import json
from statistics import fmean
import unittest
from unittest.mock import patch

import audit218 as audit
from audit217 import check_fee, denial
from prev212 import Habitat212


class AuditDesign(unittest.TestCase):
    def setUp(self):
        self.seed = audit.SEEDS.start
        self.world = Habitat212(self.seed, "pristine")

    def test_fixed_sources_and_matched_marginals(self):
        audit.check_sources()
        for seed in audit.SEEDS:
            world = Habitat212(seed, "pristine")
            left, right = [audit.calendar(seed, case, world.law) for case in audit.CASES]
            self.assertEqual([x.blocked for x in left], [x.blocked for x in right])
            self.assertEqual(len(left), 1536)
            for line in (left, right):
                self.assertEqual(sum(k.gate for k in line), 24 * 14)
                self.assertFalse(any(x.gate or x.blocked for x in line[:192] + line[-192:]))
                for i in range(192, 1344, 48):
                    segment = line[i:i + 48]
                    outage = sum(k.blocked == audit.ALL for k in segment)
                    self.assertIn(outage, range(4, 7))
                    late = segment[outage].blocked
                    self.assertEqual([sum(world.law[s][0] == j for s in late)
                                      for j in range(5)], [2] * 5)
                    self.assertIn(sum(k.blocked == late for k in segment), range(10, 15))
                    expected = outage if line is left else 27
                    self.assertEqual([j for j,k in enumerate(segment) if k.gate],
                                     list(range(expected, expected + 14)))

    def test_same_clock_and_true_debit_for_denied_move(self):
        normal, closed = self.world, deepcopy(self.world)
        packet, gaps, rates = normal.public, normal.gaps, normal.rates
        a = audit.settle(normal, 1, 17, audit.Shock(frozenset(), False))
        b = audit.settle(closed, 1, 17, audit.Shock(frozenset(), True))
        self.assertEqual(normal.edges, closed.edges)
        self.assertNotEqual(a.site, a.after.site)
        self.assertEqual(b.site, b.after.site)
        self.assertEqual(normal.draw, closed.draw)
        self.assertEqual(a.gaps, b.gaps)
        self.assertEqual(a.expense, b.expense)
        check_fee(packet, gaps, rates, 1, 17, b, 1)
        with self.assertRaises(AssertionError):
            check_fee(packet, gaps, rates, 1, 17, replace(b, expense=(0.,)*5), 1)

    def test_same_public_packet_different_service(self):
        available, blocked = self.world, deepcopy(self.world)
        packet = blocked.public
        key = 4 + available.law[available.site][1]
        a = audit.settle(available, key, 0, audit.Shock(frozenset(), False))
        b = audit.settle(blocked, key, 0, audit.Shock(audit.ALL, False))
        self.assertTrue(packet.ready)
        self.assertTrue(any(a.intake))
        self.assertFalse(any(b.intake))
        self.assertEqual(a.expense, b.expense)
        self.assertEqual(available.draw, blocked.draw)

    def test_an_independent_copy_keeps_one_public_history(self):
        a = audit.make("adaptive217", self.seed)
        w = self.world
        book = audit.Ledger()
        plan = audit.calendar(self.seed, "adjacent", w.law)
        with audit.record_calls() as calls:
            for h in plan[:196]:
                book.tick(a, w, h, calls)
            twin, other, bill = audit.clone(a, w, book)
            b = bill.tick(twin, other, plan[196], calls)
            self.assertEqual((w.t, a.t, other.t, twin.t), (196, 196, 197, 197))
            self.assertEqual(book.tick(a, w, plan[196], calls), b)
            public, gaps = w.public, w.gaps
            with patch.object(Habitat212, "__getattribute__", denial):
                self.assertEqual(a.decide(public, gaps), twin.decide(public, gaps))

    def test_timing_endpoints_and_independent_thresholds(self):
        base = dict(seed=1, tick=2, chosen=True, deadline=2, cdf=(0., .75, .8, .9, .9, 1.),
                    off=dict(evidence=13, success=13), on=dict(evidence=3, success=5),
                    impossible=True, delta_D=.01)
        second = dict(base, tick=6, off=dict(evidence=2, success=13),
                      impossible=False, delta_D=.011)
        out = audit.summarize_forks([base, second])
        self.assertEqual((out["observed"], out["high_miss"], out["earlier_loss"],
                          out["harm"], out["missing"], out["off"]["12"]["success"]),
                         (.5, 1, 1, 1, 1, 0))
        self.assertEqual(out["Brier"], fmean((.75 ** 2, .25 ** 2)))
        self.assertIsNone(audit.summarize_forks([]).get("Brier"))


class AuditSaved(unittest.TestCase):
    @unittest.skipUnless((audit.HERE / "audit218.json").is_file(), "full run has not been saved yet")
    def test_saved_totals_do_not_pool_missing_blocks(self):
        saved = json.loads((audit.HERE / "audit218.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["plan"], audit.PREREG)
        self.assertEqual(len(saved["trajectories"]), 320)
        self.assertEqual(saved["results"]["main_steps"], 491520)
        self.assertEqual(len(saved["results"]["intervals"]), 16)
        for case in audit.CASES:
            fs = [f for f in saved["forks"] if f["case"] == case]
            observed = saved["results"]["probes"][case]
            self.assertEqual(len(fs) + observed["empty"], 32 * 24)
            self.assertEqual(audit.summarize_forks(fs), observed["all"])
            for f in fs:
                self.assertTrue((f["tick"] - 193) % 48 < 36)
                self.assertEqual(f["delta_D"], f["on"]["D"] - f["off"]["D"])
                for side in ("on", "off"):
                    arm = f[side]
                    self.assertLessEqual(arm["evidence"], arm["success"])
                    self.assertEqual(len(arm["actions"]), 12)
                    self.assertEqual(1 in arm["starts"], side == "on")
                    self.assertFalse(any(2 <= n <= 6 for n in arm["starts"]))


if __name__ == "__main__":
    unittest.main()
