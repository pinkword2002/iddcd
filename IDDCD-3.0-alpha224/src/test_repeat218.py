"""Development-only tests for the two random-stream contrasts."""
from copy import deepcopy
from json import dumps, loads
from statistics import fmean
from unittest import TestCase
from unittest.mock import patch
import repeat218 as study


class ShortReplication(TestCase):
    seeds = (2180780, 2180781)

    @classmethod
    def setUpClass(cls):
        with patch.object(study, "STEPS", 112):
            cls.rows = [study.simulate(job) for job in study.plan(cls.seeds)]

    def score(self, rows):
        with patch.object(study, "STEPS", 112):
            return study.measure(rows, self.seeds, reps=200)

    def test_stream_is_the_only_replica_change(self):
        with patch.object(study.study, "trajectory", side_effect=lambda *x: x):
            v = study.simulate(study.plan(self.seeds)[0])["results"]
        self.assertEqual(v["old"][3], v["shared"][3])
        self.assertEqual(v["shared"][:3], v["independent"][:3])
        self.assertNotEqual(v["shared"][3], v["independent"][3])

    def test_matches_direct_cluster_means_and_survives_json(self):
        report = self.score(self.rows)
        self.assertEqual(report, self.score(loads(dumps(self.rows))))
        self.assertEqual(report["actions"], 3360)
        for x in ("shared", "independent"):
            cell = report["tests"][x]
            values = [fmean(r["results"][x]["gap"] - r["results"]["old"]["gap"]
                            for r in self.rows if r["seed"] == k) for k in self.seeds]
            self.assertEqual(cell["mean"], fmean(values))
            self.assertEqual(cell["interval"], [min(values), max(values)])
            self.assertEqual(cell["better"]+cell["tied"]+cell["worse"], 2)

    def test_missing_or_misaligned_histories_are_rejected(self):
        rows = deepcopy(self.rows)
        with self.assertRaises(AssertionError):
            self.score(rows[1:])
        rows[0]["streams"].reverse()
        with self.assertRaises(AssertionError):
            self.score(rows)

    def test_identical_controller_is_a_tie(self):
        rows = deepcopy(self.rows)
        for r in rows:
            r["results"]["old"] = r["results"]["shared"]
        result = self.score(rows)
        self.assertEqual(result["tests"]["shared"]["interval"], [0., 0.])
        self.assertFalse(result["penalty"] or result["reversal"])
