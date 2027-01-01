"""Regression tests for the inherited IDDCD design in the actual timing controller."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from audit217 import DEFINITIONS
from mind218 import Individual218
from prev212 import ARCS179, LABELS179, development139
from scenes217 import World217


class Design218(TestCase):
    def test_boundaries_and_original_criteria(self):
        root=Path(__file__).resolve().parent
        for f,value in DEFINITIONS.items():
            self.assertEqual(sha256((root/f).read_bytes()).hexdigest(),value)
        self.assertEqual(LABELS179,("生理","安全","认可","尊重","满足他人"))
        criteria=dict(linked=True,met_a=True,met_b=True,contemporaneous=True)
        # Meeting two needs alone does not establish interaction.
        self.assertIsNone(development139(**criteria)["realization"])
        self.assertFalse(development139(**criteria,a_helps_b=True,b_helps_a=False)["realization"])
        self.assertTrue(development139(**criteria,a_helps_b=True,b_helps_a=True)["realization"])
        after=dict(post_capable=True,fresh_test=True)
        self.assertIsNone(development139(**after,pre_capable=False)["transcendence"])
        self.assertFalse(development139(**after,pre_access_valid=True,
                                         pre_capable=True)["transcendence"])
        self.assertTrue(development139(**after,pre_access_valid=True,
                                        pre_capable=False)["transcendence"])

    def test_live_routes_drives_dynamic_composition_and_revision(self):
        a=Individual218()
        w=World217(2180333,"patch")
        self.assertFalse(a.net.edges or a.net.macros)
        routes=Counter()
        environments=Counter()
        traces=set()
        labels=[]
        for n in range(1,385):
            o,d=w.public,w.gaps
            old=a.goals.drive.power
            relief=a.goals.drive.relief
            act=a.decide(o,d)
            v=a.perspectives()
            self.assertEqual(v["stamp"],(0,n,o.site))
            self.assertEqual(v["self_model"]["action"],act)
            self.assertEqual(v["subjective"]["perceived_gaps"],d)
            self.assertEqual(v["route"],ARCS179[a.last["route"]])
            routes[a.last["route"]]+=1
            traces.update(v["route"])
            six=v["six"]
            self.assertEqual(len(six),6)
            self.assertIsNone(six[1])
            self.assertIsNone(six[5])
            self.assertEqual(tuple(six[2:4]),(o.present,not o.present and not o.trace))
            environments[tuple(six[2:4])]+=1
            self.assertEqual(v["other"]["report_weighted_view"],six[4])
            self.assertEqual(v["objective"]["influence_trace"],o.trace)
            excitation=(d[0],d[1]+.15*o.weather*(1-d[1]),d[2],d[3],
                        d[4]+.12*(o.help==1)*(1-d[4]))
            for j,wanted in enumerate(d):
                fresh=wanted*excitation[j]*(1+.16*relief[j-1] if j else 1.)
                self.assertAlmostEqual(.22*old[j]+.78*fresh,
                                       v["subjective"]["pressure"][j])
            labels.append(a.trace217["scope"]["label"])
            a.receive(w.step(act,a.last["tokens"]))
            self.assertIsNone(a.perspectives())
        self.assertEqual(set(routes),{"direct","normal","familiar"})
        self.assertEqual(len(traces),6)
        self.assertEqual(set(environments),{(True,False),(False,True),(False,False)})
        self.assertGreater(len(set(labels)),1)
        self.assertTrue(a.net.edges and a.net.macros and a.net.composed)
        self.assertGreater(a.progress218()["completed"],0)
        self.assertTrue(a.timing218.adjustments and a.timing218.tables)
        self.assertEqual(a.explain()["development"],{"realization":None,"transcendence":None})
