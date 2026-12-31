"""Independent-use checks of the single-slot diagnostic. Development seeds only."""
from copy import deepcopy
import json
from random import Random
from statistics import fmean
from unittest import TestCase,main

from mind218 import Individual218
from scenes217 import World217
from state215 import encode_state
import quota218 as q


class QuotaConditions(TestCase):
    def test_protocol(self):
        q.sources()
        j=q.jobs((2180790,2180791))
        rng=Random(2188890)
        self.assertEqual([v[2] for v in j],[rng.getrandbits(64) for _ in j])
        self.assertEqual(len(q.TESTS),7)

    def test_only_one_slot_changes_and_expiry(self):
        c=Individual218(714,stream=2180793)
        w=World217(2180791,"patch")
        for _ in range(256):
            e=q.step(c,w)
            if e["timing"] and not e["timing"]["chosen"]:
                break
        else:
            self.fail("missing skip sample")
        n=c.t
        state=encode_state((c,w))
        b,z=q.occupy(c,w,n)
        self.assertEqual(b.benefit.cross_ticks.pop(),n)
        self.assertEqual(encode_state((b,z)),state)
        self.assertEqual(encode_state((c,w)),state)
        b.benefit.cross_ticks.append(n)
        self.assertEqual(b.benefit.starts,c.benefit.starts)
        initial=b.timing218.natural
        for lag in range(1,33):
            x=q.step(b,z)
            self.assertEqual(n in b.benefit.cross_ticks,lag<32)
            if lag<6:
                self.assertNotEqual(x["offer"],"cross")
            if lag==5:
                self.assertEqual(b.timing218.natural,initial+1)
                self.assertFalse(b.timing218.arrival["chosen"])
            if lag==11:
                self.assertEqual((b.benefit.last["chosen"],b.benefit.last["start"]),(False,n))
        self.assertEqual(encode_state((c,w)),state)

    def test_no_virtual_slot_before_feedback(self):
        a=Individual218(stream=2180794)
        w=World217(2180792,"patch")
        a.decide(w.public,w.gaps)
        before=encode_state((a,w))
        with self.assertRaises(AssertionError):
            q.occupy(a,w,1)
        self.assertEqual(encode_state((a,w)),before)

    def test_unbalanced_cohort_bootstrap_uses_invitation_counts(self):
        rows=[[dict.fromkeys(q.TESTS,1.)],[dict.fromkeys(q.TESTS,-1.) for _ in range(4)]]
        result=q.inference(rows,500)
        for test in result.values():
            self.assertAlmostEqual(test["mean"],-.6)
            self.assertEqual(test["ci"],[-1.,1.])
            self.assertFalse(test["positive"] or test["negative"])


class QuotaData(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps=224
        cls.seed=2180796
        cls.rows=[q.run(j,cls.steps) for j in q.jobs((cls.seed,))]
        cls.saved=max(cls.rows,key=lambda x:len(x["cases"]))

    def test_censored_trials_and_roundtrip(self):
        rows=json.loads(json.dumps(self.rows,sort_keys=True))
        out=q.summarize(rows,(self.seed,),self.steps,500)
        self.assertGreater(out["trials"],0)
        self.assertEqual(out["trials"]+out["censored"],sum(len(x["history"]["cross"]) for x in rows))
        self.assertEqual(out["fork_steps"],out["trials"]*95)
        self.assertEqual(out["by_scene"]["clean"],0)
        for m in rows:
            self.assertEqual([v["start"] for v in m["cases"]],
                             [r[0]+1 for r in m["history"]["cross"] if r[0]<=self.steps-32])

    def test_independent_identity_and_aligned_cost(self):
        wins=[]
        for row in self.rows:
            for v in row["cases"]:
                z=q.difference(v)
                for i,h in enumerate((12,32)):
                    d={k:v[k]["D"][i] for k in "ABC"}
                    self.assertAlmostEqual(z[f"BC{h}"],d["B"]-d["C"])
                    self.assertAlmostEqual(z[f"BA{h}"]-z[f"BC{h}"],d["C"]-d["A"])
                price=v["A"]["cross"][0][-1]
                self.assertAlmostEqual(z["MSE12"],price*(2*z["BC12"]-price))
                wins.append(z["MSE12"])
        out=q.summarize(self.rows,(self.seed,),self.steps,500)
        self.assertAlmostEqual(out["tests"]["MSE12"]["mean"],fmean(wins))

    def test_real_branches_eligible_and_replayable(self):
        for row in self.rows:
            q.validate(row,self.steps)
            for x in row["cases"]:
                first={k:x[k]["cross"][0] for k in "ABC"}
                self.assertEqual([first[k][2] for k in "ABC"],[True,False,False])
                self.assertEqual(first["B"],first["C"])
                for k in "ABC":
                    self.assertTrue(all(v[0]>=6 for v in x[k]["cross"][1:]))
                self.assertEqual(x["B"]["actions"][0],x["C"]["actions"][0])
                self.assertEqual(x["B"]["tokens"][0],x["C"]["tokens"][0])

    def test_corruption_or_selective_exclusion_rejected(self):
        for variant in ("drop","net","reserve","command","D32","D12","tokens","early","choice"):
            row=deepcopy(self.saved)
            trial=row["cases"][0]
            b=trial["B"]
            if variant=="drop":
                row["cases"].pop()
            elif variant=="net":
                b["cross"][0][-2]+=.001
            elif variant=="reserve":
                b["cross"][0][-1]+=.001
            elif variant=="command":
                b["actions"]=str((int(b["actions"][0])+1)%7)+b["actions"][1:]
            elif variant=="D32":
                b["D"][1]+=.001
            elif variant=="D12":
                trial["A"]["D"][0]+=.001
            elif variant=="tokens":
                b["tokens"][0]=1000
            elif variant=="early":
                b["cross"].append([2,.24,False,0.,0.])
            elif variant=="choice":
                b["cross"][0][2]=True
            with self.subTest(variant=variant),self.assertRaises(AssertionError):
                q.validate(row,self.steps)


if __name__=="__main__":
    main()
