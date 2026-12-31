"""Independent counting on a rational lattice and checks of the published credit rule."""
from dataclasses import replace
from fractions import Fraction as Q
from itertools import product
from math import prod
import unittest

import theory224 as t


def independent(gates, k, q):
    """Uniform integer samples, distinct from the probability-tree implementation."""
    a,b,g = gates
    score = n = 0
    for s, baseline, h, receipt, keep in product(range(3),range(4),range(2),range(2),range(6)):
        route = int(a and (s!=0 or not b))
        immediate = int(route == int(s==0 or baseline!=3))
        learned = h if g and not route and s==0 and receipt < q else 0
        same = int(learned == (h if keep<5 else 1-h))
        score += 12*(immediate + k*same) - g
        n += 1
    return Q(score,12*n)


class ExactCounterexamples(unittest.TestCase):
    def test_enumerator(self):
        for q in range(3):
            w = t.Process(reveal=Q(q,2))
            for k in range(7):
                for z in t.GRANTS:
                    self.assertEqual(t.evaluate(w,z,k),independent(z,k,q))

    def test_identification(self):
        w = t.Process()
        for i in range(7):
            competitor = replace(w,reveal=Q(i,6))
            self.assertEqual(t.laws(w,(1,0,1)),t.laws(competitor,(1,0,1)))
            self.assertEqual(t.contrasts(competitor,6)["partner_present"],Q(i-3,9))
        self.assertEqual(sum(t.laws(w,(1,1,1)).values()),1)

    def test_veto_and_growth(self):
        for k in range(7):
            d = t.contrasts(t.Process(),k)
            self.assertEqual(d["partner_absent"],0)
            self.assertEqual(d["partner_present"],Q(k-3,9))
            self.assertEqual(d["interaction_DDG"],Q(k,9))
            self.assertEqual(d["best"],["111" if k >= 4 else "100"])

    def test_holdout_worlds(self):
        for special,ordinary,reveal,r,cost in product((0,Q(1,2),1),(Q(1,4),1),
                                                     (0,Q(2,5)),(Q(1,6),Q(1,2),1),(0,Q(1,6))):
            w = t.Process(special,ordinary,reveal,r,cost)
            for k in (0,6):
                self.assertEqual(t.table(w,k)["000"],0)

    def test_identical_opening_can_hide_growth(self):
        w = t.Process(cost=0)
        inputs = 1,1,1,1,1
        left = t.course(w,inputs,(1,1,0),6)
        right = t.course(w,inputs,(1,1,1),6)
        self.assertEqual(left[:4],right[:4])
        self.assertEqual(right[-1]-left[-1],6)
        wrong = t.study("short")["development"]
        self.assertEqual((wrong["mean"],wrong["effect"]),(0,Q(10,27)))
        self.assertLess(wrong["mse"],t.study("route")["development"]["mse"])

    def test_conditional_moments(self):
        for p in ((Q(2,3),Q(1,3),Q(1,2)), (Q(1,5),Q(1,4),Q(5,12))):
            original, coarse = t.study("raw",p), t.study("route",p)
            for key in t.NAMES:
                for data in (original,coarse):
                    self.assertEqual(data[key]["max_abs_error"],0)
                    self.assertEqual(data[key]["mean"],original[key]["effect"])
                self.assertLessEqual(coarse[key]["mse"],original[key]["mse"])

    def test_credit_optimal_baseline(self):
        for p in (Q(1,7),Q(1,4),Q(1,2),Q(6,7)):
            example = t.control_variate(p)
            for key in ("midpoint", "credit", "predict"):
                item = example[key]
                self.assertEqual(item["mean"],example["contrast"])
                excess = (item["level"]-example["credit"]["level"])**2 / (p*(1-p))
                self.assertEqual(item["credit_mse"],excess)
                self.assertGreaterEqual(item["outcome_mse"],example["predict"]["outcome_mse"])
        self.assertEqual(t.control_variate()["predict"]["credit_mse"],Q(12,25))

    def test_invalid_probabilities(self):
        with self.assertRaises(TypeError):
            t.Process(special=.35)
        with self.assertRaises(ValueError):
            t.Process(cost=2)
        with self.assertRaises(ValueError):
            t.assignments([t.HALF,t.HALF,Q(0)])


class CodeBridge(unittest.TestCase):
    def test_conditional_weight_every_subgroup(self):
        from value224 import experiment
        for width in (1,2):
            for p in product((Q(3,20),Q(1,3),Q(1,2),Q(4,5)), repeat=width):
                for subset in range(1,1 << (2**width)):
                    labels = tuple(k for k in range(2**width) if (subset>>k)&1)
                    u,joint,probability = experiment(tuple(map(float,p)), labels)
                    total = Q(0)
                    target = [Q(0) for _ in p]
                    crossed = Q(0)
                    for bits in product(t.BITS, repeat=width):
                        if sum(x*2**i for i,x in enumerate(bits)) not in labels:
                            continue
                        r = prod(v if bit else 1-v for bit,v in zip(bits,p,strict=True))
                        total += r
                        weights = [(bit-v)/(v*(1-v)) for bit,v in zip(bits,p,strict=True)]
                        for i,w in enumerate(weights):
                            target[i] += r*w
                        crossed += r*prod(weights)
                    self.assertAlmostEqual(probability,float(total))
                    for expected,v in zip(target,u,strict=True):
                        self.assertAlmostEqual(v,float(expected/total))
                    if width == 2:
                        self.assertAlmostEqual(joint,float(crossed/total))
                    else:
                        self.assertIsNone(joint)


if __name__ == "__main__":
    unittest.main()
