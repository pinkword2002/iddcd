from copy import deepcopy
from unittest import TestCase
import confirm220 as c


class Evidence(TestCase):
    def setUp(self):
        self.x=c.Confirm('confirm',123)

    def witness(self,at,site,a,b):
        self.x.t=at
        self.x.change(site,a,b)

    def test_distinct_sites_only(self):
        self.witness(1,'a',0,1)
        self.witness(2,'a',0,1)
        self.witness(3,'b',1,0)
        self.witness(4,'c',0,2)
        self.assertEqual(max(self.x.warn),-1)
        self.witness(14,'d',0,1)
        self.assertEqual(self.x.warn,[14,14,-1,-1,-1])
        self.assertEqual(self.x.cut,[2,2,-1,-1,-1])

    def test_freshness_and_repeat(self):
        self.witness(1,'a',3,4)
        self.witness(14,'b',3,4)
        self.assertEqual(max(self.x.warn),-1)
        self.witness(15,'b',4,4)
        self.witness(16,'c',3,4)
        self.assertEqual(max(self.x.warn),-1)
        self.witness(17,'d',3,4)
        self.witness(18,'e',3,4)
        self.assertEqual(self.x.warn[3:], [18,18])
        self.assertEqual(self.x.cut[3:], [17,17])


class Histories(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job = (2204544,1234)
        cls.row = c.simulate(cls.job)
        cls.q = c.summarize([cls.row],[cls.job],reps=128)

    def test_budget_and_trigger(self):
        self.assertEqual(self.q['family'],81)
        self.assertEqual(self.q['actions'],34560)
        self.assertEqual(len(c.jobs())*self.q['actions'],3317760)
        self.assertEqual(self.q['means']['stable']['confirm']['masked_ticks'],0)
        self.assertGreater(self.q['means']['exchange']['confirm']['confirmed'],0)

    def test_reject_future_mask(self):
        row=deepcopy(self.row)
        row['cases']['stable']['confirm']['masks'][40]=1
        with self.assertRaises(AssertionError):
            c.verify(row,self.job)

    def test_mixed_size(self):
        _,ticks=c.schedule(self.job[0],'mixed')
        initial=ticks[0][2]
        changed=[sum(x!=y for x,y in zip(ticks[216+b*80][2],initial)) for b in range(20)]
        self.assertEqual(sorted(changed),sorted([0,2,4,6,8]*4))

    def test_original_arms_unchanged(self):
        for m in ('adaptive220','local'):
            self.assertEqual(self.row['cases']['exchange'][m],
                             c.w.path(*self.job,'exchange',m))
        self.assertIsNot(c.w.WarningProbe,c.Confirm)
