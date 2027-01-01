from collections import Counter
import unittest
import regimes219 as u


class MatchedFailures(unittest.TestCase):
    def test_exposure_balance_and_synchrony(self):
        for seed in (2194571,2194572):
            schedules=u.design(seed)
            u.verify_design(schedules)
            for v in schedules:
                self.assertFalse(any(v[:160]))
                self.assertEqual(Counter(s for tick in v for s in tick),{i:400 for i in range(20)})
            bad=[list(v) for v in schedules]
            bad[0][160]=()
            with self.assertRaises(AssertionError):
                u.verify_design(bad)

    def test_spatial_temporal_interaction(self):
        stats=u.effect([-4,-2,-2,0])
        self.assertEqual(stats["interaction"],0)
        self.assertEqual(stats["local_interaction"],-2)
        self.assertEqual(u.effect([1,-1])["interaction"],2)

    def test_replayed_warmup(self):
        same=set()
        for condition in ("local_block","all_shuffle"):
            trial=u.trial((2194573,condition,1234,1760))
            row=u.check_row(trial)
            same.add(row["metrics"]["adaptive219"]["warm"])
            self.assertEqual(row["metrics"]["passive219"]["cross"],0)
            self.assertEqual(row["metrics"]["passive218"]["cross"],0)
        self.assertEqual(len(same),1)
