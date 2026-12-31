"""Public-world regression tests. No formal study sample."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from audit217 import DEFINITIONS
from kernel220 import Kernel220
from mind219 import Individual219
from mind220 import Individual220,MODES,urgency
from prev212 import SITES212,ARCS179,LABELS179,development139,SkillNet
from recovery220 import Returns220,key220
from scenes217 import World217,SCENES
from state215 import encode_state,decode_state


def step(a,w,**kw):
    cmd=a.decide(w.public,w.gaps,**kw)
    r=w.step(cmd,a.last["tokens"])
    a.receive(r)
    return r


class Needs(TestCase):
    def test_original_and_interaction(self):
        for f,h in DEFINITIONS.items():
            self.assertEqual(sha256(Path(__file__).with_name(f).read_bytes()).hexdigest(),h)
        self.assertEqual(LABELS179,("生理","安全","认可","尊重","满足他人"))
        linked=dict(linked=True,met_a=True,met_b=True,contemporaneous=True)
        self.assertIsNone(development139(**linked)["realization"])
        self.assertTrue(development139(**linked,a_helps_b=True,b_helps_a=True)["realization"])
        self.assertFalse(development139(pre_access_valid=True,pre_capable=True,post_capable=True,
                                       fresh_test=True)["transcendence"])
        self.assertTrue(development139(pre_access_valid=True,pre_capable=False,post_capable=True,
                                      fresh_test=True)["transcendence"])

    def test_six_routes_in_use(self):
        a=Individual220()
        w=World217(2204500,"switch")
        paths=set()
        env=set()
        for t in range(1,685):
            o=w.public
            g=w.gaps
            age=a.age220
            cmd=a.decide(o,g)
            v=a.perspectives()
            self.assertEqual(v["route"],ARCS179[a.last["route"]])
            self.assertEqual(v["self_model"]["action"],cmd)
            paths.update(v["route"])
            self.assertEqual(len(v["six"]),6)
            self.assertIsNone(v["six"][1])
            self.assertIsNone(v["six"][5])
            self.assertEqual(tuple(v["six"][2:4]),(o.present,not o.present and not o.trace))
            env.add(tuple(v["six"][2:4]))
            q=a.trace220
            self.assertEqual(q["age"],age)
            self.assertEqual(q["anchor"],tuple(i for i,d in enumerate(g) if d==max(g)))
            if q["screen"]:
                self.assertEqual(q["changed"],q["neutral"]!=q["priority"])
                self.assertTrue(q["enabled"])
            r=w.step(cmd,a.last["tokens"])
            a.receive(r)
            self.assertEqual(a.age220,tuple(n+1 if x>=.75 else 0 for n,x in zip(age,r.gaps)))
        self.assertEqual(len(paths),6)
        self.assertEqual(env,{(True,False),(False,False),(False,True)})
        self.assertTrue(a.net.composed and a.net.invalidated)
        self.assertEqual(a.explain()["development"],dict(realization=None,transcendence=None))

    def test_urgency_acceleration_and_cap(self):
        u=urgency((.5,)*5,(.0,.02,.04,.05,.1),(0,0,0,10,25),.5)
        self.assertLess(u[0],u[1])
        self.assertEqual(u[2:],(1.,1.25,1.5))
        self.assertEqual(urgency((.2,)*5,(0,)*5,(0,)*5,.5),(0.,)*5)

    def test_replay_identity(self):
        for scene in SCENES:
            a=Individual220(714,"replay220",stream=876)
            b=Individual219(714,"adaptive219",stream=876)
            w=World217(2204511,scene)
            for _ in range(448):
                x=a.decide(w.public,w.gaps)
                self.assertEqual(x,b.decide(w.public,w.gaps))
                self.assertEqual(a.last,b.last)
                self.assertEqual(a.trace219,b.trace219)
                r=w.step(x,a.last["tokens"])
                a.receive(r); b.receive(r)
            self.assertEqual(a.progress219(),b.progress219())

    def test_disable_single_or_all(self):
        a=Individual220(714,stream=777)
        b=Individual220(714,"unprotected220",stream=777)
        w=World217(2204512,"patch")
        for _ in range(448):
            x=a.decide(w.public,w.gaps,suppress220=True)
            y=b.decide(w.public,w.gaps)
            self.assertEqual(x,y)
            self.assertEqual(a.last,b.last)
            self.assertEqual(a.trace220,b.trace220)
            self.assertFalse(a.trace220["changed"])
            r=w.step(x,a.last["tokens"])
            a.receive(r); b.receive(r)
        for _ in range(64):
            step(a,w)
            if a.trace220["screen"]:
                self.assertTrue(a.trace220["enabled"])
                break
        else:
            self.fail("no screen")

    def test_reject_unknown_mode_and_unsafe_switches(self):
        self.assertRaises(ValueError,Individual220,714,"custom")
        a=Individual220()
        w=World217(2204513,"burst")
        self.assertRaises(ValueError,a.decide,w.public,w.gaps,suppress220=1)
        a.decide(w.public,w.gaps)
        data=encode_state(a)
        self.assertRaises(ValueError,a.decide,w.public,w.gaps,suppress220=True)
        self.assertRaises(ValueError,a.decide,w.public,w.gaps,force217=True)
        self.assertRaises(ValueError,a.enter)
        self.assertEqual(data,encode_state(a))

    def test_rollback_repeat_freeze_and_reset(self):
        a=Individual220()
        w=World217(2204513,"outage")
        prior=encode_state(a)
        self.assertRaises(ValueError,a.decide,w.public,w.gaps,force217=True)
        self.assertEqual(encode_state(a),prior)
        for _ in range(250):
            step(a,w)
        cmd=a.decide(w.public,w.gaps)
        q=a.trace220
        q["anchor"]=()
        self.assertNotEqual(q,a.trace220)
        prior=encode_state(a)
        self.assertEqual(cmd,a.decide(w.public,w.gaps))
        self.assertEqual(encode_state(a),prior)
        r=w.step(cmd,a.last["tokens"])
        self.assertRaises(ValueError,a.receive,replace(r,serial=r.serial+1))
        self.assertEqual(encode_state(a),prior)
        a.receive(r)
        self.assertRaises(ValueError,a.receive,r)
        moved=decode_state(encode_state(a))
        moved.enter()
        self.assertFalse(moved.return220.moves or moved.near220 or moved.return220.failed)
        self.assertEqual(moved.age220,(0,)*5)
        a.freeze()
        before=encode_state(a.return220)
        for _ in range(50):
            step(a,w)
        self.assertEqual(encode_state(a.return220),before)

    def test_snapshot_tail_transition(self):
        a=Individual220()
        w=World217(2204597,"patch")
        for i in range(512):
            step(a,w)
            if a.return220.latest is not None:
                break
        else:
            self.fail("missing split attempt")
        b=decode_state(encode_state(a))
        for _ in range(128):
            y=a.decide(w.public,w.gaps)
            self.assertEqual(b.decide(w.public,w.gaps),y)
            self.assertEqual(a.trace220,b.trace220)
            r=w.step(y,a.last["tokens"])
            a.receive(r); b.receive(r)
        self.assertEqual(encode_state(a),encode_state(b))


class Restore(TestCase):
    def test_bins(self):
        self.assertEqual([key220(1,False,i)[2] for i in (1,12,13,36,37)],[0,0,1,1,2])
        self.assertEqual(key220(3,True,13),(1,1,1))

    def test_shadow_prediction_does_not_write_evidence(self):
        x=Returns220()
        s=SITES212[0]
        x.settle(23,s,False,None,2,1,"global")
        before=deepcopy(vars(x))
        old=x.estimate(s,28,False)[0]
        released=x.estimate(s,28,True)[0]
        self.assertGreater(released,old)
        self.assertGreater(x.estimate(s,212,False)[0],old)
        self.assertEqual(vars(x),before)

    def test_only_full_receipts_restore_and_reclassify(self):
        from prev212 import Percept212
        x=Returns220()
        s=SITES212[0]
        o=Percept212(s)
        x.settle(2,s,False,None,3,1,"local")
        x.prepare(o,10,4,False,7)
        q=x.latest
        self.assertFalse(x.cells)
        x.prepare(o,11,5,True,7)
        self.assertEqual(x.latest,q)
        x.settle(12,s,True,1,3,0,"clear")
        self.assertEqual((x.restored,x.returned,x.replaced),(0,1,1))
        self.assertEqual(x.cells[q[-1]],(1.,1.))
        self.assertFalse(x.failed)
        x.settle(20,s,False,None,1,1,"local")
        x.prepare(o,23,5,False,12)
        x.settle(24,s,True,1,1,0,"clear")
        self.assertEqual((x.restored,x.replaced),(1,1))

    def test_retest_only_same_prediction_and_treat_genuine_alias_as_possible(self):
        ret=Returns220()
        graph=SkillNet()
        s,d,e=SITES212[:3]
        for i,(cmd,dst) in enumerate(((1,d),(2,e),(3,d))):
            graph.learn(s,cmd,dst)
            ret.moves[s,cmd]=i+1
        self.assertEqual(ret.movement(graph,s,3,5,True),(1,(3,1,d,4)))
        self.assertEqual(ret.movement(graph,s,2,5,True),(2,None))
        self.assertEqual(ret.movement(graph,s,3,5,False),(3,None))
        self.assertEqual(graph.predict(s,3),d)
        self.assertEqual(ret.moves[s,1],1)
