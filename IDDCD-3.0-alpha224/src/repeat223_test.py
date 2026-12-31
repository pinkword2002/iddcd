"""Replication tests use mathematical identities and one excluded synthetic world."""
from copy import deepcopy
from itertools import product
import unittest

import repeat223 as run
import repeat223_check as verify


class TestMath(unittest.TestCase):
    def test_sign(self):
        for n in range(129):
            for a in {0,n//4,n//2,n}:
                self.assertEqual(run.signs(a,n-a),verify.exact(a,n-a))
        self.assertEqual(run.signs(0,0)["p"],1.)
        self.assertEqual(run.signs(5,0)["p"],.0625)
        self.assertEqual(run.signs(3,2)["corrected"],1.)

    def test_leverage(self):
        for x in product((-1216,-3,0,5,1216),repeat=4):
            self.assertEqual(run.influence(range(4),x),verify.impact(dict(enumerate(x))))
        self.assertEqual(run.influence(range(4),(0,0,0,-1216))["max_change"],.25)

    def test_design(self):
        jobs=list(run.jobs())
        self.assertEqual(len(jobs),128)
        self.assertEqual(len({x for _,x in jobs}),128)
        self.assertEqual([k for k,_ in jobs],list(verify.KEYS))
        self.assertTrue(set(run.SEEDS).isdisjoint(verify.WORLD))
        self.assertNotIn(32369000,run.SEEDS)
        self.assertEqual(run.ARMS,verify.ORDER)


class TestExcludedWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row=run.trial((32369000,32369003))

    def test_excluded(self):
        counts=verify.row_counts(self.row,32369000,32369003)
        self.assertEqual(counts,{arm:state["severe"] for arm,state in self.row["arms"].items()})

    def test_corruption(self):
        for key in ("severe","vote","fee","calendar","branch","summary","prefix","quota","time"):
            row=deepcopy(self.row)
            obj=row["arms"]["native"]
            after=obj["flip"]
            if key=="severe":
                obj["severe"]+=1
            if key=="vote":
                after["meter"]["external_votes"]+=1
            if key=="fee":
                after["actions"][1]^=8
            if key=="calendar":
                after["calendar"]="new"
            if key=="branch":
                row["arms"].pop("222")
            if key=="summary":
                after["metrics"]["S"]+=.001
            if key=="prefix":
                obj["train"]["actions"][14]^=1
            if key=="quota":
                obj["train"]["bill"]["tokens"]+=1
            if key=="time":
                after["actions"].pop()
            with self.assertRaises(AssertionError,msg=key):
                verify.row_counts(row,32369000,32369003)


if __name__=="__main__":
    unittest.main()
