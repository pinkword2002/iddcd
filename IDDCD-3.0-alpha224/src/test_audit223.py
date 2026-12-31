"""Tests intentionally use no new candidate. Natural and corrupted histories."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

import audit223 as runner
import audit_check223 as ledger


class Stub(runner.Individual222):
    """Disable the decision path as in 222, keep development counts identically zero."""
    def disable_external_development(self):
        pass

    def report223(self):
        return {"external_births":0}


class TestBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed=runner.PILOTS.start
        cls.cal=ledger.rebuild(cls.seed)
        fixture=Stub(714,mode="adaptive222",stream=runner.stream(cls.seed),teacher_steps=1024)
        with patch.object(runner,"make",return_value=fixture):
            cls.row=runner.trial(cls.seed,"11")

    def test_reconstruction(self):
        counts=Counter()
        prefix=ledger.record(self.cal,self.row,counts)
        self.assertEqual(len(prefix),1024)
        self.assertEqual(counts["steps"],10752)
        for c in ledger.TESTS:
            for left,right in (("11","10"),("01","00")):
                paths=self.row["forks"]
                self.assertEqual(paths[left]["scene"][c],paths[right]["scene"][c])

    def test_independent_calendars(self):
        for seed in runner.PILOTS:
            cal=ledger.rebuild(seed)
            original=runner.Habitat212(seed,"pristine").law.copy()
            start,paths,targets=runner.calendar(seed,original)
            self.assertEqual(cal.urgent,targets)
            for tag,phases in dict(prefix=start,**paths).items():
                contents=b"".join(runner.fingerprint(law,shock)*n for n,law,shock in phases)
                self.assertEqual(sha256(contents).hexdigest(),cal.signature[tag])

    def test_corruption(self):
        for kind in ("seeded","collision","ledger","score","time","meter","quota","calendar"):
            row=deepcopy(self.row)
            group=row["forks"]["00"]
            rec=group["scene"]["flip"]
            if kind=="seeded":
                rec["meter"]["external_births"]+=1
            if kind=="collision":
                group["first"]=10
            if kind=="ledger":
                rec["actions"][0]^=1
            if kind=="score":
                rec["metrics"]["U"]+=.1
            if kind=="time":
                rec["actions"].pop()
            if kind=="meter":
                rec["meter"]["external_votes"]+=10
            if kind=="quota":
                rec["bill"]["reads"]+=1
            if kind=="calendar":
                rec["calendar"]="wrong"
            with self.assertRaises(AssertionError):
                ledger.record(self.cal,row,Counter())

    def test_new_cohort(self):
        combined=list(runner.PILOTS)+list(runner.SEEDS)
        self.assertEqual(len(combined),len({runner.stream(s) for s in combined}))
        self.assertEqual(len(runner.SEEDS)*(3*1024+12*1216),989184)
        with self.assertRaises(AssertionError):
            runner.stream(32399099)

    def test_cost_interaction(self):
        vectors=list(ledger.vectors([self.row["forks"] | {"222": self.row["forks"]["11"],
                                                        "native": self.row["forks"]["01"]}]))
        self.assertEqual(len(vectors),36)
        self.assertTrue(all(d==[0] for group,key,k,d,m in vectors if key.endswith("/interaction")))
        q=runner.contrast([0,0],[bytes((0,1))]*10,10,scale=1216)
        self.assertFalse(q["passed"])
        self.assertEqual(q["equal"],2)


if __name__=="__main__":
    unittest.main()
