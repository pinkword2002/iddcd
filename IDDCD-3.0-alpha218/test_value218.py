"""Study-design checks on separate development cases. No formal outcomes loaded."""
import json
from copy import deepcopy
from statistics import fmean
from unittest import TestCase
from unittest.mock import patch

import bench218 as b
import value218 as v


class Fork218(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [v.run((2180240+j,s,2180247+j),256) for j,s in enumerate(v.SCENES)]
        cls.selected = max(cls.rows,key=lambda x:len(x["pairs"]))

    def test_every_decision_and_factual_history(self):
        for r in self.rows:
            v.validate(json.loads(json.dumps(r)),256)
            self.assertEqual(len(r["pairs"]),sum(x["start"]<=245 for x in r["trials"]))
        self.assertEqual({x["kind"] for r in self.rows for x in r["trials"]},{"cross","recall"})

    def test_corruption_and_selection_rejected(self):
        for change in ("pair","action","gamma","time","propensity"):
            r=deepcopy(self.selected)
            if change=="pair":
                r["pairs"].pop()
            elif change=="action":
                s=r["history"]["actions"]
                r["history"]["actions"]=str((int(s[0])+1)%7)+s[1:]
            elif change=="gamma":
                r["pairs"][0]["launch"]["gamma"]+=.001
            elif change=="time":
                r["pairs"][0]["skip"]["arrival"]+=1
            else:
                r["trials"][0]["p"]=.95
            with self.subTest(change=change), self.assertRaises(AssertionError):
                v.validate(r,256)

    def test_benefit_decomposition_and_common_frequency(self):
        for k in v.FAMILIES:
            for r in self.rows:
                batch=v.paired(r,k)
                a=v.contrast(batch)
                stats=v.metrics(r,k)
                if not batch:
                    self.assertTrue(all(value==0. for value in stats.values()))
                    continue
                self.assertAlmostEqual(a["benefit"]-a["loss"],a["delta"])
                self.assertAlmostEqual((a["early_delta"]+2*a["late_delta"])/3,a["delta"])
                self.assertEqual(a["positive"]+a["negative"]+a["neutral"],a["pairs"])
                self.assertAlmostEqual(stats["delta"]*256/1000.,a["pairs"]*a["delta"])
                p=fmean(x["p"] for x,_ in batch)
                self.assertAlmostEqual(sum(x["p"]-p for x,_ in batch),0.)
                if k=="cross":
                    scores=v.score(batch)
                    self.assertEqual(scores["observed"],a["ontime_skip"]/a["pairs"])

    def test_conditional_mean_identity_and_censoring(self):
        for r in self.rows:
            for k in v.FAMILIES:
                for x,pair in v.paired(r,k):
                    weighted=x["p"]*pair["launch"]["gamma"]+(1-x["p"])*pair["skip"]["gamma"]
                    self.assertAlmostEqual(weighted,pair["delta"])
                    if k=="cross":
                        for q in ("skip","launch"):
                            self.assertEqual(pair[q]["checks"][1:6],"00000")
                for x in r["trials"]:
                    self.assertEqual("gamma" in x,x["start"]<=245)

    def test_rollup_uses_whole_seeds(self):
        # Reuse development records solely to exercise the summary's schema.
        def as_jobs():
            return [(r["seed"],r["scene"],r["stream"]) for r in rows]
        rows=[dict(row,seed=key) for key in (2180240,2180241) for row in self.rows]
        with patch.multiple(v,SEEDS=(2180240,2180241),STEPS=256,jobs=as_jobs):
            result=v.summarize(rows)
        self.assertEqual(sum(len(x["tests"]) for x in result["results"].values()),7)
        self.assertEqual(len(result["forecasts"]["tests"]),2)
        self.assertEqual(result["branch_steps"],result["pairs"]*24)
        self.assertTrue(all(len(set(r["interval"]))==1 for r in result["forecasts"]["tests"].values()))


class Bench218(TestCase):
    def test_disjoint_paired_streams(self):
        groups=[b.jobs(),b.jobs(True),v.jobs()]
        keys=[(k,s) for group in groups for k,s,*_ in group]
        streams=[j[2] for group in groups for j in group]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(len(streams),len(set(streams)))
        self.assertEqual((len(b.PRIMARY),len(b.LONG)),(14,11))

    def test_zero_event_windows_and_budget(self):
        r=b.trajectory(2180242,"clean",b.OWN,2180243,192)
        b.validate(b.OWN,r,192)
        self.assertEqual(r["timing"]["invited"],0)
        self.assertIsNone(r["timing"]["forecast_brier"])
        r["peak_budget"][2]=5
        with self.assertRaises(AssertionError):
            b.validate(b.OWN,r,192)
