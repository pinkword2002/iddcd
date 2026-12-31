import unittest
from copy import deepcopy
import threshold220 as t
from bench220 import trial


class Thresholds(unittest.TestCase):
    def test_discrete_thresholds_and_area(self):
        z = t.summarize_path([.1,.60,.70,.75,.80,.90,1.])
        self.assertEqual([z[k] for k in t.KEYS[:-1]], [6/7,5/7,4/7,3/7,2/7])
        self.assertAlmostEqual(z['area'], 1.75/7)

    def test_consistency_and_tamper_check(self):
        jobs = [(2204565,s,111,96) for s in ('clean','switch','burst','outage','patch')]
        rows = [t.reconstruct((trial(j,t.ARMS),j)) for j in jobs]
        x = t.summarize(rows,jobs,64)
        self.assertEqual(x['steps_checked'],5*96*5)
        self.assertEqual(sum(map(len,x['comparisons'].values())),24)
        bad = deepcopy(rows)
        bad[2]['table']['adaptive220']['area']=1.
        with self.assertRaises(AssertionError):
            t.summarize(bad,jobs,64)


if __name__=='__main__':
    unittest.main()
