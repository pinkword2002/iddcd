import unittest

from factors219 import CELLS, effects, block


class Contribution(unittest.TestCase):
    def test_additive_changes(self):
        out = effects([.50,.35,.55,.40])
        self.assertAlmostEqual(out["route"], -.15)
        self.assertAlmostEqual(out["verification"], .05)
        self.assertAlmostEqual(out["interaction"], 0)
        self.assertAlmostEqual(out["total"], -.10)

    def test_jitter_and_interactions(self):
        out = effects([.5,.5,.5,.45])
        self.assertAlmostEqual(out["route"], -.025)
        self.assertAlmostEqual(out["verification"], -.025)
        self.assertAlmostEqual(out["interaction"], -.05)
        self.assertAlmostEqual(out["verification_first"], 0.)
        self.assertAlmostEqual(out["verification_last"], -.05)

    def test_rate_and_needs(self):
        row = {m:dict(cross=i, gap=.4, severe=.1, longest=2, need=[.4]*5)
               for i,m in enumerate(CELLS)}
        out = block(row, 2000)
        self.assertAlmostEqual(out["per1000"]["total"], 1.5)
        row[CELLS[-1]]["need"][2] = .50
        with self.assertRaises(AssertionError):
            block(row, 2000)
