import unittest,copy
import numpy as np
from iddcd12.pilot import deck,simulate,analyze,validate,design,TAG


class CardTask(unittest.TestCase):
    def test_schedule(self):
        for seed in [0,1,1234567,2**32-1]:
            a=deck(seed)
            for i in [0,9,18]:
                self.assertEqual(len(set((r['cost'],r['prob']) for r in a[i:i+9])),9)

    def test_equality(self):
        n=np.linspace(0,1,101)
        np.testing.assert_array_equal(design(n,n,'mixed'),design(n,n,'hidden_via'))

    def test_tamper(self):
        x=simulate(1)[0]
        self.assertEqual(validate(x),x)
        for k,bad in [('prob',99),('taps',5),('rating',11),('round',False),('other',10)]:
            cp=copy.deepcopy(x)
            cp['records'][0][k]=bad
            self.assertRaises(ValueError,validate,cp)
        self.assertRaises(ValueError,analyze,[x,x])

    def test_quit(self):
        d=deck(1)[0]
        d.pop('cue')
        d.update(round=1,taps=0,action='stop_before_offer',rating=None)
        s=analyze([dict(protocol=TAG,seed=1,records=[d],ending='early')])
        self.assertEqual((s['early'],s['total']['decisions']),(1,0))
        self.assertNotIn('models',s)

    def test_no_variability(self):
        sessions=simulate(20)
        for s in sessions:
            for r in s['records']:r['rating']=5
        self.assertNotIn('models',analyze(sessions))

    def test_mixed_versus_unmeasured(self):
        rep=analyze(simulate())
        self.assertEqual(rep['total']['decisions'],4243)
        for v in rep['models'].values():
            self.assertEqual(v['contrasts']['mixed-hidden_via']['mean'],0.)
