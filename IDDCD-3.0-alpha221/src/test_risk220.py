import unittest
from random import Random
from math import fsum
from statistics import fmean
import risk220 as r
from bench220 import trial


class Floors(unittest.TestCase):
    def test_available_action_minimum(self):
        rng = Random(61)
        for scene in ('outage','patch','switch','burst','clean'):
            state, ticks = r.calendar(2204559, scene, 402)
            lower = state[1]
            for i,x in enumerate(ticks):
                site, _, cool, key = state
                legal = [abs(key)] if key else range(7 if cool[site]<=i else 4)
                options = [r.physical(state, x, i, a, b) for a in legal for b in (0, 217)]
                c = r.conditional(state, x, i)
                self.assertEqual(c, min(q[2] for q in options))
                state = rng.choice(options)[0]
                lower = r.relaxed(lower, x)
                self.assertLessEqual(int(max(lower)>=.75), c)
                self.assertTrue(all(u <= v for u,v in zip(lower, state[1])))

    def test_tail_reestimated_with_ties(self):
        blocks = [[1]*5, [9]*5, [0]*5, [10]*5]
        mean, z = r.tail(blocks, [(0, 0, 0, 2), (0, 1, 1, 2), (3, 3, 3, 3)])
        self.assertEqual((mean,z), (10., [1., 9., 10.]))
        with self.assertRaises(AssertionError):
            r.tail(blocks[:3], [])

    def test_paired_closure(self):
        roster = [(k, s, 7, 96) for k in (2204559,2204560)
                  for s in ('clean','switch','burst','outage','patch')]
        rows = [r.trial((trial(j, r.EXT), j)) for j in roster]
        stats = r.summarize(rows, roster, 64)
        for z in stats['comparisons'].values():
            self.assertAlmostEqual(z['severe']['mean'], z['state']['mean'] + z['immediate']['mean'])
        self.assertEqual(stats['steps_checked'], 3840)
        rows[0]['arms'][r.EXT[0]]['state'] -= .1
        with self.assertRaises(AssertionError):
            r.summarize(rows, roster, 64)


if __name__ == '__main__':
    unittest.main()
