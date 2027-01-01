"""Interruption, provenance, migration and transactional behavior in Alpha 221."""
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main as tests
import json
import subprocess
import sys

from journal215 import FORMAT,PERIOD
from kernel220 import Kernel220
from kernel221 import Kernel221,Live221,EDITION,study_id
from mind221 import Individual221,MODES
from run221 import main
from state215 import encode_state,decode_state,dump
from world221 import World221


class Recovery(TestCase):
    def test_defaults_and_six(self):
        with redirect_stdout(StringIO()) as text:
            main(["demo","--until","4","--seed","32100047"])
        result=json.loads(text.getvalue().splitlines()[-1])
        self.assertEqual((result["mode"],result["version"],result["settled"]),("shadow","221",4))
        self.assertEqual((result["edition"],result["study"],FORMAT),("221.1",study_id(),"219.1"))
        with TemporaryDirectory() as tmp:
            for m in ("shadow","adaptive","adaptive217","adaptive218","adaptive219","adaptive220",*MODES):
                with Kernel221(Path(tmp)/m,seed=32100047,mode=m) as k:
                    event=k.step()
                    self.assertEqual(k.agent.arm,m)
                    self.assertEqual(len(event["six"]),6)
                    self.assertEqual("trace221" in event,m in MODES)
                    self.assertEqual("progress221" in k.status(),m in MODES)
                    self.assertEqual("trace220" in event,m in MODES or m=="adaptive220")

    def test_same_directory_declines_new_code(self):
        args=dict(scene="patch",seed=32100048,mode="shadow")
        with TemporaryDirectory() as root:
            with Kernel220(root,**args) as k:
                k.run_until(7)
                snap=encode_state(k.agent)
            with self.assertRaises((RuntimeError,ValueError)):
                with Kernel221(root,**args):
                    self.fail("adopted incompatible state")
            with Kernel220(root,**args) as k:
                self.assertEqual(encode_state(k.agent),snap)

    def test_second_process_no_double_execution(self):
        root=Path(__file__).resolve().parent
        code="""
from kernel221 import Kernel221
import sys
try:
    with Kernel221(sys.argv[1],seed=32100049,scene="wide48") as q:
        q.step()
except RuntimeError as err:
    if "writer" not in str(err): raise
    print("locked")
"""
        with TemporaryDirectory() as tmp:
            with Kernel221(tmp,seed=32100049,scene="wide48") as k:
                e=k.issue()
                p=subprocess.run([sys.executable,"-B","-c",code,tmp],cwd=root,capture_output=True,
                                 text=True,timeout=180)
                self.assertEqual(p.returncode,0,p.stderr[-500:])
                self.assertEqual(p.stdout.strip(),"locked")
                self.assertEqual(e,k.issue())
                effect=k.execute()
                self.assertEqual(effect,k.execute())
                k.settle(effect)
                k.settle(effect)
                self.assertEqual((k.log.done,k.log.count,k.agent.t),(1,1,1))

    def test_external_inflight_probe_at_checkpoint(self):
        world=World221(32100050,"wide48")
        initial=dict(observe=asdict(world.public),gaps=world.gaps)
        with TemporaryDirectory() as tmp:
            with Live221(Path(tmp)/"default",initial) as k:
                self.assertEqual(k.agent.arm,"shadow")
            def connect():
                return Live221(Path(tmp)/"candidate",initial,mode="adaptive221")
            with connect() as k:
                for _ in range(2500):
                    event=k.request()["intent"]
                    if event["seq"]>PERIOD and event["trace221"]["probe"]:
                        self.assertIsNotNone(event["trace221"]["source"])
                        raw=encode_state(k.agent)
                        self.assertEqual(k.request(),dict(status="reconcile",intent=event))
                        with self.assertRaises(RuntimeError):
                            k.execute()
                        self.assertEqual(raw,encode_state(k.agent))
                        break
                    r=world.step(event["action"],event["tokens"])
                    k.confirm(dict(key=event["key"],receipt=asdict(r)))
                else:
                    self.fail("fixture never generated a role probe")
            with connect() as k:
                self.assertEqual(encode_state(k.agent),raw)
                self.assertGreater(k.restored,0)
                self.assertEqual(k.request()["intent"],event)
                r=world.step(event["action"],event["tokens"])
                with self.assertRaises(ValueError):
                    k.confirm(dict(key="unknown",receipt=asdict(r)))
                self.assertEqual(encode_state(k.agent),raw)
                packet=dict(key=event["key"],receipt=asdict(r))
                complete=k.confirm(packet)
                updated=encode_state(k.agent)
                self.assertEqual(complete,k.confirm(packet))
                self.assertEqual(encode_state(k.agent),updated)
            with connect() as k:
                self.assertEqual(encode_state(k.agent),updated)
                next_action=k.request()
                self.assertEqual(k.confirm(packet),complete)
                self.assertEqual(k.request()["intent"],next_action["intent"])
                self.assertEqual(k.agent.t,world.t)

    def test_failure_during_first_change_does_not_learn_twice(self):
        class Stop(Exception):
            pass
        fire=False
        def fail(stage):
            if stage=="before_settle" and fire:
                raise Stop()
        cfg=dict(seed=32100051,scene="pulses")
        with TemporaryDirectory() as tmp:
            with Kernel221(tmp,fault=fail,**cfg) as k:
                for _ in range(1800):
                    k.issue()
                    packet=k.execute()
                    r=packet["receipt"]
                    s=tuple(r["site"])
                    old=k.agent.wm.service.get(s)
                    if not (old and any(r["intake"]) and not r["intake"][old[0]]):
                        k.settle(packet)
                        continue
                    pending=encode_state(k.agent)
                    self.assertEqual(k.agent.field221.changes,0)
                    fire=True
                    with self.assertRaises(Stop):
                        k.settle(packet)
                    self.assertEqual(k.agent.field221.changes,1)
                    saved=encode_state(k.agent)
                    break
                else:
                    self.fail("fixture never changed roles")
            with Kernel221(tmp,**cfg) as k:
                self.assertEqual(encode_state(k.agent),pending)
                self.assertEqual(k.execute(),packet)
                k.settle(packet)
                k.settle(packet)
                self.assertEqual(k.agent.field221.changes,1)
                self.assertEqual(encode_state(k.agent),saved)

    def test_pending_decision_snapshot_does_not_invent_signal(self):
        w=World221(32100052,"near96")
        a=Individual221(714,stream=923)
        raw=encode_state(a)
        with self.assertRaises(ValueError):
            a.decide(w.public,w.gaps,force217=True)
        self.assertEqual(raw,encode_state(a))
        for _ in range(2000):
            c=a.decide(w.public,w.gaps)
            if a._report221["probe"]:
                snapshot=encode_state((a,w))
                b,q=decode_state(snapshot)
                self.assertEqual(c,b.decide(q.public,q.gaps))
                self.assertEqual(encode_state((b,q)),snapshot)
                left=w.step(c,a.last["tokens"])
                right=q.step(c,b.last["tokens"])
                self.assertEqual(left,right)
                b.receive(right)
                a.receive(left)
                self.assertEqual(encode_state((a,w)),encode_state((b,q)))
                return
            a.receive(w.step(c,a.last["tokens"]))
        self.fail("fixture did not present a timing choice")


if __name__=="__main__":
    tests()

