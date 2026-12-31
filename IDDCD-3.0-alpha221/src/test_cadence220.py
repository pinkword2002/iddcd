"""Contract tests for the supplementary timing study, without test-cohort data."""
from base64 import b64encode
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch
import zlib

import cadence220 as c
import cadence_audit220 as audit
from mind220 import Individual220
from prev212 import Habitat212, SITES212


class TestCadence220(unittest.TestCase):
    def test_registration_and_calendars(self):
        c.source_check()
        d = c.design()
        self.assertEqual(d["seeds"], list(range(2206000, 2206064)))
        self.assertEqual(d["actions"], 64 * 16 * 1536)
        self.assertEqual(d["families"], [14, 36])
        self.assertEqual(d["bootstrap"], 50_000)
        self.assertEqual({k: d[k] for k in audit.LOCK}, audit.LOCK)
        self.assertRaises(AssertionError, c.coin_stream, 2206064)
        self.assertRaises(AssertionError, c.make, "no_pause", 12)
        for bad in (True, False, 0.0, 1, -12, 13):
            self.assertRaises(ValueError, c.Timed220, bad, 12)
        tapes = c.tapes(2206091)
        self.assertEqual(audit.calendars(2206091),
                         {name: c.tape_digest(tape) for name, tape in tapes.items()})
        for name, tape in tapes.items():
            with self.subTest(case=name):
                on = tape[160:1440]
                self.assertEqual(len(tape), 1536)
                self.assertFalse(any(tape[:160] + tape[1440:]))
                self.assertEqual({len(x) for x in on}, {5} if "spread" in name else {0, 20})
                for site in SITES212:
                    blocks = [site in x for x in on]
                    self.assertEqual(sum(blocks), 320)
                    # Use a circular interval because the first pulse may be truncated.
                    starts = [i for i, blocked in enumerate(blocks) if blocked and not blocks[i-1]]
                    width = 5 if name.endswith("5") else 20
                    self.assertEqual(len(starts), 320 // width)
                    self.assertTrue(all(all((blocks * 2)[i:i+width]) for i in starts))

    def test_only_wait_rule_changes(self):
        for attr in ("decide", "receive", "_navigate", "_redirect217", "_relief219", "_recover"):
            self.assertIs(getattr(c.Timed220, attr), getattr(Individual220, attr))
        for arm in (c.ADAPT, c.OLD):
            a = c.make(arm, 1)
            self.assertIs(type(a), Individual220)
            self.assertEqual(a.arm, arm)
        for arm, wait in (("wait0", 0), ("wait12", 12)):
            a = c.make(arm, 1)
            self.assertEqual(a.arm, c.ADAPT)
            self.assertTrue(a._recover())
            s = SITES212[0]
            a.t = 10
            for label in ("global", "local", "unknown"):
                for k in (1, 2, 4):
                    a._cooldown(s, k, label)
                    self.assertEqual(a.hold[s], 10 + wait)
                    self.assertEqual(a._pause(label, k), wait)
            book = a.return220
            book.settle(10, s, False, None, 2, 1, "local")
            key = book.cell(s, 17)
            q, q0, _ = book.estimate(s, 17, False)
            self.assertAlmostEqual(q, q0)
            book.cells[key] = (20., 20.)
            q1, base, _ = book.estimate(s, 17, False)
            self.assertEqual(q0, base)
            self.assertGreater(q1, base)

    def test_expiry_boundary_and_old_control(self):
        self.assertEqual(c.expiry(c.OLD, 2, True, False, .12), (0, 3))
        self.assertEqual(c.expiry(c.OLD, 2, True, False, .11999), (12, 3))
        self.assertEqual(c.expiry(c.OLD, 3, True, False, .12), (12, 3))
        for arm in c.ARMS:
            a = c.make(arm, 2)
            a.t = 30
            for label in ("global", "unknown", "local"):
                for count in (1, 2, 3, 4):
                    where = SITES212[4]
                    a._cooldown(where, count, label)
                    expected = c.expiry(arm, count, label == "global", label == "local",
                                        a.retry_estimate())
                    self.assertEqual((a.hold[where] - a.t, a._pause(label, count)), expected)

    def test_no_world_access_during_policy_calls(self):
        # Both policy calls must run with only the public observation or receipt.
        world, agent = Habitat212(2206092, "stress"), c.make("wait12", 3)
        def blocked(_, name):
            raise AssertionError("world accessed while controller active: " + name)
        for t in range(80):
            o, d = world.public, world.gaps
            with patch.object(Habitat212, "__getattribute__", blocked):
                self.assertRaises(AssertionError, getattr, world, "law")
                cmd = agent.decide(o, d)
                self.assertEqual(len(agent.perspectives()["six"]), 6)
            if cmd in (4, 5) and 15 <= t < 26:
                world.public = replace(o, ready=False)
            receipt = world.step(cmd, agent.last["tokens"])
            with patch.object(Habitat212, "__getattribute__", blocked):
                agent.receive(receipt)
        self.assertEqual(agent.t, 80)

    def test_window_and_count_boundaries(self):
        z = c.Scores()
        for i in range(1536):
            event = i in (159, 160, 161, 1439, 1440)
            z.add(i, .5 * event, int(event), 6, 0, False, False, False)
        q = z.result()
        self.assertEqual((q["warm_S"], q["S"], q["post_S"]), (1/160, 3/1280, 1/96))
        self.assertEqual((q["D"], q["L"], q["paid"]), (1.5/1280, 2, 1280))

    def test_interaction_orientation_and_weights(self):
        cells = {"sync5": 1/16, "spread5": 5/16, "sync20": 3/16, "spread20": -1/16}
        batch = {case: {"a": dict(outcomes=dict(D=.5+x, S=.5-x)),
                        "b": dict(outcomes=dict(D=.5, S=.5))} for case, x in cells.items()}
        main = c.contrasts(batch, "a", "b", True)
        aux = c.contrasts(batch, "a", "b", False)
        self.assertEqual(main["spread_minus_sync5"], dict(D=.25, S=-.25))
        self.assertEqual(main["spread_minus_sync20"], dict(D=-.25, S=.25))
        self.assertEqual(main["interaction"], dict(D=-.5, S=.5))
        self.assertEqual(aux["interaction"], main["interaction"])
        self.assertEqual(aux["mean"], dict(D=.125, S=-.125))
        self.assertEqual((2*len(main), 6*len(aux)), (14, 36))
        for fixed, out in ((True, main), (False, aux)):
            for key in ("D", "S"):
                values = audit.estimates([batch], "a", "b", key, fixed)
                self.assertEqual(values, {k: [v[key]] for k, v in out.items()})
        raw = audit.raw_values([batch], "a", "b", "interaction", "D")
        self.assertEqual(audit.signs(raw), [1, 0, 0])

    def test_integer_counts_recover_exact_tie(self):
        # Equal totals can sum to a tiny nonzero difference in floating-point.
        counts = ((4, 3), (2, 2), (0, 0), (0, 1))
        batch = {scene: {"a": dict(outcomes=dict(S=u/1280)),
                         "b": dict(outcomes=dict(S=v/1280))}
                 for scene, (u, v) in zip(audit.CASES, counts)}
        x = audit.estimates([batch], "a", "b", "S", False)
        self.assertEqual(audit.signs(x["mean"]), [0, 1, 0])
        self.assertNotEqual(audit.raw_values([batch], "a", "b", "mean", "S"), [0.])

    def test_physical_rebuild_and_tamper_detection(self):
        seed, arm = 2206095, "wait12"
        context = c.calendar(seed, "clean", c.N)
        tape = c.tapes(seed)["spread20"]
        mask = [frozenset(c.INDEX[s] for s in tick) for tick in tape]
        rec = c.trial(seed, c.coin_stream(seed), tape, arm)
        c.rebuild(context, mask, arm, rec)
        self.assertGreater(rec["progress220"]["returns"], 0)
        self.assertNotEqual(rec["progress220"]["prior_sum"], rec["progress220"]["brier_sum"])
        countdown = bytearray(c.decode_waits(rec["waits"]))
        self.assertEqual(set(countdown), {0, 13})
        changed = countdown.index(13)
        countdown[changed] -= 1
        false = dict(rec, waits=b64encode(zlib.compress(countdown)).decode("ascii"))
        with self.assertRaisesRegex(AssertionError, "hold mismatch"):
            c.rebuild(context, mask, arm, false)
        for field in ("prior_sum", "brier_sum"):
            false = deepcopy(rec)
            false["progress220"][field] += 1.
            with self.assertRaisesRegex(AssertionError, "prediction sum"):
                c.rebuild(context, mask, arm, false)
        self.assertRaises(AssertionError, c.rebuild, context, mask, "wait0", rec)


if __name__ == "__main__":
    unittest.main()
