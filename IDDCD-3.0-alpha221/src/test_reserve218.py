"""Development-only checks. The independent oracle zeroes used only in proposal."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import reserve218 as r


class ReserveMask(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job=(2180800,"patch",2180801,False)
        cls.row=r.trajectory(*cls.job[:3],512)

    def test_sources_and_credit(self):
        r.check_lock()
        r.validate(self.row,self.job,512)
        x=self.row["stats"]
        self.assertGreater(sum(x["positive"]),0)
        self.assertGreater(x["credit"],0.)
        self.assertGreater(self.row["result"]["cost_sum"],0.)
        self.assertGreater(self.row["result"]["reads"],0)
        self.assertGreater(self.row["result"]["timing"]["probability_shift"],0.)

    def test_price_restored_on_rejection(self):
        a=r.Timing218()
        a.credit_price=.018
        method=r.Timing218.proposal
        with self.assertRaises(ValueError):
            with r.mask_reserve():
                a.proposal(start=1,origin=0,target=1,deadline=2,ordinary=2,route="near",
                           distance=1,planned=1,bid=.2,best=.4,label="local",strategy="economy",
                           uncertainty=.5,used=4,mode=r.bench.OWN)
        self.assertEqual(a.credit_price,.018)
        self.assertIs(method,r.Timing218.proposal)

    def test_entire_trajectory_via_independent_input(self):
        proposal=r.Timing218.proposal
        def oracle(a,**kw):
            return proposal(a,**dict(kw,used=0))
        with patch.object(r.Timing218,"proposal",oracle):
            got=r.bench.trajectory(2180800,"patch",r.bench.OWN,2180801,512)
        self.assertEqual(got,self.row["result"])

    def test_no_offer_no_change_and_patch_closed(self):
        method=r.Timing218.proposal
        before=r.bench.trajectory(2180802,"clean",r.bench.OWN,2180803,128)
        after=r.trajectory(2180802,"clean",2180803,128)
        self.assertEqual(sum(after["stats"]["offers"]),0)
        self.assertEqual(before,after["result"])
        self.assertIs(method,r.Timing218.proposal)

    def test_corrupted_ledger_or_wrong_pair_is_rejected(self):
        bad=deepcopy(self.row)
        bad["stats"]["positive"][0]+=1
        with self.assertRaises(AssertionError):
            r.validate(bad,self.job,512)
        with self.assertRaises(AssertionError):
            r.validate(self.row,(2180800,"patch",2180802),512)

    def test_paired_cluster_and_sign(self):
        # Two entire seeds each with five scenes. The endpoints must be the
        # seed means, not the extreme outcomes of the individual scenes.
        a=dict(gap=.25,high=100,longest=60)
        b=dict(gap=.5,high=0,longest=35)
        z=dict(gap=.5,high=100,longest=35)
        pairs=([(a,z)]+[(b,z)]*4)*2
        q=r.paired(pairs,10000,2180804,reps=400)
        self.assertEqual(q["gap"]["ci"],[-.05,-.05])
        self.assertEqual(q["severe"]["mean"],-.008)
        self.assertEqual(q["longest"]["mean"],5.)
        self.assertTrue(all(x["passed"] for x in q.values()))
        self.assertFalse(r.paired([(a,a)]*10,1024,2180805,400)["gap"]["passed"])
        with self.assertRaises(AssertionError):
            r.paired(pairs[:-1],10000,2180806,400)


if __name__=="__main__":
    unittest.main()
