"""Boundary and exact arithmetic checks for the independent finite-window problem."""
from fractions import Fraction as Q
import unittest

from bound218 import A, B, C, NEVER, Window, bellman, case, gain, grid, report


class TimingBounds(unittest.TestCase):
    def test_same_deadline_probability_mean_and_baseline(self):
        rows = report()
        p, q = [rows["parameters"][k] for k in ("A", "B")]
        for row in (p, q):
            self.assertEqual((row["by_deadline"], row["mean_if_arrived"]), (Q(3, 4), 2))
        a, b = [rows["cases"][k] for k in ("A", "B")]
        self.assertEqual(a["fixed"]["never"], Q(9, 4))
        self.assertEqual(a["fixed"]["never"], b["fixed"]["never"])
        self.assertEqual((a["first_delays"], b["first_delays"]), ([[1]], [[0]]))
        self.assertEqual((a["dynamic"], b["dynamic"]), (Q(11, 4), Q(5, 2)))

    def test_context_disclosure_not_clairvoyance(self):
        result = case(((A, B),), 1)
        self.assertEqual(result["best_fixed_gap"], Q(1, 8))
        # With the type hidden, the two equiprobable laws form one mixture.
        blind = Window(tuple(x+y for x, y in zip(A.weights, B.weights)))
        self.assertEqual(bellman(((blind,),), 1), max(result["fixed"].values()))

    def test_scarce_check_changes_the_optimal_action(self):
        self.assertEqual(gain(B, 0), Q(1, 4))
        self.assertEqual(gain(C, 0), 2)
        rows = [case(((B,), (C,)), b) for b in (0, 1, 2)]
        self.assertEqual([r["dynamic"] for r in rows], [Q(11, 4), Q(19, 4), 5])
        self.assertEqual(rows[1]["fixed"]["0"], 3)
        self.assertEqual(rows[1]["next_credit_value"], 2)
        self.assertEqual(rows[1]["first_delays"], [[NEVER]])
        self.assertEqual(rows[2]["first_delays"], [[0]])

    def test_shadow_only_on_use_and_threshold_ties(self):
        for price, expected in ((0, {0}), (Q(1, 6), {0, 2}), (Q(1, 3), {2}),
                                (Q(1, 2), {2, NEVER}), (1, {NEVER})):
            scores = {d: gain(B, d, price) for d in B.delays}
            self.assertEqual({d for d in scores if scores[d] == max(scores.values())},
                             expected)

    def test_no_cost_for_unused_check(self):
        certain = Window((1, 0, 0, 0, 0), fee=100)
        self.assertEqual(gain(certain, 1), 0)
        self.assertEqual(bellman(((certain,), (C,)), 1), 4+Q(5, 2))
        # If there is no benefit before the deadline, waiting cannot hurt.
        empty = Window((0, 0, 0, 0, 1), lag=4, fee=0, lost_per_tick=0)
        self.assertEqual(case(((empty,),), 1)["dynamic"], 1)
        self.assertEqual(case((), 1)["dynamic"], 0)

    def test_grid_disjoint_algorithms(self):
        self.assertEqual(grid(), dict(single_windows=420, plans=1890))
        mixed = case(((A, B), (B, C)), 1)
        self.assertEqual((mixed["paths"], mixed["plans"]), (20, 625))
        self.assertEqual(mixed["dynamic"], Q(19, 4))

    def test_malformed_parameters(self):
        for bad in ((0,)*5, (1, 0), (True, 0, 0, 1, 1), (0, 1, 2, -1, 1)):
            with self.assertRaises(ValueError):
                Window(bad)
        for bad in (dict(lag=0), dict(lag=5), dict(fee=-1), dict(lost_per_tick=.3)):
            with self.assertRaises(ValueError):
                Window(A.weights, **bad)
        for bad in (-1, 4, True, .5):
            with self.assertRaises(ValueError):
                gain(B, bad)
        with self.assertRaises(ValueError):
            bellman(((),), 1)
        with self.assertRaises(ValueError):
            case(((A,),), -1)


if __name__ == "__main__":
    unittest.main()
