"""Compatibility, leakage and authority tests on development cases only."""
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from copy import deepcopy
import bench227 as b
import kernel239 as kernel
from state215 import encode_state,decode_state
from lab225 import tick,monitored,clone
from mind239 import Individual239
from forecast229 import Calibration229
from social236 import Hearing236
from budget233 import Budget233
from words234 import Compiled234,packet,simple
from language234.grade import data,adapters
from nodes232 import Cells232,pattern
from prior231 import SCOPE231
from inherit231 import Returns231
from prev212 import SITES212
from choice228 import compare,options
from world235 import losses
from rights223 import E,A,P,D,G

class Local(unittest.TestCase):
    def test_public(self):
        a=Hearing236()
        s=SITES212[2]
        book={s:(1,.4,10,2.)}
        info=(13,book,s,11,1,2)
        item=packet("还是这项服务",simple)
        self.assertEqual(item[1],"Y")
        self.assertRaises(ValueError,a.accept,13,book,s,10,1,1,*item)
        a.accept(*info,*item)
        self.assertRaises(ValueError,a.accept,*info,*item)
        self.assertRaises(RuntimeError,a.accept,14,book,s,11,1,3,*item)
        self.assertEqual(a.stats["asked"],1)
        a.grade(14,s,0)
        self.assertEqual((a.stats["right"],a.stats["tested"]),(0,1))
        self.assertLess(a.summary()["weight"],.75)
        self.assertEqual(a.estimates(15,book,True),{})
        a.accept(19,book,s,11,1,3,*item)
        a.grade(31)
        self.assertEqual(a.stats["expired"],1)
        self.assertEqual(a.stats["tested"],1)
        self.assertRaises(ValueError,packet,"控制",lambda m:{"tool":"do"})
        self.assertRaises(ValueError,packet,"",simple)
        self.assertRaises(ValueError,packet,"X"*321,simple)

    def test_language(self):
        r=data()
        a=adapters(r)
        self.assertEqual(len(r),120)
        self.assertTrue(all(d("未见过的特例")=="U" for d in a.values()))
        self.assertRaises(ValueError,Compiled234,[("x","U"),("x","Y")])

    def test_calendar(self):
        q=Calibration229()
        f=(1.,2.,3.,3.)
        self.assertTrue(q.prepare(0,(0,),f))
        for k in range(1,13):
            q.settle(k,k<=3)
            if k==5:self.assertFalse(q.prepare(k,(0,),f))
            if k==6:self.assertTrue(q.prepare(k,(0,),f))
            if k<12:self.assertFalse(q.cells)
        self.assertEqual(q.last,(1,(0,),f,3))
        self.assertEqual(q.errors,[4.,1.,0.,0.])
        self.assertEqual(len(q.jobs),1)
        self.assertEqual(q.predict(1.,(0,))[3],1.)
        z=Returns231()
        z.receive(4,5,1,2,2)
        self.assertEqual(z.scope(15,SCOPE231),6)
        self.assertEqual(z.scope(16,SCOPE231),0)
        z.receive(18,5,2,1,1)
        z.receive(19,6,3,4,1)
        self.assertEqual(z.scope(19,SCOPE231),0)

    def test_projection(self):
        self.assertEqual(losses((.76,0,0,0,0),(0,)*5,(4,0,.2)),(3,0))
        self.assertEqual(losses((1.,.8,0,0,0),(0,)*5,(1,0,.3),(3,1,.2)),(2,0))
        self.assertEqual(losses((1.,0,0,0,0),(.1,0,0,0,0),(1,0,.4))[0],11)
        ref=dict(cmd=1,point=5,lo=4,hi=6,cap=.1,eta=2)
        alt=dict(cmd=2,point=1,lo=0,hi=2,cap=.3,eta=4)
        judge=lambda x:compare(ref,x,high=True,kind="local",supported=False,
                                   settings=options("adaptive239"))
        self.assertFalse(judge(alt)["permit"])
        self.assertIsNone(judge(ref))
        self.assertTrue(judge(dict(alt,cap=.2))["permit"])
        self.assertFalse(judge(dict(alt,cap=.2,hi=4))["permit"])
        self.assertRaises(ValueError,Individual239,world_kind="hidden")

    def test_capacity(self):
        b=Budget233()
        for i in range(8):self.assertTrue(b.acquire(i,3))
        self.assertFalse(b.acquire(8,2))
        self.assertTrue(b.acquire(32,3))
        self.assertEqual(b.peak,24)
        z=Cells232()
        for x in range(3200):
            z.expire(x)
            key=(bool(x&1),bool(x&2),bool(x&4),x%5)
            z.learn(x,key,int(x%5==0))
            for row in z.leaves.values():
                m=row[-1]
                self.assertTrue(m&E and (not m&D or m&P) and (not m&P or m&A))
        self.assertLessEqual(len(z.leaves),24)
        self.assertGreater(z.n["recycle"],0)
        z.expire(4096)
        self.assertEqual(z.leaves,{})

class Probe(unittest.TestCase):
    def test_forced_equals_rule(self):
        a=Individual239(stream=73)
        b0=b.actor("rule227",73)
        self.assertRaises(ValueError,a.force_rule_once)
        with monitored() as tools:
            w,parts=b.prev.world(33890101,"split",2240)
            z,_=b.prev.world(33890101,"split",2240)
            for part in parts:
                for i in range(part.count):
                    if a.t>=1024:a.force_rule_once()
                    x=tick(a,w,part,tools)
                    y=tick(b0,z,part,tools)
                    self.assertEqual((x,w.gaps),(y,z.gaps))
                    if a.t in (342,1024,1407):
                        blob=encode_state(a)
                        a=decode_state(blob)
                        self.assertEqual(encode_state(a),blob)
                    if a.t>1024:
                        b.permissions(a,x)
                        self.assertEqual(set(a.trace239["actual"]),set(a.trace239["rule"]))
                        self.assertEqual(set(a.trace239["rule"]),set(b0._report222["mask"]))
        self.assertGreater(a.counters239["would_change"],0)
        self.assertEqual(a.counters239["changed"],0)
        self.assertRaises(RuntimeError,a.configure239,"alpha230")
        a.force_rule_once()
        self.assertRaises(ValueError,a.force_rule_once)
        self.assertRaises(ValueError,a.suppress227,"both")

    def test_disable_filter(self):
        a=Individual239(stream=73,mode="nofilter239")
        w,parts=b.prev.world(33890101,"split",2240)
        line=[p for p in parts for _ in range(p.count)]
        with monitored() as tools:
            b.prev.previous.warm(a,w,line,tools)
            self.assertRaises(RuntimeError,a.configure239,"adaptive239")
            for part in line[1024:1272]:
                tick(a,w,part,tools)
                self.assertEqual(a.trace239.get("scope",31),31)
        self.assertFalse(a.return231.events)
        self.assertTrue(a.cells232.pool and all(k[2] for k in a.cells232.pool))
        a.disable_external_votes()
        with monitored() as tools:
            for p in line[1272:1290]:
                tick(a,w,p,tools)
                self.assertIsNone(a.question239())
                self.assertEqual(a.trace239["choice"],"reference")

    def test_accounting(self):
        a=Individual239(stream=73)
        w,parts=b.prev.world(33890101,"split",2240)
        line=[p for p in parts for _ in range(p.count)]
        with monitored() as tools:
            b.prev.previous.warm(a,w,line,tools)
            p=a.network222.program
            self.assertFalse(a.teacher222 or p.book or p.search or p._target or p._clock)
            c,v=clone(a,w)
            c.configure239("reference239")
            notes=0
            for part in line[1024:]:
                q=a.question239()
                if q:
                    held=deepcopy(a.wm.service)
                    a.hear239(q,a.t,"已经改为只收行李",simple)
                    notes+=1
                    self.assertEqual(a.wm.service,held)
                mark=tick(a,w,part,tools)
                b.permissions(a,mark)
                info=a.trace239
                self.assertEqual(a._report222["mask"],info["actual"])
                if info["choice"]!="reference":
                    self.assertTrue(info["verified_command"])
                    self.assertTrue(info["comparisons"][info["choice"]]["permit"])
                info.clear()
                self.assertTrue(a.trace239)
                if a.t==1289:
                    a=decode_state(encode_state(a))
            self.assertGreater(notes,0)
            self.assertEqual(notes,a.dialogue236.stats["asked"])
            self.assertGreater(a.counters239["changed"],0)
            self.assertLessEqual(a.cost233.peak,24)
            self.assertEqual(a.cal229.events,a.cal229.graded+len(a.cal229.jobs))
            self.assertGreater(a.cal229.graded,0)
            self.assertTrue(a.teacher222 is None)
        a.freeze()
        self.assertRaises(RuntimeError,a.force_rule_once)
        self.assertFalse(a.dialogue236.active or a.cal229.jobs)

class Log(unittest.TestCase):
    def test_recorded_input(self):
        from tempfile import TemporaryDirectory
        kw=dict(scene="pulses",seed=33890600)
        with TemporaryDirectory() as folder:
            with kernel.Kernel239(folder,**kw) as k:
                k.run_until(1025)
                q=k.agent.question239()
                self.assertTrue(q)
                intent=k.issue_with_testimony(q,1025,*packet("已经改卖其他物品",simple))
                self.assertTrue("public239" in intent)
                self.assertRaises(RuntimeError,k.issue_with_testimony,q,1025,*packet("没变",simple))
                state=encode_state(k.agent)
            with kernel.Kernel239(folder,**kw) as k:
                self.assertEqual(encode_state(k.agent),state)
                self.assertEqual(intent,k.issue())
                k.step()
                self.assertEqual(k.agent.dialogue236.stats["asked"],1)
                self.assertEqual(k.agent.dialogue236.serial,1025)
                saved=encode_state(k.agent)
            for rebuild in (False,True):
                with kernel.Kernel239(folder,**kw,rebuild=rebuild) as k:
                    self.assertEqual(k.agent.t,1026)
                    self.assertEqual(encode_state(k.agent),saved)
                    self.assertEqual(k.agent.dialogue236.serial,1025)

if __name__=="__main__":
    unittest.main(verbosity=2)
