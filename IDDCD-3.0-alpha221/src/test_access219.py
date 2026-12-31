from copy import deepcopy
import json
from unittest.mock import patch
import unittest

import access219 as study
from data219 import jsonline
from offer219 import FIELDS
from train_one219 import P, pseudo, inputs


class TrainingAccess(unittest.TestCase):
    def test_expected_transformed_response(self):
        for m in (-.43, 0., .58):
            for r0,r1 in ((.1,-.1),(.2,.2),(-.1,.3)):
                self.assertAlmostEqual(P*pseudo(1,r1,m)+(1-P)*pseudo(0,r0,m),r1-r0)

    def test_single_estimator_never_accepts_paired_labels(self):
        row=dict(seed=1,scene="patch",stream=3,assign=4,events=[
            [2,0,2,True,[0.]*len(FIELDS),["",.12],["",.1]]])
        with patch("train_one219.jobs",return_value=[(1,"patch",3,4)]):
            with self.assertRaises(ValueError):
                inputs([row],False)
            _,_,y,_=inputs([row],True)
            self.assertAlmostEqual(y[0],.02)

    def test_same_strategy_if_both_heads_match(self):
        with patch.object(study,"direct",return_value=.01):
            x=study.trial((2194587,"patch",9687,512))
            self.assertEqual(x["ledger"]["one"],x["ledger"]["both"])
            v=json.loads(jsonline(x))
            result=study.replay(v)
            self.assertEqual(result["loss"]["both-one"],0.)
            self.assertGreater(result["n"],0)
            invalid=deepcopy(v)
            invalid["forecast"][0][1]=not invalid["forecast"][0][1]
            with self.assertRaises(AssertionError):
                study.replay(invalid)

    def test_both_competitors_obey_itinerary_and_ledger(self):
        if not all((study.HERE/(s+"219.json")).is_file() for s in ("one","both")):
            self.skipTest("learners have not been trained yet")
        x=study.trial((2194588,"outage",789,512))
        v=json.loads(jsonline(x))
        stats=study.replay(v)
        self.assertEqual(stats["n"],x["arms"]["adaptive219"]["progress219"]["completed"])
        self.assertGreater(stats["n"],0)
        self.assertEqual(stats["stats"]["passive219"]["cross"],0)
        v["arms"]["one"]["gap"]+=.001
        with self.assertRaises(AssertionError):
            study.replay(v)
