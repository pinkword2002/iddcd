"""Development-only tests for the matched prediction boundary."""
from copy import deepcopy
from itertools import product
import json
from statistics import fmean
from unittest import TestCase, main
from unittest.mock import patch

import limit218 as study


class Boundary(TestCase):
    def test_oracle_is_lower_envelope(self):
        candidates = (0.,1/3,.5,2/3,1.)
        for labels in product((0,1),repeat=3):
            a = study.floor_loss(labels,(0,0,0))
            b = study.floor_loss(labels,(0,1,1))
            self.assertAlmostEqual(a,min(fmean((v-y)**2 for y in labels)
                                         for v in candidates))
            self.assertAlmostEqual(b,min(fmean((v-y)**2 for v,y in zip((x,z,z),labels))
                                         for x,z in product(candidates,repeat=2)))
            self.assertLessEqual(b,a+1e-15)
        self.assertAlmostEqual(study.floor_loss((1,1,0),(0,0,0)),2/9)
        self.assertAlmostEqual(study.floor_loss((1,1,0),(0,1,1)),1/6)

    def test_one_real_failed_move_only(self):
        cdf=(0.,.31,.57,.84,.96,.99)
        for h in range(2,7):
            for a in range(7):
                self.assertEqual(study.revise(cdf,h,a,0,0),cdf[h-2 if a in (1,2,3) else h-1])
                self.assertEqual(study.revise(cdf,h,a,0,1),cdf[h-1])

    def test_one_step_and_deadline_minus_one_gates_can_coincide(self):
        # Development intervention fixes the deadline only, with no fabricated receipt.
        with patch("mind218.horizon",return_value=2):
            demo=study.experiment(2188554)
        self.assertTrue(demo["opportunities"])
        for row in demo["opportunities"]:
            out=study.analyze(row)
            self.assertEqual(out["h"],2)
            self.assertEqual(row["paths"]["brief"],row["paths"]["sustained"])
            self.assertEqual(out["labels"][1:],[0,0])
            self.assertEqual(out["post"],0.)

    def test_predeclared_plan_digest(self):
        study.sources()


class Triples(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo=study.experiment(2188553)

    def test_matched_receipts_and_clocks(self):
        rows=self.demo["opportunities"]
        self.assertGreater(len(rows),0)
        self.assertTrue(any(not row["chosen"] for row in rows))
        for row in rows:
            paths=list(row["paths"].values())
            self.assertEqual(len({b["actions"][0] for b in paths}),1)
            self.assertEqual(paths[1]["first_receipt"],paths[2]["first_receipt"])
            self.assertEqual(len({b["expenses"][0] for b in paths}),1)
            result=study.analyze(row)
            self.assertEqual(result["labels"][-1],0)
            self.assertEqual(result["hits"][-1],0)
            self.assertEqual(result["delta"][0],0.)

    def test_reject_changed_prefix_or_prediction(self):
        for which in ("forecast","shared","action","expense","sites","clock"):
            row=deepcopy(self.demo["opportunities"][0])
            a=row["paths"]["sustained"]
            if which=="forecast":
                a["updated"]+=.001
            elif which=="shared":
                a["first_receipt"]="unmatched"
            elif which=="action":
                a["actions"]=str((int(a["actions"][0])+1)%7)+a["actions"][1:]
            elif which=="expense":
                a["expenses"][0]+=.01
            elif which=="sites":
                a["sites"][1]+=1
            elif which=="clock":
                a["closed"]=a["closed"][:-1]
            with self.subTest(which=which),self.assertRaises(AssertionError):
                study.analyze(row)

    def test_no_missing_invitation_or_sampling_drift(self):
        saved=json.loads(json.dumps(self.demo,sort_keys=True))
        result=study.summarize([saved],(2188553,),400)
        self.assertEqual(result["n"]+result["empty"],24)
        self.assertEqual(result["extra_steps"],3*sum(x["deadline"] for x in saved["opportunities"]))
        self.assertLessEqual(result["irreducible_after"],result["irreducible_before"])
        self.assertEqual(result["metrics"]["open"]["interval"],[0.,0.])
        bad=deepcopy(saved)
        bad["opportunities"].pop()
        with self.assertRaises(AssertionError):
            study.summarize([bad],(2188553,),200)

    def test_ratio_weighting_when_seed_counts_differ(self):
        # Construct a second mathematical ledger in memory from a subset, never as study data.
        a,b=deepcopy(self.demo),deepcopy(self.demo)
        b["seed"]=2188555
        b["opportunities"]=b["opportunities"][:1]
        b["offers"]=[b["opportunities"][0]["tick"]]
        b["totals"]["offers"]=1
        report=study.summarize([a,b],(a["seed"],b["seed"]),300)
        groups=[study.analyze(x) for d in (a,b) for x in d["opportunities"]]
        target=fmean(k for row in groups for k in row["delta"])
        self.assertAlmostEqual(report["metrics"]["mixture"]["gain"],target)


if __name__=="__main__":
    main()
