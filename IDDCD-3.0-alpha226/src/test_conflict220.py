"""Falsification checks for single-time interventions and their independent replay."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

import conflict220 as c
from mind220 import Individual220


def synthetic(gaps):
    """Plausible single-step accounting from all five starting at one."""
    return c.Totals(gaps,float(max(gaps)>=.75),tuple(1.-x for x in gaps),(0.,)*5,(0.,)*5)


class Contrasts(TestCase):
    def test_whole_seed_time_design(self):
        jobs = c.design()
        self.assertEqual(c.digest(c.HERE/"conflict_plan220.md"), c.PLAN)
        self.assertEqual(len(jobs),320)
        self.assertEqual(len(set(j[2] for j in jobs)),320)
        self.assertEqual(sum(len(j[3]) for j in jobs),39680)
        self.assertEqual(sum(len(j[3][::8]) for j in jobs),5120)
        for _,_,_,schedule in jobs:
            self.assertEqual([(x-1)//8 for x in schedule],list(range(124)))
            self.assertLessEqual(max(schedule)+c.H,c.STEPS)

    def test_ties_do_not_silently_pick_the_first(self):
        d = (1.,1.,.8,.77,.7)
        a = synthetic((.8,.2,.3,.3,.3))
        b = synthetic((.5,.7,.5,.5,.5))
        z = c.contrast(a,b,c.anchors(d))
        self.assertAlmostEqual(z["first"],-.3)
        self.assertAlmostEqual(z["F"],.1)
        self.assertAlmostEqual(z["O"],.2)
        self.assertAlmostEqual(z["D"],.16)
        self.assertTrue(z["flags"]["focus_up_one_tied_down"])
        self.assertEqual(z["S"],-1)

    def test_all_tied_no_fictitious_other_need(self):
        a,b = synthetic((.4,)*5), synthetic((.7,)*5)
        z = c.contrast(a,b,c.anchors((1.,)*5))
        self.assertIsNone(z["O"])
        self.assertEqual(z["F"],z["D"])
        self.assertEqual(c.describe([z])["others_n"],0)
        with patch.object(c,"SEEDS",(4,)):
            out=c.estimate({4:[z]},"O",[[0]])
            self.assertEqual(out["direction"],"undefined")
            self.assertIsNone(out["mean"])

    def test_paired_signs_can_change_with_unchanged_marginals(self):
        a = synthetic((.5,.8,.8,.8,.8))
        b = synthetic((.8,.1,.1,.1,.1))
        x = c.pairings(dict(plus=a,minus=a,plus2=b,minus2=b),(0,))
        for q in x["paired"]:
            self.assertEqual(q["F"],0)
            self.assertEqual(q["D"],0)
            self.assertFalse(any(q["flags"].values()))
        self.assertTrue(x["crossed"][0]["flags"]["focus_up_overall_down"])
        self.assertTrue(x["crossed"][1]["flags"]["overall_up_focus_down"])
        for key in c.OUTCOMES:
            self.assertEqual(sum(q[key] for q in x["crossed"]),0)

    def test_censoring_by_the_upper_cap(self):
        x = synthetic((1.,)*5)
        y = x._replace(fee=(.04,)*5,spill=(.04,)*5)
        z = c.contrast(y,x,(4,))
        self.assertEqual(z["D"],0.)
        self.assertAlmostEqual(z["parts"]["saved"]["F"],-.04)
        self.assertAlmostEqual(z["parts"]["spill"]["F"],.04)
        with self.assertRaisesRegex(AssertionError,"decomposition"):
            c.contrast(y._replace(spill=(.03,)*5),x,(4,))

    def test_weight_boundary_uses_the_number_of_tied_priorities(self):
        a = synthetic((.9,.9,.1,.1,.1))
        b = synthetic((.7,.7,.5,.5,.5))
        q = c.contrast(a,b,(0,1))
        z = c.preference(q,(0,1))
        self.assertGreater(q["D"],0)
        self.assertEqual(z["equal_weight"],.4)
        self.assertAlmostEqual(z["crossing"],2/3)
        self.assertAlmostEqual(z["worst_priority_gain"],-.2)
        self.assertAlmostEqual(z["best_priority_gain"],.16)
        none = c.preference(c.contrast(a,b,tuple(range(5))),tuple(range(5)))
        self.assertEqual(none["equal_weight"],1.)
        self.assertIsNone(none["crossing"])

    def test_seed_means_reweighted_by_eligible_starts(self):
        groups = {7:[dict(F=.9)],9:[dict(F=.1)]*3}
        with patch.object(c,"SEEDS",(7,9)):
            boot = [[0,0],[0,1],[1,0],[1,1]]
            z = c.estimate(groups,"F",boot)
            self.assertAlmostEqual(z["mean"],.3)
            self.assertTrue(z["interval"][0] < .3 < z["interval"][1])
            with self.assertRaisesRegex(AssertionError,"missing seed"):
                c.estimate({7:groups[7]},"F",boot)

    def test_registry_rejects_illegal_code_words(self):
        code = c.Code(6,256,3,19,20,20,1,1)
        self.assertEqual(c.unpack(c.pack(code)),code)
        for word in (2**32,-1,7,True,c.pack(code._replace(screen=0))):
            with self.assertRaises(AssertionError):
                c.unpack(word)


class Ledger(TestCase):
    # No evaluation seed is used to exercise the experimental controller.
    @classmethod
    def setUpClass(cls):
        config=patch.multiple(c,STEPS=160,SEEDS=(2210903,),SCENES=("patch",),REPS=500)
        config.start()
        cls.addClassCleanup(config.stop)
        cls.job = c.design()[0]
        cls.row = c.trial(cls.job)

    def test_reference_matches_an_unbranched_controller(self):
        seed,scene,stream,schedule = self.job
        a = Individual220(714,stream=stream)
        w = c.World217(seed,scene)
        idx = c.Log()
        for t in range(1,c.STEPS+1):
            idx.tick(a,w,mark=t in schedule)
        self.assertEqual(idx.data(),self.row["history"])

    def test_unselected_and_unchanged_starts_retained(self):
        stats=c.summarize([self.row])
        self.assertEqual(stats,json.loads(json.dumps(stats)))
        self.assertEqual(stats["counts"]["n"],16)
        self.assertEqual(stats["counts"]["replicated"],2)
        self.assertGreater(stats["counts"]["identical_physical_inputs"],0)
        self.assertEqual(stats["tables"]["12"]["tests"]["all"]["D"]["n"],16)
        self.assertEqual(stats["tables"]["32"]["pairing"]["crossed"]["n"],4)
        case = c.inspect(self.row,self.job,self.job[3][0])
        self.assertEqual(len(case["plus"]),32)
        self.assertEqual(case["plus"][0]["site"],case["minus"][0]["site"])

    def test_trigger_omission_and_false_attribution(self):
        row=deepcopy(self.row)
        row["pairs"].pop()
        with self.assertRaisesRegex(AssertionError,"time sampling"):
            list(c.forks(row,self.job))
        row=deepcopy(self.row)
        row["pairs"][0]["off"]["words"][0] |= 3<<30
        with self.assertRaisesRegex(AssertionError,"initial protection"):
            list(c.forks(row,self.job))

    def test_replayed_body_values_are_independently_checked(self):
        row=deepcopy(self.row)
        row["pairs"][0]["plus2"]["gaps"]="0"*64
        with self.assertRaisesRegex(AssertionError,"outcome ledger"):
            list(c.forks(row,self.job))
        row=deepcopy(self.row)
        row["history"]["p"][0]=1.
        with self.assertRaisesRegex(AssertionError,"coin"):
            list(c.forks(row,self.job))

    def test_branch_joins_real_prefix_budget(self):
        initial,ticks=c.calendar(self.job[0],self.job[1],160)
        raw=c.Code(6,0,0,initial[0],20,20,0,0)
        earlier=c.Step(raw,0.,None,None,None,None)
        record=dict(words=[c.pack(raw)],p=[],gaps="")
        with self.assertRaisesRegex(AssertionError,"rolling allowance"):
            c.walk(record,1,ticks,2,initial,[earlier,earlier],c.Random(6))

    def test_suppression_is_one_decision(self):
        a = Individual220(714,stream=245)
        w = c.World217(2210909,"switch")
        log=c.Log()
        log.tick(a,w,suppress=True,mark=True)
        self.assertFalse(a._suppress220)
        for _ in range(18):
            log.tick(a,w,mark=True)
            if a.trace220["screen"]:
                self.assertTrue(a.trace220["enabled"])
                break
        else:
            self.fail("no later route choice")
