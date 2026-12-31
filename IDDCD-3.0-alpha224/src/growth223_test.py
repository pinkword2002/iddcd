"""Offline mathematical checks and one excluded world. Never touch the official shards."""
from base64 import b64encode
from copy import deepcopy
import json
from math import isclose
from random import Random
import unittest
from zlib import compress

import growth223 as locked
import growth223_check as verifier


class Mathematics(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(locked.check(),verifier.PROTOCOL)
        items=list(locked.specs())
        self.assertEqual(len(items),384)
        self.assertEqual(len(set(x[3] for x in items)),96)
        self.assertEqual(sum(s[4]*len(s[5]) for s in items),2580480)
        for i,seed in enumerate(verifier.WORLDS):
            block=items[4*i:4*i+4]
            self.assertEqual([s[2] for s in block],list(verifier.CASES))
            self.assertTrue(all(s[1]==seed and s[3]==block[0][3] and s[5]==verifier.ARMS
                                for s in block))
        self.assertNotIn(32379000,verifier.WORLDS)

    def test_rational_quantiles(self):
        n=96
        draws=locked.resamples(n,32379002,1000)
        hist=list(verifier.samples(n,1000))
        random=Random(32379004)
        for change in ([0]*n,[-10]*n,[-1]+[0]*(n-1),[-42,42]*(n//2),
                       [random.randint(-4864,4864) for _ in range(n)]):
            sample=dict(enumerate(change,100))
            first=locked.summary(sample,draws)
            second=verifier.contrast(sample,hist)
            verifier.matching(first,second)
        impact=verifier.contrast({i:-4864 if i==0 else 0 for i in range(n)},hist)
        self.assertTrue(isclose(impact["max_change"],1./n))
        self.assertEqual(impact["omitted"],[-1./(n-1),0.])
        self.assertEqual(impact["influential"],[0])

    def test_known_clock(self):
        seed=32379000
        cal=verifier.Calendar(seed)
        for name in verifier.CASES:
            days=locked.b.b.world(seed,name,2240)[1]
            self.assertEqual(cal.signature[name],locked.b.b.signature(days))


class WindowAccounting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history=[(.30,)*5]*1025+[(.20,)*5]*1216
        cls.stream=32379003
        coins=Random("IDDCD223/rights/"+str(cls.stream))
        bits=[coins.random()<.50 for _ in range(3)]
        signed=[2. if ok else -2. for ok in bits]
        group=["role","generated",1,False]
        # Five equal gaps below both thresholds. Reduction is .6*(.30-.20).
        payment=[.12,[.06*signed[0],.06*signed[1]],.06*signed[0]*signed[1]]
        records=[[1025,[1,2],[group,group],[2,3],[.5,.5],bits[:2],payment],
                 [2239,[1],[group],[1],[.5],bits[2:],None]]
        summary=dict(starts=2,complete=1,paired_complete=1,waiting=2,slot_trials=3,
                     slot_allow=sum(bits),no_decision=int(not any(bits[:2]))+int(not bits[2]),
                     rejected=3-sum(bits),pairs=1,canceled=0)
        cls.fixture=dict(summary=summary,windows=records)

    def test_partial_and_complete(self):
        actual=verifier.verify_windows(self.fixture,self.history,self.stream)
        self.assertEqual(actual,(2,1))

    def test_malformed_windows(self):
        for defect in ("overlap","assignment","credit","interaction","late"):
            data=deepcopy(self.fixture)
            paid,pending=data["windows"]
            if defect=="overlap":
                pending[0]=1036
            if defect=="assignment":
                paid[5][0]=not paid[5][0]
            if defect=="credit":
                paid[-1][1][0]+=.1
            if defect=="interaction":
                paid[-1][2]*=-1
            if defect=="late":
                pending[-1]=paid[-1]
            with self.assertRaises(AssertionError,msg=defect):
                verifier.verify_windows(data,self.history,self.stream)


class ExcludedWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed=32379000
        cls.stream=32379003
        cls.case="split"
        cls.cal=verifier.Calendar(cls.seed)
        spec=("relation",cls.seed,cls.case,cls.stream,2240,verifier.ARMS)
        cls.rows=json.loads(json.dumps(locked.b.simulate(spec)))["arms"]

    def test_physics(self):
        prior=[]
        for k,row in self.rows.items():
            count,first,windows=verifier.path(self.cal,self.case,self.stream,k,row)
            self.assertEqual(count/1216,row["post"]["S"])
            self.assertEqual(windows[0],len(row["windows"]))
            prior.append(first)
        self.assertEqual(len(set(prior)),1)

    def test_corruption(self):
        for change in ("post","count","mask","charge","ledger","source","quota","rights","clock"):
            key=verifier.NO_PAUSE
            row=deepcopy(self.rows[key])
            if change=="post":
                row["post"]["S"]+=.02
            if change=="count":
                row["network"]["masked"]+=1
            if change=="mask":
                raw=bytearray(verifier.decode(row["masks"]))
                raw[7]=1
                row["masks"]=b64encode(compress(raw)).decode()
            if change=="charge":
                raw=bytearray(verifier.decode(row["actions"]))
                raw[0]^=8
                row["actions"]=b64encode(compress(raw)).decode()
            if change=="ledger":
                row["physical"]="bad"
            if change=="source":
                row["cut"]["teacher_receipts"]+=1
            if change=="quota":
                row["tokens"]+=1
            if change=="rights":
                row["summary"]["development_stops"]+=1
            if change=="clock":
                row["summary"]["starts"]+=1
            with self.assertRaises(AssertionError,msg=change):
                verifier.path(self.cal,self.case,self.stream,key,row)


if __name__=="__main__":
    unittest.main()
