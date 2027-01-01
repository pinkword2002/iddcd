"""Integration checks. Uses public observations, no private world facts inside the subject."""
from collections import Counter
from contextlib import redirect_stdout
from dataclasses import asdict,replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import json

from audit217 import check_six
from audit218 import record_calls
from calibrate221 import world
from kernel221 import Kernel221
from kernel222 import Kernel222,Live222,study_id
from mind221 import Individual221
from mind222 import Individual222,MODES
from rival222 import Teacher222
from run222 import main as launch
from scenarios221 import enter,advance
from signals221 import cached
from state215 import encode_state,decode_state
from world221 import World221


def step(a,w):
    c=a.decide(w.public,w.gaps)
    r=w.step(c,a.last["tokens"])
    a.receive(r)
    return r


class Run(TestCase):
    def test_public_configuration(self):
        for n in (False,-1,.1):
            with self.assertRaises(ValueError):
                Individual222(teacher_steps=n)
        with redirect_stdout(StringIO()) as s:
            launch(["demo","--until","3"])
        y=json.loads(s.getvalue().splitlines()[-1])
        self.assertEqual((y["version"],y["mode"],y["study"]),("222","shadow",study_id()))
        with TemporaryDirectory() as d:
            for m in (*MODES,"adaptive221","shadow"):
                with Kernel222(Path(d)/m,mode=m) as k:
                    event=k.step()
                    self.assertEqual(k.agent.arm,m)
                    self.assertEqual(len(event["six"]),6)
                    self.assertEqual("trace222" in event,m in MODES)
                    self.assertEqual("progress222" in k.status(),m in MODES)

    def test_pending_retries_and_forgery(self):
        w=World221(32200075,"wide48")
        a=Individual222()
        for _ in range(420):
            step(a,w)
        old=a.report222()
        self.assertTrue(old["teacher_live"])
        self.assertGreater(old["teacher_calls"],0)
        o,g=w.public,w.gaps
        act=a.decide(o,g)
        raw=encode_state(a)
        self.assertEqual(act,a.decide(o,g))
        with self.assertRaises(RuntimeError):
            a.disable_external_votes()
        with self.assertRaises(RuntimeError):
            a.import222(a.export222())
        r=w.step(act,a.last["tokens"])
        with self.assertRaises(ValueError):
            replace(r,action=99)
        forged=[replace(r,serial=999999)]
        if r.action != 6:
            forged.append(replace(r,action=9-act if act in (4,5) else 1+act%3))
        for bad in forged:
            with self.assertRaises((ValueError,RuntimeError)):
                a.receive(bad)
            self.assertEqual(encode_state(a),raw)
        b=decode_state(raw)
        a.receive(r)
        b.receive(r)
        self.assertEqual(encode_state(a),encode_state(b))
        after=encode_state(a)
        with self.assertRaises((ValueError,RuntimeError)):
            a.receive(r)
        self.assertEqual(encode_state(a),after)

    def test_exact_warmup_detachment_and_hidden_state(self):
        w,ps=world(32200023,"split",2240)
        a=Individual222(stream=7)
        b=Individual221(stream=7)
        c=Individual222(stream=7,mode="native222")
        stats=Counter()
        with cached(),record_calls() as calls:
            for p in ps:
                enter(w,p)
                for _ in range(p.count):
                    t=a.t
                    if t==1024:
                        at=a.report222()
                        self.assertEqual((at["teacher_live"],at["raw_labels"],at["votes"]),(False,0,0))
                        self.assertIsNone(a.teacher222)
                        self.assertFalse(a.network222.imitation)
                        self.assertGreater(at["teacher_labels"],0)
                        break
                    state=w.public,w.gaps
                    cmd=a.decide(*state)
                    check_six(a,state[0],cmd,t+1,calls,stats)
                    calls.clear()
                    for other in (b,c):
                        self.assertEqual(cmd,other.decide(*state))
                        self.assertEqual(a.last["tokens"],other.last["tokens"])
                    r=advance(w,cmd,a.last["tokens"],p)
                    for controller in (a,b,c):
                        controller.receive(r)
                    calls.clear()
                if a.t==1024:
                    break
        # Locate the exact next tick without moving to a different calendar.
        n=0
        original=a.report222()
        with patch.object(Teacher222,"mask",side_effect=AssertionError("post-cut mask")), \
             patch.object(Teacher222,"observe",side_effect=AssertionError("post-cut receipt")), \
             cached(),record_calls() as calls:
            for p in ps:
                if n+p.count>1024:
                    enter(w,p)
                for _ in range(p.count):
                    n+=1
                    if n<=1024:
                        continue
                    book=a.wm.service
                    before=book.copy()
                    o=w.public
                    cmd=a.decide(o,w.gaps)
                    check_six(a,o,cmd,n,calls,stats)
                    calls.clear()
                    self.assertIs(a.wm.service,book)
                    self.assertEqual(before,book)
                    if n==1505:
                        a=decode_state(encode_state(a))
                    r=advance(w,cmd,a.last["tokens"],p)
                    prior=a.report222()["direct"]
                    a.receive(r)
                    self.assertEqual(a.report222()["direct"]-prior,int(any(r.intake)))
        self.assertEqual(n,a.t)
        self.assertEqual(n,sum(stats[t] for t in ("familiar","normal","direct")))
        self.assertTrue(all(stats[t] for t in ("familiar","normal","direct","residual")))
        after=a.report222()
        for x in ("teacher_calls","teacher_labels","teacher_receipts"):
            self.assertEqual(after[x],original[x])
        for x in ("external_pivotal","external_votes","generated","differentiated","competitive",
                  "cooperative","fused","branch_grants","fusion_grants","revoked","eliminated"):
            self.assertGreater(after[x],0,x)
        self.assertEqual(a.explain()["version"],"IDDCD 3.0 Alpha 222")
        a.disable_external_votes()
        a.enter()
        self.assertTrue(a.network222.disabled)
        self.assertEqual(a.report222()["present"],0)
        self.assertIsNone(a.teacher222)

    def test_no_contradictions_no_new_control(self):
        w=World221(32200071,"stable")
        a=Individual222(teacher_steps=72)
        b=Individual221()
        for t in range(450):
            x=w.public,w.gaps
            c=a.decide(*x)
            self.assertEqual(c,b.decide(*x))
            r=w.step(c,a.last["tokens"])
            a.receive(r)
            b.receive(r)
        self.assertFalse(a.report222()["teacher_live"])
        self.assertEqual((a.report222()["present"],a.report222()["votes"]),(0,0))

    def test_no_unsupervised_reconnection_and_freeze(self):
        w=World221(32200075,"wide48")
        a=Individual222(teacher_steps=650)
        for t in range(510):
            step(a,w)
        a.freeze()
        self.assertIsNone(a.teacher222)
        self.assertFalse(a.network222.examples)
        prev=encode_state(a.network222)
        for t in range(20):
            step(a,w)
        self.assertEqual(encode_state(a.network222),prev)
        with self.assertRaises(RuntimeError):
            a.import222(a.export222())

    def test_resume_at_exact_cutoff(self):
        with TemporaryDirectory() as root:
            cfg=dict(seed=32200076,scene="wide48")
            with Kernel222(root,**cfg) as k:
                k.run_until(1023)
                self.assertTrue(k.agent.report222()["teacher_live"])
                intent=k.issue()
                packet=k.execute()
            with Kernel222(root,**cfg) as k:
                self.assertEqual(k.issue(),intent)
                self.assertEqual(k.execute(),packet)
                k.settle(packet)
                snapshot=encode_state(k.agent)
                self.assertIsNone(k.agent.teacher222)
                self.assertEqual(k.agent.report222()["raw_labels"],0)
                k.settle(packet)
                self.assertEqual(encode_state(k.agent),snapshot)
            with Kernel222(root,**cfg) as k:
                self.assertEqual(snapshot,encode_state(k.agent))
                k.run_until(1081)
                end=encode_state(k.agent)
            with Kernel222(root,**cfg,rebuild=True) as k:
                self.assertEqual(end,encode_state(k.agent))
            with self.assertRaises((RuntimeError,ValueError)):
                with Kernel221(root,mode="adaptive221",**cfg):
                    self.fail("cross-version recovery should fail")

    def test_live_confirmation_idempotent(self):
        w=World221(32200080,"wide48")
        initial=dict(observe=asdict(w.public),gaps=w.gaps)
        with TemporaryDirectory() as folder:
            with Live222(Path(folder)/"s",initial) as k:
                self.assertEqual(k.agent.arm,"shadow")
            folder=Path(folder)/"t"
            with Live222(folder,initial,mode="adaptive222") as k:
                e=k.request()["intent"]
                self.assertEqual(k.request()["intent"],e)
                r=w.step(e["action"],e["tokens"])
                packet=dict(key=e["key"],receipt=asdict(r))
            with Live222(folder,initial,mode="adaptive222") as k:
                self.assertEqual(k.request()["intent"],e)
                settled=k.confirm(packet)
                snap=encode_state(k.agent)
                self.assertEqual(settled,k.confirm(packet))
                self.assertEqual(encode_state(k.agent),snap)
                self.assertEqual(k.agent.t,1)


if __name__=="__main__":
    main()
