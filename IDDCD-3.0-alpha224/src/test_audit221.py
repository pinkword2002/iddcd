"""Negative controls and independent replication tests, using 221 pilot seeds only."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import combinations
import json
from unittest import TestCase
from unittest.mock import patch

import audit221 as model
import audit_check221 as reader


class Design(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = model.PILOT.start+1
        cls.world = model.Habitat212(cls.seed, "pristine")
        cls.clock = reader.Calendar(cls.seed)
        cls.phases = list(model.phases(cls.seed, cls.world.law))

    def test_plan_fingerprint(self):
        actual = model.protocol()
        if (model.HERE/model.LOCK).exists():
            self.assertEqual(actual, json.loads((model.HERE/model.LOCK).read_bytes()))
        self.assertNotIn("mind221.py", actual["inputs"])

    def test_no_overlap(self):
        self.assertTrue(set(model.SEEDS).isdisjoint(model.PILOT))
        self.assertEqual(len({model.allocation(s) for s in model.SEEDS}), 96)
        with self.assertRaises(AssertionError):
            model.allocation(2209000)

    def test_distinct_latent_laws_with_identical_marginals(self):
        z = model.exact()
        self.assertEqual(z["pool"], dict(tables=2, first_U=1, same_U=1, other_U=0))
        self.assertEqual(z["split"], dict(tables=36, first_U=18, same_U=6, other_U=9))
        for obj in z.values():
            self.assertEqual(2*obj["first_U"], obj["tables"])
        self.assertGreater(z["pool"]["same_U"], z["pool"]["other_U"])
        self.assertLess(z["split"]["same_U"], z["split"]["other_U"])

    def test_assignment_balance_and_calendar(self):
        for i, j in combinations(range(4), 2):
            groups = {(ep.roles[i], ep.roles[j]) for ep in self.phases}
            self.assertEqual(len(groups), 20)
        self.assertEqual(sum(ep.relay for ep in self.phases), 10)
        old = self.world.law
        for b, ep in enumerate(self.phases):
            self.assertEqual(len(ep.closed.blocked), 8)
            self.assertFalse(ep.closed.blocked & ep.hidden.blocked)
            u, v, w, x = ep.roles
            for s, (k, _) in old.items():
                if k in (u, w):
                    self.assertEqual(ep.lead[s], ep.pair[s])
                    self.assertEqual(ep.lead[s], ep.cycle[s])
                    self.assertEqual(ep.lead[s], ep.split[s])
            for scene in model.CASES:
                first, second = ep.halves(scene)
                diff = sum(first[s] != second[s] for s in old)
                self.assertEqual(diff, 8 if scene == "relay" else 0)
                for delay, law in ((0, first), (16, second)):
                    expected = self.clock.schedules[scene][222 + 96*b + delay][0]
                    self.assertEqual(tuple(law[s][0] for s in model.SITES212), expected)
                    self.assertEqual(Counter(expected), Counter({j: 4 for j in range(5)}))
                    self.assertEqual(sum(old[s] != law[s] for s in old), 16)
                self.assertEqual(sum(ep.split[s][0] == u and old[s][0] == v for s in old), 2)
                self.assertEqual(sum(ep.split[s][0] == u and old[s][0] == x for s in old), 2)

    def test_resolve_frontier_only_at_true_outcome(self):
        same = [(("signal", 0), 1)]*16
        self.assertEqual(model.distinguish(same, same, 0, 1), 16)
        early = same.copy()
        early[3] = (("signal", 1), 1)
        with self.assertRaisesRegex(AssertionError, "different choice"):
            model.distinguish(same, early, 0, 1)

    def test_forbidden_world_read(self):
        with patch.object(model.Habitat212, "__getattribute__", model.NoWorld.read):
            model.NoWorld.test(self.world)
            with self.assertRaisesRegex(AssertionError, "forbidden simulator read"):
                model.NoWorld.call(lambda: self.world.gaps)
        self.assertFalse(model.NoWorld.protected)

    def test_directed_distance_and_truncated_bound(self):
        edges = self.clock.graph
        for i in range(20):
            for k in range(20):
                self.assertEqual(model.shortest(edges, i, {k}), self.clock.dist[i][k])
        roles = self.phases[0].roles
        original = self.clock.origin
        place = original.index(roles[1])
        hit = model.Frame(4, place, roles[0], (1.,)*5, .5, .003)
        out = model.bound([hit]*32, roles, original, edges, 31, {"T": 31}, {"T": 32})
        self.assertEqual((out["extra"], out["excess"]), (.5, 0.))
        with self.assertRaisesRegex(AssertionError, "impossible response"):
            model.bound([hit]*32, roles, original, edges, 10, {"T": 10}, {"T": 11})
        self.assertEqual(model.bound([], roles, original, edges, 32,
                                     {"T": 32}, {"T": 32})["site"], -1)

    def test_forced_press_and_budget_tampering(self):
        pos, d, cool, _ = self.clock.root
        with self.assertRaisesRegex(AssertionError, "broken commitment"):
            reader.step(self.clock, "pair", 0, (pos, d, cool, -4), 3, 0)
        for k, count in ((6, 2), (4096, 10)):
            with self.assertRaisesRegex(AssertionError, "quota"):
                reader.charges(k, [k]*count, Counter(), 31)
        with self.assertRaisesRegex(AssertionError, "cross-check"):
            reader.charges(8193, [8193, 0, 0, 0, 0], Counter(), 9)
        reader.charges(8193, [8193, 0, 0, 0, 0, 0], Counter(), 10)
        with self.assertRaisesRegex(AssertionError, "quota"):
            reader.charges(8193, [8193]+([0]*6+[8193])*3+[0]*6, Counter(), 31)

    def test_paired_bootstrap_two_implementations(self):
        effects = [0., -.005, .005, .2, .2, 1., -1.01, .015, .2]
        first = model.paired(effects, model.resamples(9, model.DRAW, 4000), 16)["interval"]
        other = reader.intervals(effects, list(reader.multiplicities(9, 4000)), 16)
        self.assertAlmostEqual(first[0], other[0], places=14)
        self.assertAlmostEqual(first[1], other[1], places=14)

    def test_severe_run_and_selection_distinction(self):
        # One continuous emergency changes identity. A short gap ends all runs.
        self.assertEqual(reader.run_length([0, 1, 1, 0, 1]), 2)
        self.assertEqual(reader.run_length([0, 0]), 0)
        series = [(1, 0, (.8, 0., 0., 0., 0.), 0), (2, 4, (0., .8, 0., 0., 0.), 0)]
        with patch.object(reader, "DAYS", 2):
            body, _ = reader.metrics(series, [{"result": {"U": .4, "N": .1, "T": 0}}])
        self.assertEqual((body["S"], body["L"], body["Y"]), (1., 2, 1))


class LiveAudit(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = model.PILOT.start
        cls.first = model.trial(cls.seed, "local", "pair")
        cls.clock = reader.Calendar(cls.seed)

    def test_independent_full_panel_with_forks(self):
        path = reader.rebuild(self.first, self.clock)
        self.assertEqual(len(path), 2240)
        self.assertEqual(len(self.first["branches"]), 20*48)
        self.assertTrue(any(max(map(len, r["evidence"])) > 1 for r in self.first["windows"]))

    def test_reject_action_change(self):
        bad = deepcopy(self.first)
        bad["actions"][2] ^= 8
        with self.assertRaises(AssertionError):
            reader.rebuild(bad, self.clock)

    def test_reject_ledger_change(self):
        bad = deepcopy(self.first)
        bad["ledger"] = sha256(b"bad reference").hexdigest()
        with self.assertRaisesRegex(AssertionError, "ledger"):
            reader.rebuild(bad, self.clock)

    def test_branch_corruption_detected(self):
        bad = deepcopy(self.first)
        bad["branches"][32] += 1 << 19
        with self.assertRaises(AssertionError):
            reader.rebuild(bad, self.clock)

    def test_reject_changed_explanation(self):
        bad = deepcopy(self.first)
        bad["windows"][0]["probe"]["j"] += 1
        with self.assertRaisesRegex(AssertionError, "windows"):
            reader.rebuild(bad, self.clock)

    def test_reject_false_adversarial_time(self):
        bad = deepcopy(self.first)
        bad["windows"][0]["reverse"] ^= 1
        with self.assertRaisesRegex(AssertionError, "windows"):
            reader.rebuild(bad, self.clock)

