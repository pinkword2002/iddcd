"""Executable falsification checks of the supplementary scheduler on development seeds."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import delay218 as d


class WaitStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows={m:d.trajectory(2180640,"patch",m,512) for m in d.ARMS}

    def test_six_policies_and_physical_deadlines(self):
        d.sources()
        for m,row in self.rows.items():
            d.validate(row)
            self.assertLessEqual(row["costs"]["peak_checks"],4)
            self.assertEqual(row["evidence"][0][0],0)
            self.assertLessEqual(row["supplied"],row["completed"])
            if m!=d.MAIN:
                self.assertEqual(row["costs"]["reads"],0)
        self.assertGreater(self.rows["now"]["completed"],0)
        self.assertEqual(self.rows["never"]["costs"]["launch"],0)

    def test_delayed_reconsideration_is_real(self):
        x=d.decode(self.rows["wait2"])
        states={r["outcome"] for r in x}
        self.assertTrue({"cancel","launch","occupied","lost"}<=states)
        for r in x:
            self.assertEqual(r["choice"],2)
            self.assertEqual(r["first"]<=2,r["outcome"]=="cancel")
            if r["outcome"]!="launch":
                self.assertFalse(r["verified"] or r["served"])
        self.assertTrue(any(r["same_due"] for r in x))
        self.assertFalse(any(r["outcome"]=="cancel" for r in d.decode(self.rows["wait1"])))

    def test_online_choice_has_support_and_updates(self):
        rows=d.decode(self.rows[d.LEARN])
        self.assertEqual({r["choice"] for r in rows},set(range(4)))
        self.assertEqual(rows[0]["p"],.25)
        self.assertTrue(all(.10<=r["p"]<=.70 for r in rows))
        self.assertTrue(any(abs(r["p"]-.25)>.001 for r in rows))
        tamper=deepcopy(self.rows[d.LEARN])
        tamper["windows"][0][d.FIELDS.index("p")]=.26
        with self.assertRaises(AssertionError):
            d.validate(tamper)

    def test_unreached_target_cannot_be_credited(self):
        tamper=deepcopy(self.rows["wait2"])
        x=next(r for r in tamper["windows"] if r[d.FIELDS.index("outcome")]=="lost")
        x[d.FIELDS.index("verified")]=True
        with self.assertRaises(AssertionError):
            d.validate(tamper)

    def test_first_plan_has_a_common_history(self):
        agents=[(d.Schedule(m,2180840),d.World217(2180640,"patch")) for m in d.ARMS[:-1]]
        for _ in range(512):
            acts=[a.decide(w.public,w.gaps) for a,w in agents]
            if agents[0][0].delay_window:
                plans=[a.delay_window for a,w in agents]
                keys=("start","origin","target","initial","deadline","same_initial","urgent")
                self.assertEqual(len({tuple(x[k] for k in keys) for x in plans}),1)
                self.assertEqual({x["choice"] for x in plans[1:]},set(range(4)))
                for a,w in agents:
                    state=deepcopy(a.delay_window)
                    coin=a.delay_choices.getstate()
                    a.decide(w.public,w.gaps)
                    self.assertEqual(a.delay_window,state)
                    self.assertEqual(a.delay_choices.getstate(),coin)
                return
            self.assertEqual(len(set(acts)),1)
            for (a,w),cmd in zip(agents,acts):
                a.receive(w.step(cmd,a.last["tokens"]))
        self.fail("no development opportunity")

    def test_partial_window_is_not_training_data(self):
        row=self.rows[d.LEARN]
        start=row["windows"][0][0]
        partial=d.trajectory(2180640,"patch",d.LEARN,start+6)
        d.validate(partial)
        self.assertEqual(partial["tail"][0],start)
        self.assertEqual(partial["windows"],[])
        settled=d.trajectory(2180640,"patch",d.LEARN,start+7)
        self.assertEqual(settled["windows"],row["windows"][:1])
        self.assertIsNone(settled["tail"])

    def test_one_observation_does_not_impute_an_unexecuted_return(self):
        a=d.Schedule(d.LEARN,2180840)
        case=dict(initial=.50,mean_gap=.40,high_before=1,high=4,choice=2,
                  same_initial=False,urgent=False,p=.25,pred=(0.,)*4)
        a._learn(case)
        n,c,s,credit=a.delay_table[(False,False)]
        self.assertEqual(n,1)
        self.assertEqual(c,[0,0,1,0])
        self.assertAlmostEqual(s[2],.15)
        self.assertAlmostEqual(credit[2],.60)
        self.assertEqual(sum(credit),credit[2])
        self.assertEqual(a.distribution((True,True))[0],(.25,)*4)

    def test_paired_reconstruction_on_a_development_subset(self):
        rows=[r for key in (2180640,2180641) for r in
              (self.rows[m] if key==2180640 else d.trajectory(key,"patch",m,512) for m in d.ARMS)]
        with patch.multiple(d,SEEDS=(2180640,2180641),SCENES=("patch",),STEPS=512):
            result=d.summarize(rows)
            self.assertEqual(len(result["tests"]),5)
            self.assertEqual(result["steps"],6144)
            with self.assertRaises(AssertionError):
                d.summarize(rows[:-1])
            self.assertEqual(d.summarize(json.loads(json.dumps(rows))),result)


if __name__=="__main__":
    unittest.main()
