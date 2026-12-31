"""Independent checks of holdout arithmetic and of deliberately unmapped histories."""
from collections import Counter, defaultdict
import unittest

import horizon224_tail as t
from test_horizon224 import toy


class TailTests(unittest.TestCase):
    def test_disjoint_holdout(self):
        x = [.1]*12+[.5]*36+[.8]*144
        vals = [sum(x[:m])/m for m in (12,48,192)]
        self.assertAlmostEqual(t.residual(vals)["tail"],.8)
        with self.assertRaises(AssertionError):
            t.residual([.1,.9,.05])

    def test_known_contrast(self):
        values = {"00":{12:.3},"01":{12:.7},"10":{12:.4},"11":{12:.5}}
        p = .45,.6
        w = t.probabilities(p)
        self.assertAlmostEqual(t.effect(values,w,0,p[0],12),.08)
        self.assertAlmostEqual(t.effect(values,w,1,p[1],12),-.265)

    def test_noise_and_duration(self):
        weights = {"x":.25,"y":.75}
        learned = {"x":.1,"y":.5}
        noise, shift, total = t.decompose(learned,weights,.4,.2)
        self.assertAlmostEqual(noise,.03)
        self.assertAlmostEqual(shift,.04)
        self.assertAlmostEqual(total,.07)
        with self.assertRaises(AssertionError):
            t.decompose(learned,weights,.3,.2)

    def test_flag_complements(self):
        pool = toy()
        self.assertEqual(t.trace(pool,"10",0),("changed",True,True))
        self.assertEqual(t.trace(pool,"11",1),("same",False,False))
        pool["10"]["credit"]["12"]["action"][0] = None
        self.assertEqual(t.trace(pool,"10",0),("unknown",True,True))
        pool["10"]["credit"]["12"]["action"][0] = 0
        with self.assertRaises(AssertionError):
            t.trace(pool,"10",0)

    def test_complete_window(self):
        pool = toy()
        flags,signs = defaultdict(Counter),defaultdict(Counter)
        record = t.window({"paths":pool},[1024,[1,2],[.37,.52],"00",[]],flags,signs)
        self.assertAlmostEqual(record["direct48"],0.)
        self.assertAlmostEqual(record["noise48"],record["credit48"])
        self.assertAlmostEqual(record["zero"],(.13**2)/2)
        self.assertEqual(flags["same"]["nonzero_marginal_12"],0)
        self.assertEqual(flags["changed"]["changed_by_12"],1)
        self.assertEqual(signs["48@0.005"],{"kept":1,"both_null":1})


if __name__ == "__main__":
    unittest.main()
