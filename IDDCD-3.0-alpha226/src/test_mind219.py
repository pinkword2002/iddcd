"""Behavioral, calibration and design regressions. No formal world seed is used."""
import copy
from hashlib import sha256
from pathlib import Path
import unittest

from audit217 import DEFINITIONS
from bench216 import check
from benefit217 import effect
from mind219 import Individual219,Feedback219,MODES,chance
from offer219 import FIELDS,INDEX
from predict219 import predict,prior,predict_tree
from prev212 import LABELS179,development139,ARCS179
from routing219 import Route219
from scenes217 import World217
from state215 import encode_state,decode_state

def step(a,w,force=None):
    c=a.decide(w.public,w.gaps,force217=force)
    r=w.step(c,a.last["tokens"])
    a.receive(r)
    return r

class Forecasts(unittest.TestCase):
    def test_features_not_a_calendar(self):
        self.assertEqual(len(FIELDS),len(INDEX))
        self.assertFalse({"seed","stream","scene","schedule","t","time","outage","target_id",
                          "world","horizon","chosen","receipt"} & set(FIELDS))
        p=prior()
        self.assertEqual(tuple(p["fields"]),FIELDS)
        self.assertEqual(p["route"],[1.,0.,.9,0.])
        self.assertEqual(set(p["heads"]),{"change","mid","gap","focus","severe"})
        self.assertGreater(p["changed"],0)
        self.assertLess(p["changed"],p["n"])
        self.assertRaises(ValueError,predict,[1.]*3)

    def test_conditional_mixture(self):
        x=[0.]*len(FIELDS)
        for q in (0.,.25,1.):
            m=dict(heads={k:dict(intercept=q if k=="change" else .10,trees=[])
                          for k in ("change","mid","gap","focus","severe")},
                   stable={k:-.1 for k in ("gap","focus","severe")},constant=.3,same=[.5,.1])
            v=predict(x,m)
            self.assertAlmostEqual(v["raw"],.2*q-.1)
            self.assertAlmostEqual(v["p_change"],q)
            self.assertAlmostEqual(v["mid"],.1)
        self.assertAlmostEqual(predict_tree(dict(intercept=.2,trees=[[[0,.5,1,2],-.1,.1]]),[.4]),.1)

    def test_assignment_monotone_and_overlap(self):
        for q in (0.,.1,.7,1.):
            arms=[chance(x,q,(.001,.5,350.)) for x in (-1.,-.01,0.,.01,1.)]
            self.assertEqual(arms,sorted(arms))
            self.assertTrue(all(.1<=x<=.9 for x in arms))
            if q==0:
                self.assertTrue(all(x==.1 for x in arms))

    def test_one_sided_social_accounting(self):
        # Training labels never enter the live feedback API.
        for p in (.1,.27,.9):
            for y0,y1 in ((.1,-.3),(.0,.1),(.05,.05)):
                scores=[]
                for active,y in ((False,y0),(True,y1)):
                    f=Feedback219()
                    v=dict(start=17,chosen=active,p=p,p0=.5,gain=.01,raw=.005,mid=.04,
                           stratum=(0,0,1),m0=.0375,m1=.0425,count=2,index=1,p_change=.8)
                    f.offer(v)
                    for t in range(17,28):
                        f.receive(t,None)
                        self.assertIsNone(f.last)
                        self.assertFalse(f.cells)
                    f.receive(28,dict(kind="cross",start=17,chosen=active,p=p,reward=y))
                    self.assertEqual(f.last["score"],effect(active,p,y,.0425,.0375))
                    self.assertEqual(f.completed,1)
                    scores.append(f.last["score"])
                self.assertAlmostEqual((1-p)*scores[0]+p*scores[1],y1-y0)

    def test_legacy_uses_identical_actions_with_bounded_revaluation(self):
        for scene in ("switch","patch"):
            a=Individual219(mode="legacy219",stream=15)
            old=Route219(stream=15)
            old.settings=a.settings
            w=World217(2194531,scene)
            for _ in range(512):
                o,d=w.public,w.gaps
                act=a.decide(o,d)
                self.assertEqual(old.decide(o,d),act)
                self.assertEqual(a._view["offer"],old._view["offer"])
                self.assertEqual(a._choice218,old._choice218)
                r=w.step(act,a.last["tokens"])
                a.receive(r); old.receive(r)
            self.assertGreater(a.progress219()["completed"],0)
            self.assertEqual(a.progress218(),old.progress218())

    def test_no_imported_unselected_trajectory(self):
        # A different exogenous future cannot change a committed forecast.
        a=Individual219(); w=World217(2194507,"patch")
        for _ in range(768):
            if a._recent217==(a.t,w.site):
                b=decode_state(encode_state(a))
                act=a.decide(w.public,w.gaps)
                if a._choice219:
                    v=a.trace219["decision"]
                    alt=b.decide(w.public,w.gaps,force217=not v["chosen"])
                    self.assertEqual(b._choice219,dict(v,chosen=not v["chosen"]))
                    self.assertFalse(a._map219)
                    self.assertEqual(a.benefit.coins.getstate(),b.benefit.coins.getstate())
                    self.assertNotIn("features",v)
                    return
                a.receive(w.step(act,a.last["tokens"]))
            else:
                step(a,w)
        self.fail("missing forecast")

    def test_three_layers_six_routes_and_original_definitions(self):
        root=Path(__file__).resolve().parent
        for name,h in DEFINITIONS.items():
            self.assertEqual(sha256((root/name).read_bytes()).hexdigest(),h)
        self.assertEqual(LABELS179,("生理","安全","认可","尊重","满足他人"))
        a,w=Individual219(),World217(2194504,"patch")
        routes=set(); contexts=set(); sources=set()
        for n in range(1,769):
            o,d=w.public,w.gaps
            action=a.decide(o,d)
            v=a.perspectives()
            routes.update(v["route"])
            self.assertEqual(v["route"],ARCS179[a.last["route"]])
            self.assertEqual(v["self_model"]["action"],action)
            self.assertEqual(v["subjective"]["perceived_gaps"],d)
            self.assertEqual(len(v["six"]),6)
            self.assertIsNone(v["six"][1]); self.assertIsNone(v["six"][5])
            self.assertEqual(tuple(v["six"][2:4]),(o.present,not o.present and not o.trace))
            self.assertEqual(v["six"][4],v["other"]["report_weighted_view"])
            contexts.add(tuple(v["six"][2:4]))
            sources.add(a._view["used"])
            a.receive(w.step(action,a.last["tokens"]))
        self.assertEqual(len(routes),6)
        self.assertEqual(len(contexts),3)
        self.assertTrue(a.net.edges and a.net.macros and a.net.composed)
        self.assertTrue(a.feedback219.cells and a.timing218.tables and len(sources)>1)
        self.assertEqual(a.explain()["development"],dict(realization=None,transcendence=None))
        facts=dict(linked=True,met_a=True,met_b=True,contemporaneous=True)
        self.assertIsNone(development139(**facts)["realization"])
        self.assertTrue(development139(**facts,a_helps_b=True,b_helps_a=True)["realization"])
        self.assertTrue(development139(pre_capable=False,pre_access_valid=True,
                                       post_capable=True,fresh_test=True)["transcendence"])

if __name__=="__main__":
    unittest.main()
