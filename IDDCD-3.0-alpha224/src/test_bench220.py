"""Positive and negative controls for the long competition and independent reconstruction."""
from copy import deepcopy
from base64 import b64encode,b64decode
import zlib
import unittest

import bench220 as b
import census220 as c
import factors220 as f
import stats220 as s
from check218 import calendar


class Pairs(unittest.TestCase):
    def test_roster_and_blocks(self):
        for phase in b.PHASES:
            self.assertEqual(b.jobs(phase),c.expected(phase))
            self.assertEqual(b.arms(phase),c.EXT if phase=="extended" else c.BASE)
            self.assertEqual(len(b.arms(phase)),len(set(b.arms(phase))))
        self.assertEqual(len(set.union(*(set(x) for x in b.SEEDS))),sum(map(len,b.SEEDS)))
        self.assertEqual(len(b.BASE),20)

    def test_fractional_tolerance_is_not_superiority(self):
        rows=s.resamples(3,12,200)
        self.assertTrue(s.paired([.005]*3,rows,1,.005)["passed"])
        self.assertFalse(s.paired([0.]*3,rows,1,strict=True)["passed"])
        self.assertTrue(s.paired([-.03]*3,rows,1,strict=True)["improved"])
        self.assertFalse(s.paired([0.,.01,-.01],rows,1,strict=True)["improved"])

    def test_factor_combination(self):
        a=[4*bool(i&1)+2*bool(i&2)-5*bool(i&4)+6*(i==7) for i in range(8)]
        weights=f.contributions(a)
        self.assertEqual(weights,dict(map=(6.,4,10),service=(4.,2,8),coordination=(-3.,-5,1)))
        self.assertRaises(ValueError,f.contributions,a[1:])

    def test_scenes_remain_paired(self):
        self.assertRaises(ValueError,s.prematch,[{"seed":1,"scene":"x","arms":{"a":5}}]*2,["a"],2)
        with self.assertRaises(ValueError):
            s.prematch([],[],2)


class Logs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job=(2204998,"switch",2501,544)
        cls.row=b.trial(cls.job)
        cls.context=calendar(2204998,"switch",544)

    def test_rebuild_every_control(self):
        b.validate(self.row,self.job,c.BASE)
        stats=c.reconstruct((self.row,self.job,c.BASE))
        for a in b.BASE:
            self.assertEqual(stats[a]["steps"],self.job[-1])
        for a in ("rival219","rival220"):
            self.assertEqual(self.row["arms"][a]["reads"],0)
        self.assertGreater(self.row["arms"]["adaptive220"]["progress220"]["aliases"],0)

    def test_unearned_success_or_duration(self):
        for field in ("single","longest","gap","capped"):
            row=deepcopy(self.row["arms"][b.OWN])
            row[field]+=1
            self.assertRaises(AssertionError,c.rebuild,self.context,b.OWN,row,self.row["ledger"][b.OWN])

    def test_impossible_map_recheck(self):
        row=deepcopy(self.row["arms"][b.OWN])
        data=bytearray(zlib.decompress(b64decode(row["marks"])))
        data[0]|=3
        row["marks"]=b64encode(zlib.compress(data)).decode()
        self.assertRaises(AssertionError,c.rebuild,self.context,b.OWN,row,self.row["ledger"][b.OWN])

    def test_fail_on_lost_return_or_uncalibrated_score(self):
        for key in ("prior_sum","brier_sum","returns","new_role","aliases"):
            row=deepcopy(self.row["arms"][b.OWN])
            row["progress220"][key]+=1
            self.assertRaises(AssertionError,c.rebuild,self.context,b.OWN,row,self.row["ledger"][b.OWN])

    def test_missing_arm(self):
        row=deepcopy(self.row)
        row["arms"].pop("unprotected220")
        self.assertRaises(AssertionError,b.validate,row,self.job,b.BASE)
        self.assertRaises(AssertionError,c.reconstruct,(row,self.job,b.BASE))
