"""Cross-validation on invented ledgers, plus failure- and isolation-oriented fixtures."""
from dataclasses import replace
from unittest import TestCase,main
from unittest.mock import patch
import json

from calibration221 import Calibrated221,Rates221,shrink
from decompose221 import Rates,before
from belief221 import Field221
from mind221 import Individual221
from world221 import World221
from test_independent_stats221 import series
import independent_stats221 as independent
import statistics221 as reports
from extra221 import assignments
from calibrate221 import specs
from bench221 import tasks,STUDY


class Numerical(TestCase):
    def test_two_implementations_agree_including_diagnostics(self):
        independent.check_plan()
        for stage,plan in independent.PLANS.items():
            small=replace(plan,count=4)
            texts=list(series(small))
            data=independent.read_cohort(iter(texts),small)
            check,approx=independent.analyze(small,data,"a"*64,47)
            self.assertEqual(approx,[])
            batch={}
            for line in texts:
                v=json.loads(line)
                batch.setdefault(v["seed"],{})[v["case"]]=v["arms"]
            for label,expect in check["description"].items():
                cases=(plan.scenes if label=="all" else
                       plan.scenes[:8] if label=="factor" else [label])
                independent.compare(reports.describe(batch,cases,plan.arms),expect,label)
            with patch.object(reports,"REPS",47):
                for name,stats in reports.families(stage,batch).items():
                    actual=[reports.infer(t) for t in stats]
                    independent.compare(actual,check["families"][name]["cells"],stage+"/"+name)

    def test_seed_partition(self):
        used=set()
        for stage in STUDY:
            values=tasks(stage)
            seeds={r[0] for r in values}
            self.assertFalse(seeds&used)
            self.assertEqual(len(seeds),STUDY[stage][1])
            self.assertEqual(len({(r[0],r[2]) for r in values}),len(seeds))
            used.update(seeds)
        for tag in ("observer","fork","opening"):
            v=assignments(tag)
            seeds={k for k,z in v}
            self.assertFalse(seeds&used)
            used.update(seeds)
        history=list(specs())
        self.assertFalse({x[0] for x in history}&used)
        self.assertEqual(5*sum(x[-1] for x in history),44_467_200)

    def test_zero_contrast_and_missing_rate(self):
        self.assertIsNone(reports.ratio(1,0))
        with patch.object(reports,"REPS",31):
            q=reports.infer(("a","b","S",[1,-1,0,0],129,3,0.,True,"superior",5))
            self.assertEqual((q["lower"],q["higher"],q["equal"],q["mean"]),(1,1,2,0.))
            self.assertFalse(q["passed"])
            tie=reports.infer(("a","b","S",[0,0,0,0],129,3,0.,False,"limit",1))
            self.assertTrue(tie["passed"])
            self.assertFalse(tie["improved"])


class Provenance(TestCase):
    def test_identical_history_can_support_opposite_truths(self):
        f,g=Field221(),Field221()
        left,a=before(f,1)
        right,b=before(g,1)
        self.assertEqual((left,a),(right,b))
        self.assertEqual(f.occasion.signals,g.occasion.signals)
        for x,table,role in ((f,a,0),(g,b,1)):
            table[2]=(role,.44,103,2)
            x.observe(104,2,1,role,table,"adaptive221")
        self.assertNotEqual(f.occasion.signals,g.occasion.signals)

    def test_signed_rates_are_empirical(self):
        q=Rates()
        self.assertEqual(q.predict(0),(.5,.5))
        for i in range(80):
            q.update(i%2,1-i%2)
        self.assertGreater(q.predict(0)[1],.85)
        self.assertLess(q.predict(1)[1],.15)
        self.assertAlmostEqual(q.predict(0)[0],.5,delta=.02)

    def test_no_double_counting_and_third_category(self):
        rates=Rates221()
        g=(False,True,1)
        a=(g,2)
        b=(g,3)
        p=((.8,.2,0.),)*3
        rates.settle(a,p,2)
        self.assertEqual(rates.weights(a),((0.,0.,1.),(0.,0.,1.)))
        self.assertEqual(rates.weights(b),((0.,0.,1.),(0.,0.,.25)))
        rates.settle(b,p,1)
        pool,local=rates.weights(a)
        self.assertEqual(pool,(0.,1.,.96))
        self.assertEqual(local,(0.,.25,.96))
        for prior in (0.,.5,1.):
            self.assertAlmostEqual(sum(shrink(prior,local)),1.)
        self.assertEqual((rates.bound,rates.n,rates.third),(5,2,1))

    def test_same_history_predictions_precede_labels(self):
        w=World221(32100094,"wide48")
        a=Individual221(714,stream=77)
        b=Calibrated221("adaptive221",77)
        for step in range(720):
            d=w.gaps
            c=a.decide(w.public,d)
            self.assertEqual(c,b.decide(w.public,d))
            self.assertEqual(a.trace221,b.trace221)
            n=b.frequencies.n
            target=w.public.site in b._pred
            r=w.step(c,a.last["tokens"])
            a.receive(r); b.receive(r)
            self.assertEqual(n+int(target and any(r.intake)),b.frequencies.n)
            self.assertEqual(a.wm.service,b.wm.service)
        self.assertGreater(b.frequencies.n,0)


class Arrival(TestCase):
    def test_rating_uses_destination_time_not_current_time(self):
        from types import SimpleNamespace
        from urgency221 import score
        calendar=[SimpleNamespace(law={"candidate":(k,)}) for k in (0,0,1)]
        votes=[("candidate",0,2),("candidate",0,1),(None,None,0)]
        self.assertEqual(score(votes,0,calendar),"WC?")
        self.assertEqual(score(None,0,calendar),"---")
        with self.assertRaises(AssertionError):
            score(votes,1,calendar)

    def test_contrast_counts_differ_from_all_wrong_proposals(self):
        from urgency221 import totals,SPAN
        table={"WWW":SPAN-9,"?W?":3,"CWC":2,"CCC":1,"WCC":1,"---":2}
        cell=dict(counts=table,switched={"?W?":3,"CWC":2})
        data=totals([dict(scenes={"case":cell})],["case"])
        self.assertEqual(data["changed"],5)
        self.assertEqual(data["P"]["new"],5)
        self.assertEqual(data["B"]["new"],0)
        self.assertEqual(data["N"]["W"]-data["P"]["W"],-4)
        self.assertEqual(data["P"]["W"]-data["B"]["W"],5)
        self.assertEqual(data["B"]["C"]-data["P"]["C"],2)
        self.assertEqual(data["unranked"],2)


if __name__=="__main__":
    main()

