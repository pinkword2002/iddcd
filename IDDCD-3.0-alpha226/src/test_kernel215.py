"""Adversarial engineering invariants; no external service is contacted."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from importlib import util
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from kernel215 import Kernel215, PHASES
from external215 import Live215
from mind215 import Individual215
from monitor214 import Observed214
from scenes214 import Habitat214
from state215 import encode_state,decode_state,dump

HERE = Path(__file__).resolve().parent
GRAPH = util.find_spec("langgraph") is not None
SDK = GRAPH and util.find_spec("mem0") is not None and (
    HERE/".runtime/node_modules/@letta-ai/letta-code/package.json").is_file()


class Temp(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=HERE)
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)

    def test_native_shadow_full_budget_control(self):
        a=Individual215(mode="shadow")
        b=Observed214(714)
        w=Habitat214(1253,"burst")
        for i in range(412):
            act=a.decide(w.public,w.gaps)
            self.assertEqual(act,b.decide(w.public,w.gaps))
            self.assertEqual(a.last,b.last)
            self.assertEqual(a.t,i)
            self.assertLessEqual(len(a.episodes),64)
            self.assertEqual(len(a.focal),2)
            self.assertLessEqual(len(a.refs),4*6)
            cnt=(a.queries215,a.hits215,a.tokens,a.queries)
            self.assertEqual(a.decide(w.public,w.gaps),act)
            self.assertEqual(cnt,(a.queries215,a.hits215,a.tokens,a.queries))
            self.assertTrue(all(v["prior"]==v["used"] for v in a.bindings))
            r=w.step(act,a.last["tokens"])
            a.receive(r)
            b.receive(r)
        self.assertEqual(a.encoded,a.models.n)
        self.assertGreater(a.adjusted,10)
        self.assertGreater(a.expired,10)

    def test_exact_equivalence_after_reopen(self):
        with Kernel215(self.root) as k:
            k.run_until(218)
            prev=encode_state((k.agent,k._world))
            self.assertEqual(encode_state(decode_state(prev)),prev)
            self.assertIs(k.agent.last["world"],k.agent._board)
            with self.assertRaises(RuntimeError):
                Kernel215(self.root)
        with Kernel215(self.root) as k:
            self.assertEqual((k.restored,k.replayed),(192,26))
            self.assertEqual(encode_state((k.agent,k._world)),prev)
            self.assertIs(k.agent.last["world"],k.agent._board)
            self.assertEqual(k.run_until(218)["settled"],218)
            with self.assertRaises(ValueError):
                k.run_until(217)
        with Kernel215(self.root,rebuild=True) as k:
            self.assertEqual((k.restored,k.replayed),(0,218))
            self.assertEqual(encode_state((k.agent,k._world)),prev)
        with Kernel215(self.root) as k:
            self.assertEqual((k.restored,k.replayed),(218,0))

    def test_snapshot_fallback_and_log_fail_closed(self):
        with Kernel215(self.root) as k:
            k.run_until(65)
            prev=encode_state(k.agent)
            with k.log.db as db:
                db.execute("UPDATE snapshot SET payload=X'00'")
        with Kernel215(self.root) as k:
            self.assertTrue(k.rebuilt)
            self.assertEqual(prev,encode_state(k.agent))
            with k.log.db as db:
                db.execute("UPDATE turns SET effect='{}' WHERE seq=32")
        for force in (False,True):
            with self.assertRaises(ValueError):
                Kernel215(self.root,rebuild=force)

    def test_readonly_and_no_foreign_fee(self):
        with Kernel215(self.root) as k:
            a=k.issue()
            a["action"]=-1
            self.assertNotEqual(k.issue()["action"],-1)
            pkt=k.execute()
            bad=deepcopy(pkt)
            bad["receipt"]["serial"]=True
            with self.assertRaises(ValueError):
                k.settle(bad)
            k.settle(pkt)
            old=k.event(1)
            old["receipt"]["gaps"][0]=-1
            self.assertGreaterEqual(k.event(1)["receipt"]["gaps"][0],0)
            self.assertEqual(k.status()["settled"],1)
        for field,value in (("actor","B"),("epoch",1),("mode","shadow"),("scene","clean")):
            with self.assertRaises(ValueError):
                Kernel215(self.root,**{field:value})

    def test_staged_settlement_clock(self):
        def report(stage):
            if stage=="before_settle":
                status=k.status()
                self.assertEqual(status["settled"],0)
                self.assertEqual(status["working_tick"],1)
                raise InterruptedError
        with Kernel215(self.root,fault=report) as k:
            with self.assertRaises(InterruptedError):
                k.step()
            with self.assertRaises(RuntimeError):
                k.step()
        with Kernel215(self.root) as k:
            self.assertEqual(k.status()["phase"],"effect")
            self.assertEqual(k.step()["seq"],1)

    @unittest.skipUnless(SDK,"local Python and npm dependencies not installed")
    def test_sdk_rebuild_after_broken_index_and_dirty_memfs(self):
        opt={"backend":"sdk","mode":"full"}
        with Kernel215(self.root,**opt) as k:
            k.run_until(38)
            expected=encode_state(k.agent)
            cursor=k.issue()
            confirmed=k.execute()
        (self.root/"memfs/focus.md").write_text("uncommitted",encoding="utf-8")
        meta=next((self.root/"mem0").glob("**/qdrant/meta.json"))
        meta.write_text("")
        with self.assertRaises((ValueError,RuntimeError)):
            Kernel215(self.root,**opt)
        with Kernel215(self.root,**opt,rebuild=True) as k:
            self.assertEqual(k.issue(),cursor)
            self.assertEqual(k.execute(),confirmed)
            self.assertEqual(k.step()["seq"],39)
            self.assertEqual((self.root/k.quarantined/"memfs/focus.md").read_text(),"uncommitted")
            self.assertTrue((self.root/k.quarantined/meta.relative_to(self.root)).exists())
            k.run_until(68)
            self.assertGreater(k.status()["plugins"]["contexts"],0)
        with Kernel215(self.root,**opt) as k:
            self.assertEqual(k.status()["settled"],68)
            self.assertEqual(k.log.row(39)[1],confirmed)
            self.assertNotEqual(encode_state(k.agent),expected)

    @unittest.skipUnless(SDK,"install SDKs")
    def test_rolling_boundary_and_duplicate(self):
        # Shorten ONLY the index partition here to hit two boundaries quickly.
        from unittest.mock import patch
        with patch("plugins215.PARTITION", 32):
            config=dict(mode="full",backend="rolling")
            with Kernel215(self.root,**config) as k:
                k.run_until(31)
                k.issue()
                packet=k.execute()
            with Kernel215(self.root,**config) as k:
                self.assertEqual(k.plugins.part,0)
                k.settle(packet)
                k.settle(packet)
                self.assertEqual(k.plugins.part,1)
                k.run_until(75)
                self.assertEqual(k.plugins.stats["rotations"],2)
                self.assertEqual(k.agent.models.n,k.agent.encoded)
                expected=encode_state(k.agent)
            with Kernel215(self.root,**config) as k:
                self.assertEqual(k.plugins.part,2)
                self.assertEqual(encode_state(k.agent),expected)
                k.prepare()
                ids=k.plugins.lookup(k._world.public.site,k.agent.t+1)
                self.assertEqual(set(ids),{r['id'] for r in k.agent.episodes})

    def test_real_cli_signal(self):
        cmd=[sys.executable,"-B",str(HERE/"run215.py"),"run","--dir",str(self.root)]
        with subprocess.Popen(cmd+["--continuous","--trace"],text=True,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            try:
                self.assertEqual(json.loads(proc.stdout.readline())["seq"],1)
                proc.send_signal(signal.SIGTERM)
                out,err=proc.communicate(timeout=30)
                self.assertEqual(proc.returncode,0,err)
                last=json.loads(out.splitlines()[-1])
                self.assertEqual(last["phase"],"settled")
                n=last["settled"]
            finally:
                if proc.poll() is None:
                    proc.kill()
        self.assertGreaterEqual(n,1)
        next_status=json.loads(subprocess.check_output(cmd+["--until",str(n+2)]))
        self.assertEqual(next_status["settled"],n+2)


class LiveBoundary(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=HERE)
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.w=Habitat214(841,"switch")
        self.start={"observe":asdict(self.w.public),"gaps":self.w.gaps}

    def drive(self,backend):
        path=self.root/backend
        a=Individual215(mode="full")
        w=Habitat214(841,"switch")
        previous=None
        for target in (7,64,82):
            with Live215(path,self.start,mode="full",backend=backend) as k:
                self.assertFalse(hasattr(k._world,"law"))
                self.assertEqual(k.agent.t,a.t)
                while w.t<target:
                    req=k.request()
                    self.assertEqual(req["status"],"new")
                    action=req["intent"]
                    self.assertEqual(k.request(),{"status":"reconcile","intent":action})
                    self.assertEqual(a.decide(w.public,w.gaps),action["action"])
                    self.assertEqual(action["tokens"],a.last["tokens"])
                    self.assertEqual(action["refs"],list(a.refs))
                    r=w.step(action["action"],action["tokens"])
                    a.receive(r)
                    packet=dict(key=action["key"],receipt=asdict(r))
                    if previous:
                        self.assertEqual(k.confirm(previous)["seq"],w.t-1)
                    event=k.confirm(packet)
                    self.assertEqual(k.confirm(packet),event)
                    previous=packet
                self.assertEqual(encode_state(a),encode_state(k.agent))
        with Live215(path,self.start,mode="full",backend=backend) as k:
            self.assertEqual(k.restored,64)
            self.assertEqual(k.replayed,18)

    def test_native(self):
        self.drive("native")

    @unittest.skipUnless(GRAPH,"LangGraph not installed")
    def test_graph(self):
        self.drive("graph")

    @unittest.skipUnless(SDK,"install SDKs")
    def test_sdk(self):
        self.drive("sdk")

    def test_unconfirmed_never_acts(self):
        with Live215(self.root,self.start) as k:
            intent=k.request()["intent"]
        with Live215(self.root,self.start) as k:
            self.assertEqual(k.request(),dict(status="reconcile",intent=intent))
            with self.assertRaises(RuntimeError): k.step()
            with self.assertRaises(RuntimeError): k.execute()
            self.assertFalse(k.failed)
            r=self.w.step(intent["action"],intent["tokens"])
            valid=dict(key=intent["key"],receipt=asdict(r))
            bad=dict(key="wrong",receipt=asdict(r))
            with self.assertRaises(ValueError): k.confirm(bad)
            bad=deepcopy(valid)
            bad["receipt"]["gaps"]=[0]*5
            with self.assertRaises(ValueError): k.confirm(bad)
            self.assertEqual(k.agent.t,0)
            self.assertEqual(k.log.row(1)[1],None)
            k.confirm(valid)
        with self.assertRaises(ValueError):
            Live215(self.root,{**self.start,"gaps":[0]*5})

    def test_feedback_interrupts(self):
        for backend in (("native","graph") if GRAPH else ("native",)):
            for phase in PHASES:
                def cut(stage):
                    if stage==phase:
                        raise InterruptedError(stage)
                w=Habitat214(841,"switch")
                ref=Individual215(mode="shadow")
                act=ref.decide(w.public,w.gaps)
                r=w.step(act,ref.last["tokens"])
                ref.receive(r)
                path=self.root/(phase+backend)
                with self.assertRaises(InterruptedError):
                    with Live215(path,self.start,backend=backend,fault=cut) as k:
                        intent=k.request()["intent"]
                        k.confirm(dict(key=intent["key"],receipt=asdict(r)))
                with Live215(path,self.start,backend=backend) as k:
                    if phase=="settled": self.assertEqual(k.agent.t,1)
                    elif phase in ("effect","before_settle"):
                        self.assertEqual(k.request()["status"],"settled")
                    else:
                        item=k.request()
                        self.assertEqual(item["status"],"new" if phase=="before_intent" else "reconcile")
                        k.confirm(dict(key=item["intent"]["key"],receipt=asdict(r)))
                    self.assertEqual(encode_state(ref),encode_state(k.agent))

    def test_jsonline_control(self):
        with Live215(self.root,self.start) as k:
            i=k.request()["intent"]
            r=self.w.step(i["action"],i["tokens"])
        packets=[self.start,{"request":1},dict(key=i["key"],receipt=asdict(r)),
                 {"request":1},{"request":3},{"status":True}]
        lines="".join(dump(v)+"\n" for v in packets)
        run=subprocess.run([sys.executable,str(HERE/"run215.py"),"live","--dir",str(self.root)],
                           input=lines,capture_output=True,text=True,check=True)
        result=list(map(json.loads,run.stdout.splitlines()))
        self.assertEqual(result[1]["status"],"reconcile")
        self.assertEqual(result[2],result[3])
        self.assertIn("error",result[4])
        self.assertEqual(result[-1]["settled"],1)


if __name__=="__main__":
    unittest.main()
