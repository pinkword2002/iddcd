"""Public execution, persistence and recovery tests. No formal validation seeds."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from kernel217 import Kernel217,Live217
from mind217 import Individual217
from scenes217 import World217
from scope217 import Scope217
from state215 import decode_state,dump,encode_state

A=(True,0,1)
B=(True,1,1)
C=(False,0,4)


class Revisions(unittest.TestCase):
    def test_no_fake_station_evidence(self):
        s=Scope217()
        for t in (1,3,5):
            obs=s.observe(t,A,True)
            self.assertEqual((obs["label"],obs["p_global"]),("unknown",.5))
            self.assertFalse(obs["witnesses"])
        self.assertEqual(s.observe(7,B,True)["label"],"global")
        self.assertEqual(s.observe(9,C,False)["label"],"local")
        self.assertEqual(s.reversals,1)
        s.observe(10,A,False)
        self.assertEqual(s.observe(11,B,False)["label"],"clear")
        self.assertEqual(s.cleared,1)
        self.assertEqual(s.report(30,A)["label"],"unknown")

    def test_malformed_scope_updates_are_atomic(self):
        s=Scope217()
        s.observe(2,A,False)
        state=encode_state(s)
        for args in ((1,A,True),(2,A,False),(3,A,0),(3,("X",0,1),True)):
            with self.assertRaises(ValueError):
                s.observe(*args)
            self.assertEqual(encode_state(s),state)
        for _ in range(8):
            s.report(80,B)
        self.assertEqual(encode_state(s),state)

    def test_disabled_modes_keep_receipt_learning(self):
        for m in ("both_off217","passive217","mute217","prior217","blind217"):
            a=Individual217(mode=m)
            w=World217(2170262,"outage")
            for _ in range(470):
                cmd=a.decide(w.public,w.gaps)
                event=a.trace217
                if m=="blind217":
                    self.assertEqual(event["used"],"unknown")
                if event["offer"] and m=="prior217":
                    self.assertEqual(event["offer"]["p"],event["offer"]["p0"])
                a.receive(w.step(cmd,a.last["tokens"]))
            if m in ("both_off217","passive217"):
                self.assertEqual(a.benefit.starts["cross"],0)
            if m in ("both_off217","mute217"):
                self.assertEqual(a.queries215,0)
            self.assertGreater(a.models.n,0)
            self.assertEqual(a.scope217.n,a.reg.closed)


class Execution(unittest.TestCase):
    def test_interrupted_exchange(self):
        w=World217(2170242,"patch")
        initial=dict(observe=asdict(w.public),gaps=w.gaps)
        direct=Individual217()
        interrupted=set()
        with TemporaryDirectory() as tmp:
            def open_subject():
                return Live217(tmp,initial,mode="adaptive217")
            k=open_subject()
            try:
                for _ in range(696):
                    before=direct.benefit.complete
                    expected=direct.decide(w.public,w.gaps)
                    signal=k.request()
                    e=signal["intent"]
                    self.assertEqual(expected,e["action"])
                    self.assertEqual(dump(direct.trace217),dump(e["trace217"]))
                    self.assertEqual(len(e["six"]),6)
                    self.assertEqual(e["tokens"],direct.last["tokens"])
                    trial=e["trace217"]["offer"]
                    edge=None
                    if trial and trial["chosen"]:
                        edge=trial["kind"]
                    elif direct.benefit.active and direct.benefit.active[0]["count"]==11:
                        edge="credit"
                    if edge and edge not in interrupted:
                        interrupted.add(edge)
                        key=e["key"]
                        k.close()
                        k=open_subject()
                        second=k.request()
                        self.assertEqual(second["status"],"reconcile")
                        self.assertEqual(second["intent"],e)
                        self.assertEqual(k.request()["intent"]["key"],key)
                        with self.assertRaises(RuntimeError):
                            k.execute()
                    receipt=w.step(expected,e["tokens"])
                    packet=dict(key=e["key"],receipt=asdict(receipt))
                    if edge:
                        frozen=encode_state(k.agent)
                        with self.assertRaises(ValueError):
                            k.confirm(dict(packet,key="unbound"))
                        self.assertEqual(encode_state(k.agent),frozen)
                    direct.receive(receipt)
                    outcome=k.confirm(packet)
                    if direct.benefit.complete!=before:
                        old=encode_state(k.agent)
                        self.assertEqual(dump(outcome),dump(k.confirm(packet)))
                        self.assertEqual(old,encode_state(k.agent))
                    self.assertEqual(direct.progress217(),k.agent.progress217())
                    self.assertEqual(direct.benefit.last,k.agent.benefit.last)
                self.assertEqual(interrupted,{"cross","recall","credit"})
                self.assertEqual(encode_state(direct),encode_state(k.agent))
            finally:
                k.close()
            with open_subject() as fresh:
                self.assertEqual(encode_state(direct),encode_state(fresh.agent))
                self.assertGreater(fresh.restored,0)

    def test_trace_isolation_and_pending_snapshot(self):
        a=Individual217()
        w=World217(2170244,"switch")
        for _ in range(1000):
            act=a.decide(w.public,w.gaps)
            event=a.trace217
            if event["started"]:
                old=encode_state(a)
                event["offer"]["chosen"]=False
                event["scope"]["label"]="modified"
                answer=a.explain()
                answer["decision217"]["target"]=A
                other=decode_state(old)
                self.assertEqual(other.decide(w.public,w.gaps),act)
                self.assertEqual(encode_state(other),old)
                self.assertEqual(encode_state(a),old)
                r=w.step(act,a.last["tokens"])
                other.receive(r)
                a.receive(r)
                self.assertEqual(encode_state(a),encode_state(other))
                return
            a.receive(w.step(act,a.last["tokens"]))
        self.fail("no pending assignment exercised")

    def test_ledger_rebuild_in_flight(self):
        with TemporaryDirectory() as root:
            for scene in ("patch","outage"):
                settings=dict(seed=2170231,scene=scene,mode="adaptive217")
                path=Path(root)/scene
                with Kernel217(path,**settings) as k:
                    k.run_until(320)
                    k.issue()
                    receipt=k.execute()
                    expected=encode_state(k.agent)
                with Kernel217(path,rebuild=True,**settings) as k:
                    self.assertEqual(k.status()["phase"],"effect")
                    self.assertEqual(encode_state(k.agent),expected)
                    self.assertEqual(k.execute(),receipt)
                    k.settle(receipt)
                    k.run_until(400)
                    end=encode_state(k.agent)
                with Kernel217(path,**settings) as k:
                    self.assertEqual(k.restored,384)
                    self.assertEqual(encode_state(k.agent),end)
                with self.assertRaises(ValueError):
                    Kernel217(path,mode="adaptive",seed=2170231,scene=scene)

    def test_external_default(self):
        with TemporaryDirectory() as root:
            w=World217(2170251,"clean")
            with Live217(root,dict(observe=asdict(w.public),gaps=w.gaps)) as k:
                self.assertEqual(k.agent.arm,"shadow")
                self.assertNotIn("trace217",k.request()["intent"])

    def test_untrusted_update_after_freeze(self):
        w=World217(2170254,"patch")
        a=Individual217()
        for _ in range(350):
            cmd=a.decide(w.public,w.gaps)
            a.receive(w.step(cmd,a.last["tokens"]))
            if a.benefit.active:
                break
        self.assertTrue(a.benefit.active)
        a.freeze()
        after=deepcopy(a.benefit.tables)
        original=a.scope217.n
        for _ in range(48):
            cmd=a.decide(w.public,w.gaps)
            self.assertIsNone(a.trace217["offer"])
            a.receive(w.step(cmd,a.last["tokens"]))
        self.assertEqual(a.scope217.n,original)
        self.assertEqual(a.benefit.tables,after)
        self.assertFalse(a.benefit.active)
