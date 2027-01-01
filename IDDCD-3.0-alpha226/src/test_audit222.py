"""Protocol tests using only Alpha 221 or earlier policies, never candidate outcomes."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

from mind221 import Individual221

import audit222 as run
import audit_check222 as independent


class TestWithdrawal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = run.PILOTS.start
        cls.cal = independent.regenerate(cls.seed)
        cls.row = run.trial(cls.seed, "adaptive221")

    def test_fingerprint_and_exposure(self):
        for seed in run.PILOTS:
            cal = independent.regenerate(seed)
            initial = run.Habitat212(seed, "pristine").law.copy()
            intro, cases = run.curriculum(seed, initial)
            for tag, segments in dict(train=intro, **cases).items():
                packed = b"".join(run.fingerprint(law, shock)*n for n, law, shock in segments)
                self.assertEqual(sha256(packed).hexdigest(), cal.signature[tag])
            for j in range(10):
                a, b = [cases[tag][3*j+1][1] for tag in ("ring", "shard")]
                self.assertEqual(sum(a[s] != b[s] for s in initial), 4)
                self.assertEqual({s for s in initial if initial[s] != a[s]},
                                 {s for s in initial if initial[s] != b[s]})

    def test_complete_replay(self):
        counts = Counter()
        independent.check_record(self.cal, self.row, counts)
        self.assertEqual(counts["steps"], 4624)

    def test_delayed_fork_on_inert_221(self):
        class Inert(Individual221):
            def disable_external_votes(self):
                pass

            def report222(self):
                return dict(teacher_live=False, teacher_calls=0, teacher_labels=0, external_votes=0)
        with patch.object(run, "build", return_value=Inert(
                714, mode="adaptive221", stream=run.allocation(self.seed))):
            row = run.trial(self.seed, run.MAIN)
        counts = Counter()
        independent.check_record(self.cal, row, counts)
        self.assertEqual(counts["steps"], 9344)
        for kind in ("shard", "ring"):
            record = row["paths"][run.MAIN]["test"][kind]
            self.assertEqual(record["actions"][560:1120], record["withdrawn"]["actions"])
            self.assertEqual(record["late"], record["withdrawn"]["metrics"]["S"])

    def test_corruptions(self):
        for name in ("bill", "calendar", "action", "segment", "score"):
            row = deepcopy(self.row)
            scene = row["paths"]["adaptive221"]["test"]["ring"]
            if name == "bill":
                scene["bill"]["reads"] += 1
            if name == "calendar":
                scene["calendar"] = "0"*64
            if name == "action":
                scene["actions"][0] ^= 1
            if name == "segment":
                scene["actions"].pop()
            if name == "score":
                scene["metrics"]["S"] += .001
            with self.assertRaises(AssertionError, msg=name):
                independent.check_record(self.cal, row, Counter())

    def test_broken_causal_boundary(self):
        v = deepcopy(self.row)
        record = v["paths"]["adaptive221"]
        record["distinction"] ^= 1
        with self.assertRaises(AssertionError):
            independent.check_record(self.cal, v, Counter())

    def test_reserved_coins(self):
        ids = [run.allocation(k) for k in (*run.SEEDS, *run.PILOTS)]
        self.assertEqual(len(ids), len(set(ids)))
        with self.assertRaises(AssertionError):
            run.allocation(run.SEEDS.stop)


if __name__ == "__main__":
    unittest.main()
