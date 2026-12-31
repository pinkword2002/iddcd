"""Exact finite checks. No execution of the candidate."""
import unittest

import audit224_scope as d


class ComplementChecks(unittest.TestCase):
    def test_imbalance(self):
        x = d.comparison([(0, [0])]*9+[(1, [0])])
        self.assertGreater(x["gain"], 0)
        self.assertFalse(x["strictly_better"])
        self.assertEqual(x["keep"], x["observed"])
        y = d.comparison([(1, [1, 1]), (0, [0]), (0, [0, 1])])
        self.assertTrue(y["strictly_better"])
        self.assertEqual(y["observed"], .705)
        self.assertFalse(d.comparison([])["strictly_better"])
        with self.assertRaises(AssertionError):
            d.comparison([(1, [])])

    def test_filter(self):
        x = d.example()
        self.assertEqual(x["unconditional_team"], "-1/5")
        self.assertEqual(x["selective_team_unscaled"], "1/10")
        self.assertEqual(x["selective_joint_unscaled"], "1/5")

    def test_ties(self):
        item = dict(loss=d.comparison([(0, [0]), (1, [1])]), command=None,
                    command_before_vote=False, S_steps=0, n=2, physical=None)
        a = d.summary([item])
        self.assertEqual((a["equal"], a["beats"], a["commands"]), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
