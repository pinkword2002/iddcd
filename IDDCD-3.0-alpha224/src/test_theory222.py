"""Closed-form and independent checks of the Alpha 222 finite examples."""
from fractions import Fraction as Q
from itertools import product
from math import comb
from pathlib import Path
import unittest

import theory222 as theory


class TransferTests(unittest.TestCase):
    def test_closed_form(self):
        for q, rho in product((Q(0), Q(1, 2), Q(3, 4), Q(1)), (Q(0), Q(1, 3), Q(1))):
            with self.subTest(q=q, rho=rho):
                result = theory.evaluate(q, rho)
                self.assertEqual(sum(result["observed_TV"].values()), 1)
                agreement = rho + (1-rho)*(1+2*q)/4
                gain = ((1-rho)*(8*q-5)-2*rho)/32
                loss = result["loss"]
                self.assertEqual(result["agreement"], agreement)
                self.assertEqual(result["brier_gain_vs_half"], (16*agreement-9)/64)
                self.assertEqual(result["transfer_gain"], gain)
                self.assertEqual(loss["native"], Q(1, 2))
                self.assertEqual(loss["joint"], Q(1, 2)-agreement*gain)
                self.assertEqual(loss["any_match"],
                                 loss["local"] + agreement*(loss["imitate"]-loss["local"]))
                self.assertEqual(loss["fresh_only_with_origin"], Q(1, 2)-(1-rho)*(8*q-5)/32)
                self.assertLessEqual(loss["optimal_known_q_rho"], loss["local"])

    def test_indistinguishable_worlds(self):
        a = theory.evaluate(Q(3, 4), Q(0))
        b = theory.evaluate(Q(1, 2), Q(1, 4))
        self.assertEqual(a["observed_TV"], b["observed_TV"])
        self.assertEqual(a["failure_given_TV"]["00"], Q(3, 10))
        self.assertEqual(b["failure_given_TV"]["00"], Q(3, 8))
        result = theory.ambiguity(a, b)
        self.assertEqual(result["keep_probability"], {"00": Q(4, 9), "01": 0, "10": 0, "11": 0})
        self.assertEqual(result["randomized_regret"], Q(5, 288))
        self.assertEqual(result["deterministic_single_branch_regret"], Q(1, 32))
        with self.assertRaises(ValueError):
            theory.ambiguity(a, theory.evaluate(Q(3, 4), Q(1)))

    def test_binomial_design(self):
        design = theory.compute()["fresh_checks"]
        n, k = design["accepted_branches"], design["grant_through"]
        self.assertEqual((n, k), (508, 169))
        for b, key in [(10, "miss_ppm_floor"), (8, "false_grant_ppm_floor")]:
            mass = sum(comb(n, i)*3**i*(b-3)**(n-i) for i in range(k+1))
            error = Q(mass, b**n)
            if b == 10:
                error = 1-error
            self.assertLessEqual(error, Q(1, 20))
            self.assertEqual(int(error*10**6), design[key])

    def test_future_equivalence_and_grant_audit(self):
        for audit, expected in [(False, [4, 9]), (True, [9, 16])]:
            counts, groups = theory.quotient(audit)
            self.assertEqual(counts, expected)
            for x, y in product(theory.STATES, repeat=2):
                if groups[x] == groups[y]:
                    self.assertEqual(theory.local(*x), theory.local(*y))
                    if audit:
                        self.assertEqual(theory.grants(*x), theory.grants(*y))
                    for event in theory.PAIRS:
                        self.assertEqual(groups[theory.advance(x, event)],
                                         groups[theory.advance(y, event)])
        a, b = ((0, 0), (1, 0)), ((1, 0), (1, 0))
        self.assertEqual(theory.local(*a), theory.local(*b))
        self.assertNotEqual(theory.local(*theory.advance(a, (0, 0))),
                            theory.local(*theory.advance(b, (0, 0))))

    def test_retained_data(self):
        data = Path(theory.__file__).with_suffix(".json").read_text(encoding="utf-8")
        self.assertEqual(theory.serialized(), data)


if __name__ == "__main__":
    unittest.main()
