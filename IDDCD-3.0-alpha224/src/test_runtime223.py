"""Public API and journal regressions, including every 223 mode and an in-flight decision."""
from contextlib import redirect_stdout
from dataclasses import asdict,replace
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from calibrate221 import world
from kernel222 import Kernel222
from kernel223 import Kernel223,Live223,study_id
from mind223 import Individual223,MODES
from rights223 import E,A,P,D,G
from rival222 import Teacher222
from run223 import main as cli
from scenarios221 import enter,advance
from signals221 import cached
from state215 import encode_state,decode_state
from world221 import World221


def stream(seed=32300041,coin=1240):
    a=Individual223(stream=coin)
    w,segments=world(seed,"pair",2240)
    for part in segments:
        enter(w,part)
        for _ in range(part.count):
            yield a,w,part


def tick(a,w,part):
    cmd=a.decide(w.public,w.gaps)
    a.receive(advance(w,cmd,a.last["tokens"],part))


class Runtime(TestCase):
    def test_default_and_modes(self):
        with redirect_stdout(StringIO()) as output:
            cli(["demo","--until","2"])
        info=json.loads(output.getvalue().splitlines()[-1])
        self.assertEqual((info["version"],info["mode"],info["study"]),("223","shadow",study_id()))
        with TemporaryDirectory() as root:
            for m in (*MODES,"adaptive222","shadow"):
                with Kernel223(Path(root)/m,mode=m) as k:
                    event=k.step()
                    self.assertEqual("trace223" in event,m in MODES)
                    self.assertEqual("progress223" in k.status(),m in MODES)
                    self.assertEqual(len(event["six"]),6)
                    if m in MODES:
                        self.assertEqual(k.agent.mode223,m)
                        self.assertEqual(event["trace223"]["step"],1)

    def test_recovery_during_assignment(self):
        with cached():
            cases=stream()
            for a,w,part in cases:
                if a.t==1024:
                    self.assertFalse(a.report222()["raw_labels"])
                    self.assertFalse(a.report222()["teacher_live"])
                    self.assertGreater(a.report222()["teacher_receipts"],0)
                    self.assertFalse(a.network222.imitation)
                observation=w.public,w.gaps
                cmd=a.decide(*observation)
                if a.network222.opened is None:
                    a.receive(advance(w,cmd,a.last["tokens"],part))
                    continue
                first=a.t+1
                network=a.network222
                uid=network.opened["ids"][0]
                pending=encode_state(a)
                self.assertEqual(a.decide(*observation),cmd)
                for action in (a.disable_external_votes,a.disable_external_development,
                               lambda:a.ceiling223(uid,E),a.selective223):
                    with self.assertRaises(RuntimeError):
                        action()
                self.assertEqual(encode_state(a),pending)
                r=advance(w,cmd,a.last["tokens"],part)
                with self.assertRaises((ValueError,RuntimeError)):
                    a.receive(replace(r,serial=r.serial+1))
                self.assertEqual(encode_state(a),pending)
                other=decode_state(pending)
                for u in (a,other):
                    u.receive(r)
                current=encode_state(a)
                self.assertEqual(current,encode_state(other))
                with self.assertRaises((ValueError,RuntimeError)):
                    a.receive(r)
                self.assertEqual(encode_state(a),current)
                with patch.object(Teacher222,"mask",side_effect=AssertionError("reconnected")), \
                     patch.object(Teacher222,"observe",side_effect=AssertionError("late teacher")):
                    for tick_id in range(1,12):
                        a,w,part=next(cases)
                        x=w.public,w.gaps
                        live=a.decide(*x)
                        self.assertEqual(live,other.decide(*x))
                        self.assertEqual(a.trace223,other.trace223)
                        r=advance(w,live,a.last["tokens"],part)
                        a.receive(r)
                        other.receive(r)
                        if tick_id==5:
                            other=decode_state(encode_state(other))
                self.assertEqual(encode_state(a),encode_state(other))
                self.assertEqual(network.last_settlement["start"],first)
                self.assertEqual(network.meter["complete"],1)
                self.assertIsNone(network.block)
                return
        self.fail("fixture did not exercise a real grant window")

    def test_intervention_and_context(self):
        with cached():
            cases=stream()
            for a,w,part in cases:
                tick(a,w,part)
                if not a.network222.block:
                    continue
                origin=encode_state(a)
                a.disable_external_votes()
                self.assertIsNone(a.network222.block)
                self.assertEqual(a.report223()["canceled"],1)
                self.assertTrue(a.report223()["no_external"])
                a.disable_external_development()
                a,w,part=next(cases)
                tick(a,w,part)
                g=a.network222
                self.assertFalse(any(g.rights.get(i,0)&(D|G) for i,p in g.nodes.items() if p.source))
                a.enter()
                self.assertTrue(a.report223()["growth_off"] and a.report223()["no_external"])
                self.assertFalse(a.report223()["units"])
                self.assertIsNone(a.teacher222)
                locked=decode_state(origin)
                locked.freeze()
                self.assertIsNone(locked.network222.block)
                self.assertFalse(locked.trace223)
                with self.assertRaises(RuntimeError):
                    locked.selective223()
                return
        self.fail("no open window")

    def test_development_and_action_distinct(self):
        with self.assertRaises(ValueError):
            Individual223(mode="unknown")
        source=Individual223()
        with self.assertRaises(RuntimeError):
            source.selective223()
        candidate=Individual223(teacher_steps=0)
        self.assertIsNone(candidate.teacher222)
        candidate.import222(dict(format="predicate-222.1",rules=[[1,[[[0,9,1]]]]]))
        self.assertEqual(candidate.report222()["live"],0)
        self.assertEqual(candidate.selective223()["rules"],[])
        uid=next(iter(candidate.network222.nodes))
        candidate.ceiling223(uid,E|G)
        self.assertTrue(candidate.network222.develop(uid,0))
        candidate.ceiling223(uid,E|A|P|D)
        self.assertFalse(candidate.network222.develop(uid,0))
        candidate.ceiling223(uid,0)
        self.assertEqual(candidate.report223()["units"],0)

    def test_reopen_sql_and_version(self):
        config=dict(seed=32300012,scene="wide48")
        with TemporaryDirectory() as root:
            with Kernel223(root,**config) as k:
                k.run_until(1023)
                self.assertTrue(k.agent.report222()["teacher_live"])
                request,receipt=k.issue(),k.execute()
            with Kernel223(root,**config) as k:
                self.assertEqual(request,k.issue())
                self.assertEqual(receipt,k.execute())
                k.settle(receipt)
                state=encode_state(k.agent)
                self.assertIsNone(k.agent.teacher222)
                k.settle(receipt)
                self.assertEqual(state,encode_state(k.agent))
                k.run_until(1220)
                end=encode_state(k.agent)
            with Kernel223(root,rebuild=True,**config) as k:
                self.assertEqual(end,encode_state(k.agent))
            with self.assertRaises((ValueError,RuntimeError)):
                with Kernel222(root,**config):
                    self.fail("cross-version state")

    def test_public_stream_confirmation(self):
        w=World221(32300081,"wide48")
        initial=dict(observe=asdict(w.public),gaps=w.gaps)
        with TemporaryDirectory() as folder:
            with Live223(Path(folder)/"default",initial) as k:
                self.assertEqual(k.agent.arm,"shadow")
            path=Path(folder)/"active"
            with Live223(path,initial,mode="adaptive223") as k:
                req=k.request()["intent"]
                self.assertEqual(k.request()["intent"],req)
                r=w.step(req["action"],req["tokens"])
                entry=dict(key=req["key"],receipt=asdict(r))
            with Live223(path,initial,mode="adaptive223") as k:
                self.assertEqual(k.request()["intent"],req)
                event=k.confirm(entry)
                value=encode_state(k.agent)
                self.assertEqual(event,k.confirm(entry))
                self.assertEqual(value,encode_state(k.agent))
                self.assertEqual(k.agent.t,1)


if __name__=="__main__":
    main()
