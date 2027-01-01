"""Small replay corruption tests. No 225 policy, archive or trial needed."""
from base64 import b64encode
from collections import Counter, defaultdict
from copy import deepcopy
from random import Random
import unittest

import factor_verify225 as v


def urgent():
    r = v.Reader((0, (.8, 0., 0., 0., 0.), (0,)*20, 0))
    r.time = 1024
    r.versions.update(1000, 0, 0)
    r.versions.update(1001, 1, 0)
    r.versions.update(1020, 0, 1)
    return r


def path(held, vote=0, hidden=None):
    if hidden is None:
        hidden = held | vote
    ticks = b"".join(v.WIRE.pack(0, 16, hidden if i < 12 else 0) for i in range(192))
    return dict(path=b64encode(ticks).decode("ascii"), changes=[],
                early=[[1, 2, held, vote, 0, 0] for _ in range(12)])


class IndependentClock(unittest.TestCase):
    def test_confirmed_role_does_not_inherit_hold(self):
        ledger = v.Versions()
        for t, site in enumerate((0, 1, 2, 3), start=1):
            ledger.update(t, site, 4)
        ledger.update(5, 0, 2)
        before = ledger.snapshot(())
        self.assertEqual(ledger.remaining(5, {1}, before), 12)
        events = ledger.update(8, 1, 4)
        self.assertEqual(sorted(e[-1] for e in events), ["confirmed", "shorten", "shorten"])
        self.assertEqual(ledger.remaining(8, (), before), 12)
        self.assertEqual(ledger.remaining(14, (), before), 0)
        ledger.update(14)
        self.assertFalse(ledger.active)

    def test_capped_repeat_and_independent_deadline(self):
        ledger = urgent().versions
        ledger.update(1025, 2, 0)
        frozen = ledger.snapshot(())
        ledger.update(1040, 0, 0)
        self.assertEqual(ledger.active[1][3], 1056)
        self.assertTrue(ledger.remaining(1043, (), frozen))
        self.assertFalse(ledger.remaining(1044, (), frozen))
        self.assertEqual(ledger.remaining(1044, (), ledger.snapshot(())), 6)
        ledger.update(1056, 0, 1)
        self.assertEqual(ledger.active[1][2], 1056)
        self.assertEqual(ledger.remaining(1056, (), frozen), 0)

    def test_site_complete_replacement(self):
        ledger = urgent().versions
        frozen = ledger.snapshot(())
        changes = ledger.update(1029, 1, 1)
        self.assertEqual(changes[0][-1], "replaced")
        self.assertFalse(ledger.remaining(1030, (), frozen))
        ledger.update(1032, 0, 0)
        self.assertTrue(ledger.remaining(1032, (), ledger.snapshot(())))
        self.assertFalse(ledger.remaining(1032, (), frozen))


class IndependentReplay(unittest.TestCase):
    def setUp(self):
        self.r = urgent()
        self.fixed = self.r.versions.snapshot(())
        tick = ((), (), (0,)*20, (), (0.,)*5, 0, 0, .25, False)
        self.ticks = [tick]*2240

    def read(self, arm, data):
        return v.read_arm(arm, data, self.r, self.fixed, self.ticks, 0, Counter())

    def test_identity_path_and_unauthorized_release(self):
        self.assertEqual(self.read("H0", path(2))[1], 192)
        self.assertEqual(self.read("R0", path(0, 2))[1], 192)
        for arm, data in (("R0", path(2)), ("H0", path(0)), ("R0", path(0, 2, 0))):
            with self.assertRaises(AssertionError):
                self.read(arm, data)

    def test_detects_changed_scope_residual_clock_and_intake(self):
        for k in range(6):
            data = path(2)
            data["early"][3][k] ^= 1
            with self.assertRaises(AssertionError):
                self.read("H0", data)
        with self.assertRaises(AssertionError):
            self.r.advance((0, 48, 0), self.ticks[0])
        data = path(2)
        data["changes"].append([1028, 1, 0, 1001, "confirmed"])
        with self.assertRaises(AssertionError):
            self.read("H0", data)

    def test_draws_and_singleton_effect(self):
        stream = 99
        coin = Random("IDDCD223/rights/99").random()
        offer = dict(ids=[2], draws=[coin], p=[.55], z=[coin < .55], diff=[1])
        arms = {}
        for tag in v.ARMS:
            item = path(2 if tag[0] == "H" else 0)
            item["early"][0][3] = int(tag[1] == "1" and coin < .55)
            item["offer"] = deepcopy(offer)
            arms[tag] = item
        def verify(support):
            return v.first_draw(arms, stream, support, self.r, "proposal")
        self.assertEqual(verify(1), (1, int(coin < .55)))
        with self.assertRaises(AssertionError):
            verify(2)
        arms["H0"]["offer"]["p"][0] = .65
        with self.assertRaises(AssertionError):
            verify(1)
        arms["H0"]["offer"]["p"][0] = .55
        for tag in ("H1", "R1"):
            arms[tag]["early"][0][3] ^= 1
        with self.assertRaises(AssertionError):
            verify(1)

    def test_no_trigger_and_infeasible_early_history(self):
        class Mini:
            time = 0
            def advance(self, *args):
                self.time += 1
            def scope(self):
                return ()
            def high(self):
                return self.time >= v.CUT+1
            def eligible(self):
                return True
            def snapshot(self, scope):
                return {1}
            @property
            def versions(self):
                return self
        def opportunities(extra, group="broad"):
            n = v.CUT+extra
            return v.prefix(Mini(), [0]*n, [0]*n, group)
        self.assertEqual(opportunities(12)[0], 6)  # one one- or two-slot ballot fits
        self.assertFalse(any(opportunities(13)))
        self.assertTrue(opportunities(13, "proposal")[0])

    def test_world_order_and_denominators(self):
        rows = list(v.assignments())
        self.assertEqual(len(rows), 416)
        self.assertEqual(len({s[0] for s in rows}), 416)
        self.assertEqual(Counter(s[3] for s in rows), {"broad": 160, "proposal": 256})
        counts = Counter(worlds=3, triggered=2)
        for arm in v.ARMS:
            for h, count in ((12, 4), (48, 24), (192, 96)):
                counts[f"{arm}_{h}"] = count
        summary = v.summarize(counts, defaultdict(Counter))
        self.assertEqual(summary["S"]["H0"]["192"], .25)
        self.assertEqual(summary["S"]["H0"]["tail"], .25)
        self.assertEqual(summary["rates"]["trigger"], 2/3)
        self.assertEqual(counts["H0_192"], 96)
        self.assertEqual(summary["comparisons"]["interaction"]["steps"], 0)


if __name__ == "__main__":
    unittest.main()
