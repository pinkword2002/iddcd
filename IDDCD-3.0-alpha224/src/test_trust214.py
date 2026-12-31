"""Regression tests for attribution, suspension and finite state in Alpha 214."""
import json
import pickle
import unittest

from trust214 import Trust214


class TestTrust214(unittest.TestCase):
    def test_legacy_weight_against_real_213_literal_reports(self):
        from prev212 import Percept212
        from social214 import Rivals
        from world213 import Individual213
        for present in (False, True):
            reference = Rivals()
            for hit in (False, True, False, False, False, False, False, False):
                agent = Individual213(714, budget=0, bank=None)
                ctx = (present, True, False)
                agent.wm.reliability["peer"+str(ctx)] = reference.legacy
                o = Percept212((True, 0, 1), present=present, trace=True, text="B报告：现在选二号。")
                agent.decide(o, (.5,)*5)
                self.assertAlmostEqual(agent.last["six"][0], reference.probs(present)[0])
                reference.update(hit)

    def test_signed_vote_keeps_b_statement_and_rejects_ambiguous_failure(self):
        from prev212 import Percept212, Receipt212
        from world214 import Individual214
        agent = Individual214(714, budget=0, bank=None)
        for _ in range(12):
            agent.trust.update((True, True, False), False)
        o = Percept212((True, 0, 1), present=True, trace=True, text="B报告：现在选一号。")
        gaps, zero = (.5,)*5, (0.,)*5
        action = agent.decide(o, gaps)
        self.assertEqual(action, 5)
        a, blind_a, _, _, b, blind_b = agent.last["six"]
        self.assertLess(b, .5)
        self.assertGreater(a, .5)
        self.assertIsNone(blind_a)
        self.assertIsNone(blind_b)
        self.assertEqual(agent.perspectives()["other"]["attributed_report"], 0)
        snapshot = agent.trust.report()
        agent.receive(Receipt212(1, action, o.site, gaps, zero, zero, o))
        self.assertEqual(agent.trust.report(), snapshot)

    def test_queries_do_not_create_or_refresh_contexts(self):
        t = Trust214()
        for i in range(t.capacity):
            t.update((i,), True)
            t.update((i,), True)
        snapshot = pickle.dumps(t)
        for _ in range(20):
            self.assertEqual(t.prob((None, "unknown")), .5)
            self.assertGreater(t.prob((0,)), .5)
            json.dumps(t.report(), allow_nan=False)
        self.assertEqual(pickle.dumps(t), snapshot)
        t.update((t.capacity,), False)
        self.assertEqual(t.prob((0,)), .5)
        self.assertEqual(t.report()["evictions"], 1)
        self.assertEqual(t.report()["contexts"], t.capacity)

    def test_context_isolation_and_suspension(self):
        t = Trust214()
        a, b = (True, True, False), (False, True, False)
        for _ in range(15):
            t.update(a, True)
            t.update(b, False)
        q = t.prob(b)
        self.assertLess(q, .5)
        for _ in range(2):
            t.update(a, False)
        self.assertEqual(t.prob(a), .5)
        self.assertEqual(t.report()["revoked"], 1)
        t.update(a, False)
        self.assertLess(t.prob(a), .5)
        self.assertEqual(t.report()["reversed"], 1)
        for _ in range(15):
            t.update(a, True)
        self.assertGreater(t.prob(a), .5)
        self.assertEqual(t.report()["reversed"], 2)
        self.assertEqual(t.prob(b), q)

    def test_reinstatement_without_reversal(self):
        t = Trust214()
        for hit in [True]*15 + [False]*2 + [True]*5:
            t.update((), hit)
        self.assertGreater(t.prob(()), .5)
        self.assertEqual(t.report()["resumed"], 1)
        self.assertEqual(t.report()["reversed"], 0)

    def test_reject_unverified_outcome(self):
        t = Trust214()
        for unverified in (None, 0, 1, .5, "yes"):
            with self.assertRaises(TypeError):
                t.update((), unverified)
        self.assertEqual(t.report()["updates"], 0)

    def test_long_negative_run_and_complement(self):
        t = Trust214()
        for k in range(4000):
            t.update((1,), k < 2000)
            t.update((0,), k >= 2000)
            self.assertTrue(0 < t.prob((1,)) < 1)
            self.assertAlmostEqual(t.prob((1,)) + t.prob((0,)), 1., places=12)
        self.assertLess(t.prob((1,)), .5)


if __name__ == "__main__":
    unittest.main()
