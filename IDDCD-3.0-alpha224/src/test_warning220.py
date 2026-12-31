from copy import deepcopy
from unittest import TestCase

import warning220 as w


class Warning(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job=(2204531,780)
        cls.row=w.simulate(cls.job)
        cls.stats=w.verify(cls.row,cls.job)

    def test_blind_until_contradiction(self):
        for name,t in self.stats.items():
            if name=='stable':
                self.assertTrue(all(x['surprises']==x['masked_ticks']==0 for x in t.values()))
            else:
                self.assertFalse(t['adaptive220']['masked_ticks'])
                self.assertTrue(t['local']['masked_ticks'] and t['global']['masked_ticks'])

    def test_invalid_mask(self):
        row=deepcopy(self.row)
        row['cases']['cycle']['local']['masks'][199]=1
        with self.assertRaises(AssertionError):
            w.verify(row,self.job)

    def test_contradiction_scope(self):
        for case,n in (('stable',0),('exchange',8),('isolated',2),('cycle',12)):
            _,ticks=w.schedule(self.job[0],case)
            before=ticks[0][2]
            for i in (0,1,7,19):
                j=192+i*80+24
                self.assertEqual(ticks[j-1][2],before)
                self.assertEqual(ticks[j+32][2],before)
                self.assertEqual(sum(a!=b for a,b in zip(ticks[j][2],before)),n)

    def test_all_contrasts(self):
        q=w.summarize([self.row],[self.job],128)
        self.assertEqual(q['actions'],28800)
        self.assertEqual(len(w.jobs()),64)
        self.assertEqual(q['family'],51)
