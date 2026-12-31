"""Sanity checks for the independent evaluator. No archived scores are imported."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import audit217 as review
from prev212 import Habitat212


class Exposure217(TestCase):
    def test_matched_marginals_and_spatial_opposition(self):
        k = 2178403
        w = Habitat212(k,"pristine")
        left,right = [review.schedule(k,l,w.law) for l in review.LINES]
        self.assertEqual(left,review.schedule(k,review.LINES[0],w.law))
        self.assertEqual(len(left),1152)
        self.assertEqual(len(right),1152)
        for start in (192,480,768):
            for n in range(start,start+192,48):
                l,g = left[n:n+48],right[n:n+48]
                if l[0][0]=="global":
                    g,l = l,g
                self.assertEqual({tag for tag,_ in l},{"local"})
                self.assertEqual({tag for tag,_ in g},{"global"})
                self.assertEqual(len({x for _,x in l}),2)
                self.assertEqual(len({x for _,x in g}),2)
                self.assertEqual({len(x) for _,x in l},{10})
                self.assertEqual({len(x) for _,x in g},{0,20})
                for s in w.law:
                    self.assertEqual(sum(s in m for _,m in l),24)
                    self.assertEqual(sum(s in m for _,m in g),24)
                for j in range(5):
                    self.assertEqual(sum(w.law[x][0]==j for x in l[0][1]),2)
        for x,y in zip(left,right,strict=True):
            if x[0] in ("open","recover"):
                self.assertEqual(x,y)
                self.assertFalse(x[1])

    def test_unobserved_difference(self):
        w = Habitat212(2178404,"pristine")
        keys = (w.law[w.site][1]+4,5-w.law[w.site][1])
        for key in keys:
            local,common = deepcopy(w),deepcopy(w)
            exposed = frozenset([w.site])
            r = review.masked_step(local,key,0,exposed)
            b = review.masked_step(common,key,0,review.ALL)
            self.assertEqual(r,b)
            self.assertFalse(any(r.intake))
            self.assertEqual(local.public,common.public)
            self.assertTrue(review.fork_service(local,exposed))
            self.assertFalse(review.fork_service(common,review.ALL))
            self.assertEqual(local.t,1)
            self.assertEqual(w.t,0)
            self.assertTrue(w.public.ready)

    def test_billing_replay(self):
        q = review.protocol(2178405,"adaptive216",128)
        self.assertGreater(q["rejected_packets"],0)
        self.assertEqual(q.get("normal",0)+q.get("familiar",0)+q.get("direct",0),128)
        self.assertLessEqual(q["peak_paid"],2)
        self.assertLessEqual(q["peak_reads"],10)
        q = review.twin(2178406,"adaptive216")
        self.assertEqual(q["other_site_can_serve"],[True,False])
        self.assertLessEqual(q["first_double_miss"],q["identical_decisions_through"])

    def test_wrong_accounting_rejected(self):
        w = Habitat212(2178407,"pristine")
        o,d,drift = w.public,w.gaps,w.rates
        r = w.step(1,12)
        review.check_fee(o,d,drift,1,12,r,1)
        for a,b in ((1,11),(2,12),(1,13)):
            with self.assertRaises(AssertionError):
                review.check_fee(o,d,drift,a,b,r,1)

    def test_seed_as_unit(self):
        # A paired difference with opposite signs on the two lines must
        # cancel before bootstrapping. Otherwise a fictitious variance remains.
        seeds = (1,2,3,4)
        def example(amount):
            x = dict(high=0,gap_sum=amount*288,ticks=288,deliveries=0,immediate=0,double_miss=0)
            return dict(localization={"local":{},"global":{}},stages={s:x.copy() for s in review.STAGES},gap=amount,severe=0,
                        longest=0,first_relief=3,immediate=0,calls=0,tokens=0,reads=0,paid=0,
                        expanded=0,valued=0,peak_reads=0,peak_paid=0,recovery=[])
        rows = []
        for k in seeds:
            z = {line:{arm:example(.5) for arm in review.ARMS} for line in review.LINES}
            z["LGL"]["adaptive217"] = example(.5+k/16)
            z["GLG"]["adaptive217"] = example(.5-k/16)
            rows.append(dict(seed=k,pairs=z))
        with patch.object(review,"SEEDS",seeds),patch.object(review,"REPS",300):
            report = review.summarize(rows)
            for v in report["paired"].values():
                self.assertEqual(v["gap"]["interval"],[0.,0.])
                self.assertFalse(v["joint"])
            with self.assertRaises(AssertionError):
                review.summarize(rows[:-1])

    def test_distinguish_retraction_from_correction(self):
        first,other = list(review.SITES212)[:2]
        z = review.Localization()
        pending = None
        for n,last in ((2,"unknown"),(5,"local"),(8,"global")):
            pending = z.observe(n,"local",{first},first,True,True,pending,"global")
            pending = z.observe(n+1,"local",{first},other,False,True,pending,"global")
            pending = z.observe(n+2,"local",{first},other,False,False,pending,last)
        # A pair closing at a block boundary must remain in the denominator.
        pending = z.observe(24,"local",{first},first,True,True,pending,"global")
        pending = z.observe(25,"local",{first},other,False,True,pending,"local")
        self.assertIsNone(pending)
        table = z.finish()["local"]
        self.assertEqual(table["starts"],4)
        self.assertEqual(table["no_other"],1)
        self.assertEqual(table["corrected"],1)
        self.assertEqual(table["withdrawn_only"],1)
        self.assertEqual(table["retained_error"],1)

    def test_real_credit_and_first_alias(self):
        q = review.protocol(2178411,steps=288)
        self.assertIn(q["first"]-q["closed"],(0,1))
        self.assertGreater(q.get("graded_recall",0)+q.get("graded_cross",0),0)
        self.assertEqual(sum(q.get("graded_"+k,0) for k in ("recall","cross"))+q["outstanding"],
                         sum(q.get("offered_"+k,0) for k in ("recall","cross")))
        twin = review.twin(2178412)
        self.assertEqual(twin["other_site_can_serve"],[True,False])
        t = twin["first_double_miss"]
        self.assertEqual([row[t] for row in twin["calls"]],["unknown","unknown"])

    def test_unearned_evidence_detected(self):
        from scope217 import Scope217
        true = Scope217.report
        def tamper(self,t,site):
            v = true(self,t,site)
            return dict(v,observed=v["observed"]+1)
        with patch.object(Scope217,"report",tamper):
            with self.assertRaisesRegex(AssertionError,"unearned or unfounded evidence"):
                review.protocol(2178413,steps=2)

    def test_incorrect_delayed_credit_detected(self):
        from benefit217 import Benefit217
        true = Benefit217.receive
        def alter(self,t,gaps):
            r = true(self,t,gaps)
            if r is not None:
                r["gamma"] += .012
            return r
        with patch.object(Benefit217,"receive",alter):
            with self.assertRaisesRegex(AssertionError,"credit for unobserved outcome"):
                review.protocol(2178411,steps=288)
