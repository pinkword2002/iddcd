"""Identity, rollback, migration and incremental causal feedback for the 219 kernel."""
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from journal215 import PERIOD,FORMAT
from kernel219 import Kernel219,Live219
from mind219 import MODES,Individual219
from run219 import main
from scenes217 import World217
from state215 import encode_state,decode_state,dump

def advance(a,w):
    cmd=a.decide(w.public,w.gaps)
    a.receive(w.step(cmd,a.last["tokens"]))

class Runtime(unittest.TestCase):
    def test_defaults_six_views_trace_and_compatibility(self):
        output=StringIO()
        with redirect_stdout(output):
            main(["demo","--until","4","--seed","2194550"])
        x=json.loads(output.getvalue().splitlines()[-1])
        self.assertEqual((x["version"],x["mode"],x["settled"]),("219","shadow",4))
        self.assertNotIn("progress219",x)
        self.assertEqual(FORMAT,"219.1")
        with TemporaryDirectory() as folder:
            for mode in ("shadow","adaptive","adaptive217","adaptive218",*MODES):
                with Kernel219(Path(folder)/mode,seed=2194550,mode=mode) as k:
                    event=k.step()
                    self.assertEqual(len(event["six"]),6)
                    self.assertEqual("trace219" in event,mode in MODES)
                    self.assertEqual("progress219" in k.status(),mode in MODES)
                    self.assertEqual(k.agent.arm,mode)

    def test_port_receipt_and_stable_pending(self):
        w=World217(2194552,"patch")
        initial=dict(observe=asdict(w.public),gaps=w.gaps)
        with TemporaryDirectory() as folder:
            with Live219(Path(folder)/"control",initial) as k:
                self.assertEqual(k.agent.arm,"shadow")
            def connect():
                return Live219(Path(folder)/"trial",initial,mode="adaptive219")
            with connect() as k:
                for _ in range(1536):
                    event=k.request()["intent"]
                    if event["seq"]>PERIOD and (v:=event["trace219"]["decision"]) and v["chosen"]:
                        self.assertEqual(dump(event["trace219"]),dump(k.agent.trace219))
                        self.assertEqual(v["p"],event["trace217"]["offer"]["p"])
                        raw=encode_state(k.agent)
                        self.assertEqual(k.request(),dict(status="reconcile",intent=event))
                        self.assertEqual(encode_state(k.agent),raw)
                        break
                    r=w.step(event["action"],event["tokens"])
                    k.confirm(dict(key=event["key"],receipt=asdict(r)))
                else:
                    self.fail("no active check")
            with connect() as k:
                self.assertEqual(encode_state(k.agent),raw)
                self.assertGreater(k.restored,0)
                r=w.step(event["action"],event["tokens"])
                with self.assertRaises(ValueError):
                    k.confirm(dict(key="other",receipt=asdict(r)))
                self.assertEqual(encode_state(k.agent),raw)
                packet=dict(key=event["key"],receipt=asdict(r))
                e=k.confirm(packet)
                new=encode_state(k.agent)
                self.assertEqual(e,k.confirm(packet))
                self.assertEqual(encode_state(k.agent),new)
            with connect() as k:
                self.assertEqual(encode_state(k.agent),new)
                pending=k.request()
                self.assertEqual(e,k.confirm(packet))
                self.assertEqual(k.request()["intent"],pending["intent"])

    def test_once_after_interrupted_calibration(self):
        class Cut(Exception):
            pass
        with TemporaryDirectory() as path:
            due=None
            def fail(stage):
                if stage=="before_settle" and k.agent.t==due:
                    raise Cut()
            cfg=dict(scene="outage",seed=2194553)
            with Kernel219(path,fault=fail,**cfg) as k:
                for _ in range(1024):
                    intent=k.step()
                    if intent["trace219"]["decision"]:
                        due=intent["seq"]+11
                        break
                self.assertIsNotNone(due)
                k.run_until(due-1)
                before=k.agent.progress219()["completed"]
                k.issue()
                r=k.execute()
                pending=encode_state(k.agent)
                with self.assertRaises(Cut):
                    k.settle(r)
                self.assertEqual(k.log.done,due-1)
                after=encode_state(k.agent)
                self.assertEqual(k.agent.progress219()["completed"],before+1)
            with Kernel219(path,**cfg) as k:
                self.assertEqual(k.status()["phase"],"effect")
                self.assertEqual(encode_state(k.agent),pending)
                self.assertEqual(k.execute(),r)
                e=k.settle(r)
                self.assertEqual(encode_state(k.agent),after)
                self.assertEqual(k.settle(r),e)
                self.assertEqual(encode_state(k.agent),after)
                self.assertEqual(k.agent.progress219()["completed"],before+1)
            with Kernel219(path,rebuild=True,**cfg) as k:
                self.assertEqual(encode_state(k.agent),after)
                self.assertEqual(k.event(due),e)

    def test_censoring_and_migration(self):
        a,w=Individual219(),World217(2194554,"patch")
        for _ in range(896):
            advance(a,w)
            q=a.progress219()
            if q["pending"] and q["completed"]:
                break
        self.assertTrue(q["pending"] and q["completed"])
        b=decode_state(encode_state(a))
        b.enter()
        self.assertEqual(b.epoch,a.epoch+1)
        self.assertEqual(b.progress219()["pending"],0)
        self.assertFalse(b.feedback219.cells)
        self.assertEqual(b.timing218.until,a.timing218.until)
        self.assertEqual(b.benefit.coins.getstate(),a.benefit.coins.getstate())
        self.assertEqual(b.benefit.cross_ticks,a.benefit.cross_ticks)
        a.freeze()
        self.assertEqual(a.progress219()["pending"],0)
        self.assertEqual(a.progress219()["cancelled"],q["pending"])
        frozen=encode_state(a.feedback219)
        for _ in range(24):
            advance(a,w)
            self.assertIsNone(a.trace219["decision"])
        self.assertEqual(encode_state(a.feedback219),frozen)

    def test_predecision_snapshot_and_bad_force(self):
        a,w=Individual219(),World217(2194555,"outage")
        raw=encode_state(a)
        with self.assertRaises(ValueError):
            a.decide(w.public,w.gaps,force217=True)
        self.assertEqual(encode_state(a),raw)
        for _ in range(896):
            c=a.decide(w.public,w.gaps)
            display=a.trace219
            if display["decision"] is None:
                a.receive(w.step(c,a.last["tokens"]))
                continue
            raw=encode_state(a)
            display["decision"]["options"][0]["gain"]=-50
            self.assertNotEqual(display,a.trace219)
            restored=decode_state(raw)
            self.assertEqual(c,restored.decide(w.public,w.gaps))
            self.assertEqual(encode_state(restored),raw)
            r=w.step(c,a.last["tokens"])
            restored.receive(r);a.receive(r)
            self.assertEqual(encode_state(a),encode_state(restored))
            return
        self.fail("no invitation")

if __name__=="__main__":
    unittest.main()
