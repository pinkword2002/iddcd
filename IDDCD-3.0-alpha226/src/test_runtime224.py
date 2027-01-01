"""Runtime, observational boundaries, and in-flight recovery tests."""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import json

from calibrate221 import world
from iddcd224 import Kernel224, Live224, Individual224, main as cli, MODES
from kernel224 import study_id
from routes224 import preview
from scenarios221 import enter,advance
from signals221 import cached
from state215 import encode_state,decode_state


def moments(agent,seed=32400001):
    w,parts = world(seed,"pair",2240)
    for part in parts:
        enter(w,part)
        for _ in range(part.count):
            yield w,part


def step(a,w,part):
    cmd=a.decide(w.public,w.gaps)
    a.receive(advance(w,cmd,a.last["tokens"],part))


class Runtime(TestCase):
    def test_modes_and_entry(self):
        with redirect_stdout(StringIO()) as f:
            cli(["demo","--until","3"])
        info=json.loads(f.getvalue().splitlines()[-1])
        self.assertEqual((info["version"],info["mode"],info["study"]),("224","shadow",study_id()))
        with TemporaryDirectory() as folder:
            for mode in (*MODES,"adaptive223","adaptive222","shadow"):
                with Kernel224(Path(folder)/mode,mode=mode) as k:
                    e=k.step()
                    self.assertEqual(len(e["six"]),6)
                    self.assertEqual("credit224" in e,mode in MODES)
                    self.assertEqual(k.status()["mode"],mode)

    def test_no_hidden_write_by_planning_preview(self):
        seen = []
        def probe(actor,obs,gaps,mask):
            if len(seen)>12:
                return preview(actor,obs,gaps,mask)
            before=encode_state(actor)
            result=preview(actor,obs,gaps,mask)
            self.assertEqual(before,encode_state(actor))
            seen.append(result)
            return result
        a=Individual224(stream=2324)
        with cached(),patch("routes224.preview",side_effect=probe):
            for w,part in moments(a):
                step(a,w,part)
                if len(seen)>=12:
                    break
        self.assertGreater(len(seen),10)
        self.assertTrue(any(seen))

    def test_restart_and_receipt_idempotence(self):
        with cached():
            a=Individual224(stream=2324)
            other=None
            for w,part in moments(a):
                obs=(w.public,w.gaps)
                cmd=a.decide(*obs)
                if a.t==1024:
                    self.assertFalse(a.teacher222)
                    self.assertFalse(a.report222()["raw_labels"])
                g=a.network222
                if other is None and g.block and g.delayed:
                    snap=encode_state(a)
                    self.assertEqual(a.decide(*obs),cmd)
                    self.assertRaises(RuntimeError,a.disable_external_votes)
                    self.assertEqual(encode_state(a),snap)
                    other=decode_state(snap)
                    first=a.t
                if other is not None:
                    self.assertEqual(cmd,other.decide(*obs))
                    self.assertEqual(a.trace224,other.trace224)
                r=advance(w,cmd,a.last["tokens"],part)
                if other is not None and first==a.t:
                    self.assertRaises(ValueError,a.receive,replace(r,serial=r.serial+1))
                    self.assertEqual(encode_state(a),snap)
                a.receive(r)
                if other is None:
                    continue
                other.receive(r)
                self.assertEqual(a.trace224,other.trace224)
                if a.t==first+25:
                    other=decode_state(encode_state(other))
                if a.t==first+66:
                    self.assertEqual(encode_state(a),encode_state(other))
                    self.assertGreater(g.summary()["delayed"],0)
                    self.assertRaises(ValueError,a.receive,r)
                    self.assertEqual(encode_state(a),encode_state(other))
                    return
        self.fail("no simultaneous short and delayed credits")

    def test_revoke_at_boundary(self):
        with cached():
            a=Individual224(stream=2324)
            for w,part in moments(a):
                step(a,w,part)
                if a.network222.delayed and a.network222.block:
                    a.disable_external_votes()
                    self.assertIsNone(a.network222.block)
                    self.assertFalse(a.network222.delayed)
                    self.assertEqual(a.report224()["canceled"],1)
                    self.assertGreater(a.report224()["late_canceled"],0)
                    a.enter()
                    self.assertIsNone(a.teacher222)
                    self.assertTrue(a.network222.disabled)
                    self.assertFalse(a.network222.choices)
                    return
        self.fail("no intervention opportunity")

    def test_native_gets_no_teacher(self):
        a=Individual224(mode="native224",stream=2324)
        self.assertIsNone(a.teacher222)
        self.assertRaises(ValueError,Individual224,mode="invented")
        a.freeze()
        self.assertRaises(RuntimeError,a.start224,{})


if __name__=="__main__":
    main()
