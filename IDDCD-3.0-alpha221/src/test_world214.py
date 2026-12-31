"""End-to-end tests for the Alpha 214 release."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
import subprocess
import sys
import unittest
from pathlib import Path
APP=Path(__file__).resolve().parent / "runtime214.py"
from prev212 import Percept212, Receipt212, ARCS179, ZERO179, LABELS179, development139
from world214 import Individual214
from models214 import Competition214, features214
from monitor214 import Observed214,Residual214
from adaptive214 import Adaptive214
from scenes214 import Habitat214


class Release214(unittest.TestCase):
    def test_original_core(self):
        self.assertEqual(LABELS179,("生理","安全","认可","尊重","满足他人"))
        self.assertEqual(len(set(p for v in ARCS179.values() for p in v)),6)
        self.assertEqual(development139(),dict(realization=None,transcendence=None))
        self.assertEqual(development139(linked=True,met_a=True,met_b=True,contemporaneous=True,
            a_helps_b=True,b_helps_a=True,pre_capable=False,pre_access_valid=True,post_capable=True,
            fresh_test=True),dict(realization=True,transcendence=True))

    def test_birth_validation_demotion(self):
        m=Competition214()
        for i in range(60):
            x=features214((bool(i%2),0,1),False)
            snapshot=m.report()
            m.predict(x)
            self.assertEqual(m.report(),snapshot)
            bit=bool(i%2)
            m.update(x,not bit if 52<=i<55 else bit)
            if i==31:
                self.assertEqual(m.experts[0].n,0)
                self.assertFalse(m.experts[0].active)
            if i==37:
                self.assertTrue(m.experts[0].active)
            if 53<=i<59:
                self.assertFalse(m.experts[0].active)
        self.assertTrue(m.experts[0].active)
        self.assertEqual(m.experts[0].fresh,6)

    def test_state_limits(self):
        m=Competition214()
        for i in range(1024):
            m.update(features214((bool(i%2),i%2,1+i%5),True),bool(i//17%2))
        self.assertGreater(m.state_births,0)
        self.assertGreater(m.discarded,0)
        self.assertLessEqual(len(m.experts),4)
        self.assertEqual(len(m.rows),64)
        self.assertLessEqual(len(m.history),24)
        self.assertLessEqual(m.trials,24*((m.n-32)//16+1))

    def test_uncertainty_and_no_phantom_truth(self):
        a=Observed214(budget=0,bank=None)
        o=Percept212((True,0,2),present=True,trace=True,text="B报告：现在选二号。")
        d=(.5,)*5
        first=a.decide(o,d)
        self.assertIn(first,(4,5))
        x=a.explain()
        self.assertEqual(a.decide(o,d),first)
        self.assertEqual(x,a.explain())
        r=Receipt212(1,first,o.site,d,ZERO179,ZERO179,o)
        with self.assertRaises(ValueError):
            a.receive(replace(r,gaps=ZERO179))
        self.assertEqual(x,a.explain())
        a.receive(r)
        self.assertEqual(a.counterfactual()["bounds"],(0.,1.))
        self.assertTrue(a.counterfactual(exclusive=True)["would_serve"])
        self.assertFalse(a.misses)
        self.assertEqual(a.trust.report()["updates"],0)
        second=a.decide(o,d)
        self.assertEqual(first+second,9)
        self.assertIsNone(a.counterfactual())
        a.receive(replace(r,serial=2,action=second))
        self.assertEqual(a.models.n,1)
        self.assertEqual(a.backoffs,1)
        self.assertEqual(a.wm.reliability,{})
        a.enter()
        self.assertEqual(a.models.n,0)
        self.assertFalse(a.hold)
        self.assertIsNone(a.counterfactual())

    def test_capped_search_and_diagnostic_isolation(self):
        for k in (1,6):
            a=Observed214(3,cap=k)
            b=Individual214(3,cap=k)
            w=Habitat214(7,"burst")
            for _ in range(192):
                u=a.decide(w.public,w.gaps)
                self.assertEqual(u,b.decide(w.public,w.gaps))
                self.assertEqual(a.last,b.last)
                self.assertLessEqual(a.last["expanded"],k)
                self.assertLessEqual(a.last["valued"],k+1)
                received=w.step(u,a.last["tokens"])
                a.receive(received)
                b.receive(received)
            self.assertEqual(a.models.report(),b.models.report())
        for k in (0,True,13):
            with self.assertRaises(ValueError):
                Individual214(cap=k)

    def test_alarm_evidence(self):
        d=Residual214()
        for _ in range(64):
            d.observe(.1,True,True)
        self.assertIsNotNone(d.first)
        saved=d.report()
        d.observe(.9,False,False)
        self.assertEqual(d.report(),saved)
        self.assertEqual(d.why,"excess")

    def test_live_stream_214(self):
        w=Habitat214(8,"clean")
        a=Observed214(714)
        req=dict(observe=asdict(w.public),gaps=w.gaps)
        act=a.decide(w.public,w.gaps)
        r=w.step(act,a.last["tokens"])
        stream=(json.dumps(req)+"\n"+json.dumps({"settle":asdict(r)})+"\n").encode()
        lines=subprocess.check_output([sys.executable,"-B",str(APP),"live"],input=stream)
        first,last=map(json.loads,lines.splitlines())
        self.assertEqual(first["action"],act)
        self.assertEqual(len(first["views"]["six"]),6)
        self.assertEqual(last["settled"],1)


if __name__=="__main__":
    unittest.main()
