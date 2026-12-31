"""Identity, rollback, migration and incremental causal feedback for the 220 kernel."""
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from journal215 import PERIOD,FORMAT
from kernel219 import Kernel219
from kernel220 import Kernel220,Live220,EDITION,study_id
from mind220 import MODES,Individual220
from run220 import main
from scenes217 import World217
from state215 import encode_state,decode_state,dump

def advance(a,w):
    cmd=a.decide(w.public,w.gaps)
    a.receive(w.step(cmd,a.last["tokens"]))

class Runtime(unittest.TestCase):
    def test_defaults_six_views_trace_and_compatibility(self):
        output=StringIO()
        with redirect_stdout(output):
            main(["demo","--until","4","--seed","2204550"])
        x=json.loads(output.getvalue().splitlines()[-1])
        self.assertEqual((x["version"],x["mode"],x["settled"]),("220","shadow",4))
        self.assertNotIn("progress220",x)
        self.assertEqual(FORMAT,"219.1")
        self.assertEqual((EDITION,x["study"]),("220.1",study_id()))
        with TemporaryDirectory() as folder:
            for mode in ("shadow","adaptive","adaptive217","adaptive218","adaptive219",*MODES):
                with Kernel220(Path(folder)/mode,seed=2204550,mode=mode) as k:
                    event=k.step()
                    self.assertEqual(len(event["six"]),6)
                    self.assertEqual("trace220" in event,mode in MODES)
                    self.assertEqual("progress220" in k.status(),mode in MODES)
                    self.assertEqual(k.agent.arm,mode)

    def test_port_receipt_and_stable_pending(self):
        w=World217(2204552,"patch")
        initial=dict(observe=asdict(w.public),gaps=w.gaps)
        with TemporaryDirectory() as folder:
            with Live220(Path(folder)/"control",initial) as k:
                self.assertEqual(k.agent.arm,"shadow")
            def connect():
                return Live220(Path(folder)/"trial",initial,mode="adaptive220")
            with connect() as k:
                for _ in range(1536):
                    event=k.request()["intent"]
                    if event["seq"]>PERIOD and (v:=event["trace219"]["decision"]) and v["chosen"]:
                        self.assertEqual(dump(event["trace220"]),dump(k.agent.trace220))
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
            cfg=dict(scene="outage",seed=2204553)
            with Kernel220(path,fault=fail,**cfg) as k:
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
            with Kernel220(path,**cfg) as k:
                self.assertEqual(k.status()["phase"],"effect")
                self.assertEqual(encode_state(k.agent),pending)
                self.assertEqual(k.execute(),r)
                e=k.settle(r)
                self.assertEqual(encode_state(k.agent),after)
                self.assertEqual(k.settle(r),e)
                self.assertEqual(encode_state(k.agent),after)
                self.assertEqual(k.agent.progress219()["completed"],before+1)
            with Kernel220(path,rebuild=True,**cfg) as k:
                self.assertEqual(encode_state(k.agent),after)
                self.assertEqual(k.event(due),e)

    def test_censoring_and_migration(self):
        a,w=Individual220(),World217(2204554,"patch")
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
        self.assertFalse(b.return220.failed)
        self.assertFalse(b.near220)
        self.assertEqual(b.age220,(0,)*5)
        self.assertEqual(b.progress220()["returns"],0)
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
        a,w=Individual220(),World217(2204555,"outage")
        raw=encode_state(a)
        with self.assertRaises(ValueError):
            a.decide(w.public,w.gaps,force217=True)
        self.assertEqual(encode_state(a),raw)
        for _ in range(896):
            c=a.decide(w.public,w.gaps)
            display=a.trace220
            if display["alias"] is None and not display.get("changed"):
                a.receive(w.step(c,a.last["tokens"]))
                continue
            raw=encode_state(a)
            display["age"]=(-1,)*5
            self.assertNotEqual(display,a.trace220)
            restored=decode_state(raw)
            self.assertEqual(c,restored.decide(w.public,w.gaps))
            self.assertEqual(encode_state(restored),raw)
            r=w.step(c,a.last["tokens"])
            restored.receive(r);a.receive(r)
            self.assertEqual(encode_state(a),encode_state(restored))
            return
        self.fail("no change in priorities or route")

    def test_edition_boundary(self):
        with TemporaryDirectory() as root:
            with Kernel219(root,mode="shadow",seed=2204556) as k:
                k.run_until(4)
                raw=encode_state(k.agent)
            with self.assertRaises((ValueError,RuntimeError)):
                with Kernel220(root,mode="shadow",seed=2204556):
                    pass
            with Kernel219(root,mode="shadow",seed=2204556) as k:
                self.assertEqual(encode_state(k.agent),raw)

    def test_roll_back_retry_at_receipt_boundary(self):
        class Cut(Exception): pass
        trigger=False
        def interrupt(phase):
            if trigger and phase=="before_settle":
                raise Cut()
        with TemporaryDirectory() as root:
            cfg=dict(scene="switch",seed=2204557)
            with Kernel220(root,fault=interrupt,**cfg) as k:
                for n in range(750):
                    k.issue()
                    receipt=k.execute()
                    pending=encode_state(k.agent)
                    q=k.agent.return220
                    if q.latest and (any(receipt["receipt"]["intake"]) or k.agent.last["kind"]=="trial"):
                        before=q.tested
                        trigger=True
                        with self.assertRaises(Cut):
                            k.settle(receipt)
                        self.assertEqual(k.agent.return220.tested,before+1)
                        raw=encode_state(k.agent)
                        break
                    k.settle(receipt)
                else:
                    self.fail("no actionable retry")
            with Kernel220(root,**cfg) as k:
                self.assertEqual(encode_state(k.agent),pending)
                self.assertEqual(k.execute(),receipt)
                k.settle(receipt)
                k.settle(receipt)
                self.assertEqual(encode_state(k.agent),raw)
                self.assertEqual(k.agent.return220.tested,before+1)

if __name__=="__main__":
    unittest.main()
