"""Pre-study falsification tests. Use only engineering or development histories."""
from copy import deepcopy
import unittest
import reopen220 as r


class Reopening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job = (2200004, 'switch', 45, 228)
        cls.steps = 512
        cls.row = r.simulate(cls.job, cls.steps)

    def test_sample(self):
        self.assertEqual(len(r.jobs()), 480)
        self.assertEqual((r.jobs()[0][0], r.jobs()[-1][0]), (2202000, 2202095))
        xs = r.verify_path(self.row, self.job, self.steps)
        self.assertTrue(any(x['selected'] for x in xs))
        self.assertTrue(any(not x['allowed'] for x in xs))
        self.assertTrue(any(x.get('order') for x in xs))
        self.assertEqual({True, False}, {x['changed'] for x in xs if x['selected']})

    def test_eligibility_and_forecast(self):
        for k in ('t', 'q', 'until', 'site', 'age'):
            bad = deepcopy(self.row)
            bad['starts'][0][k] += 1
            with self.assertRaises(AssertionError):
                r.verify_path(bad, self.job, self.steps)
        bad = deepcopy(self.row)
        bad['starts'].pop(0)
        with self.assertRaises(AssertionError):
            r.verify_path(bad, self.job, self.steps)

    def test_corrupt_branch(self):
        bad = deepcopy(self.row)
        x = next(x for x in bad['starts'] if 'admit' in x)
        x['admit' if x['allowed'] else 'block'][0] ^= 1
        with self.assertRaises(AssertionError):
            r.verify_path(bad, self.job, self.steps)

    def test_no_support_and_unequal_seed_sizes(self):
        val = r.estimate([], [1, 2], [(0, 1)])
        self.assertIsNone(val['mean'])
        pairs = [({'seed': 1}, 1.), ({'seed': 2}, -1.), ({'seed': 2}, -1.)]
        val = r.estimate(pairs, [1, 2], [(0, 1), (1, 0)])
        self.assertAlmostEqual(val['mean'], -1/3)
        self.assertEqual(val['interval'], [-1/3]*2)
        self.assertIsNone(r.estimate(pairs[:1], [1, 2], [(1, 1)])['interval'])

    def test_current_rule_decomposition(self):
        z = r.summarize([self.row], [self.job], self.steps, 64)
        v = {k: x['mean'] for k, x in z['estimates'].items()}
        self.assertAlmostEqual(v['all_D'], v['block_all_minus_rule']-v['admit_all_minus_rule'])
        self.assertEqual(len(v), 13)
        self.assertEqual(z['totals']['fixed_orders'], 2*z['totals']['eligible'])


if __name__ == '__main__':
    unittest.main()
