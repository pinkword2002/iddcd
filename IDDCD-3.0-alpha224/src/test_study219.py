"""Negative controls for scoring and lossless replay on unused smoke worlds."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from random import Random

from bench219 import ARMS,trial,validate
from census219 import job
from data219 import jsonline
from paired219 import cases,simulate,describe
from check218 import calendar

class PolicyStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.task=(2194558,"outage",443,512)
        cls.row=trial(cls.task)

    def test_every_decision_replay(self):
        validate(self.row,self.task[-1])
        r=job((self.row,*self.task,False))
        self.assertEqual(set(ARMS),set(r))
        for stats in r.values():
            self.assertAlmostEqual(stats["delivered"],stats["used"]+stats["discarded"])

    def test_longest_streak_mismatch(self):
        copy=deepcopy(self.row)
        copy["arms"]["adaptive219"]["longest"]+=1
        with self.assertRaises(AssertionError):
            job((copy,*self.task,False))

    def test_wrong_history(self):
        copy=deepcopy(self.row)
        copy["ledger"]["adaptive219"]=copy["ledger"]["shadow"]
        with self.assertRaises(AssertionError):
            job((copy,*self.task,False))

class PairedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.n=576
        cls.row=simulate((2194562,"patch",2194563),cls.n)

    def test_forks_cover_full_windows(self):
        batch=cases(self.row,self.n)
        self.assertEqual(len(batch),sum(v["pre"]["start"]+11<=self.n for v in self.row["events"]))
        s=describe(batch)
        self.assertGreater(s["n"],0)
        self.assertEqual(s["higher"]+s["lower"]+s["equal"],s["n"])
        self.assertLessEqual(s["earlier"],s["changed_any"])
        for r in batch:
            if r["sooner"]:
                t=r["yes"]["arrival"]
                self.assertNotEqual(r["yes"]["actions"][:t],r["no"]["actions"][:t])
            p=r["pre"]["p"]
            scores=next(e["scores"] for e in self.row["events"] if e["pre"]["start"]==r["start"])
            self.assertAlmostEqual(p*scores[1]+(1-p)*scores[0],r["G"])

    def test_imputed_counterfactual_rejected(self):
        x=deepcopy(self.row)
        x["events"][0]["scores"][1]+=.005
        with self.assertRaises(AssertionError):
            cases(x,self.n)

    def test_shifted_calibration_rejected(self):
        x=deepcopy(self.row)
        x["events"][0]["pre"]["mass"]+=.01
        with self.assertRaises(AssertionError):
            cases(x,self.n)

    def test_missing_unhelpful_offer_rejected(self):
        x=deepcopy(self.row)
        x["events"].pop(0)
        with self.assertRaises(AssertionError):
            cases(x,self.n)
