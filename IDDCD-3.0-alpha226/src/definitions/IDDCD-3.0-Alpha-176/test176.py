"""Checks with new, non-experimental seeds and original agent interfaces."""
import json
import unittest
from collections import defaultdict
from dataclasses import replace
from random import Random
import base175 as b
from gate176 import Gate176,Session176
from online176 import Online176,Agent176,prepare176
from live176 import command176,send176,restore176,build176
from confirm176 import Confirmation176
from worlds176 import LABEL176,make176,play176,BRANCH176


def clone(obj):
    return json.loads(json.dumps(obj,allow_nan=False))


def packet(user):
    return clone(command176(user,dict(op="save"),{})[1])


class Checks176(unittest.TestCase):
    def gate(self,mode="auto"):
        rows=[b.Evidence174((k%2,),float(k%2)) for k in range(256)]
        return Gate176(("zone",),rows,mode=mode)

    def test_01_parent(self):
        self.assertTrue(issubclass(Agent176,b.Agent175))
        self.assertIs(Agent176.step,b.Agent175.step)
        self.assertTrue(issubclass(Online176,b.Online175))
        self.assertEqual(len(set(b.ROLES174)),6)

    def test_02_fallback(self):
        g=Gate176(("x",))
        h=b.Gate175(("x",),seed=176)
        for i in range(42):
            q=g.decide((i%3,),.7)
            self.assertEqual(q,h.decide((i%3,),.7))
            val=float(i%2) if q.open else None
            self.assertEqual(g.settle(i+1,val),h.settle(i+1,val))
        self.assertEqual(g.total["receipts"],42)
        self.assertEqual(g.snapshot(),Gate176.restore(clone(g.snapshot())).snapshot())

    def test_03_scope_and_receipts(self):
        g=self.gate()
        u=g.quote((1,),.7)
        self.assertEqual(g.issued,0)
        self.assertEqual(u,g.quote((1,),.7))
        outside=g.decide((999,),.7)
        self.assertFalse(outside.support)
        self.assertEqual(outside.weights,(0.,0.,0.,0.,1.))
        self.assertRaises(ValueError,g.commit,u)
        prior=g.post
        g.settle(1,0.)
        self.assertEqual(prior,g.post)
        self.assertRaises(ValueError,g.settle,1,0.)
        q=g.decide((1,),.3,False)
        self.assertFalse(q.open)
        self.assertRaises(ValueError,g.settle,2,.4)
        g.settle(2,None)
        self.assertRaises(ValueError,g.quote,(float("nan"),),.7)

    def test_04_ordered_replay(self):
        def empty():
            v=self.gate()
            for i in range(28):
                v.decide((i%2,),0.)
            return v
        g,h=empty(),empty()
        keys=list(range(1,29))
        for k in keys:
            g.settle(k,float(k%3!=1))
        Random(72).shuffle(keys)
        for k in keys:
            h.settle(k,float(k%3!=1))
        self.assertEqual(g.post,h.post)
        self.assertEqual(g.cache,h.cache)
        self.assertEqual(g.journal,h.journal)
        v=self.gate()
        for i in range(40):
            v.decide((1,),0.)
        s=v.post
        self.assertEqual(v.settle(1,0.),"expired")
        self.assertEqual(v.post,s)
        self.assertEqual(len(v.journal),33)
        self.assertEqual(v.settle(8,0.),"updated")

    def test_05_revoke_and_restore(self):
        g=self.gate()
        for i in range(60):
            q=g.decide((1,),0.)
            g.settle(q.ticket,0.)
        self.assertTrue(g.revoked)
        self.assertFalse(g.reversed)
        self.assertEqual(g.quote((1,),.5).weights[0],0.)
        for i in range(96):
            q=g.decide((i%2,),0.)
            g.settle(q.ticket,float(i%2==0))
        self.assertTrue(g.reversed)
        for i in range(100):
            q=g.decide((i%2,),0.)
            g.settle(q.ticket,float(i%2))
        self.assertFalse(g.revoked or g.reversed)
        self.assertGreater(g.total["restores"],0)
        self.assertLessEqual(len(g.cache[0]),128)
        self.assertGreater(g.quote((1,),.5).weights[0],0.)

    def test_06_confirm(self):
        for mode in ("stop","full","passive"):
            a=Confirmation176(mode)
            self.assertFalse(a.request(1,1,False,.1))
            a.activate(2)
            for i in range(2,44):
                if a.request(i,i%2,True,.1):
                    a.receive(i,i%2==0,i+1)
            self.assertEqual(a.state,"confirmed")
            self.assertEqual(a.sent,[19,2] if mode=="stop" else [20,10])
            self.assertRaises(ValueError,a.receive,1,True,55)
        a=Confirmation176()
        a.activate(1)
        for i in range(1,3):
            self.assertTrue(a.request(i,0,False,.1))
            a.receive(i,False,i+1)
        self.assertEqual(a.state,"rejected")
        self.assertEqual(a.extra,2)

    def test_07_decision_time(self):
        seed=3141
        layout,rows,cost=b.practice_shift174(seed)
        prefixes=[]
        for s in BRANCH176[:-1]:
            z,pre=play176(seed,rows,list(make176(seed,s,layout)),"auto",192)
            prefixes.append(pre)
        self.assertTrue(all(v==prefixes[0] for v in prefixes))

    def test_08_real_plan_parity(self):
        seed=902
        layout,rows,_=b.practice_shift174(seed)
        tape=list(make176(seed,"return",layout))
        expected,trace=play176(seed,rows,tape,"auto",192)
        g=Session176(b.DIMS174,rows,seed=seed,reuse=b.Reuse174(method="off"))
        owed=defaultdict(list)
        score=0.
        for j,r in enumerate(tape):
            for t,y in owed.pop(j,()):
                g.settle(t,y)
            read=b.Sales172(((r.truth if r.correct else -r.truth,),))
            z=g.solve(b.CLAIM174,r.terms,read,r.cue,b.COST174*r.unit)
            self.assertEqual(sum(read.spent),int(z["meta"]["open"]))
            self.assertEqual(sum(read.spent),z["work"])
            y=int(r.truth>0)
            delta=(r.terms.rows[z["action"]][y]-r.terms.rows[z["direct"]][y]
                   -z["fees"]-z["computation"])/r.unit
            self.assertAlmostEqual(delta,z["work"]*r.gain())
            if j>=192:
                score+=b.PASS174+delta
            owed[j+r.late].append((j+1,r.truth))
            if j in (44,220,355):
                g=restore176(packet(g))
        for j in sorted(owed):
            for t,y in owed[j]:
                g.settle(t,y)
        self.assertAlmostEqual(expected["net"],score/384)
        self.assertEqual(expected["revocations"],g.gate.total["revocations"])
        self.assertFalse(g.pending)

    def test_09_inflight(self):
        rows=[b.Evidence174((float(k%2),)+(.1,)*len(b.HEAD174),float(k%2)) for k in range(256)]
        u=Session176(("x",),rows)
        law,terms=b.puzzle174()
        u.solve(law,terms,lambda j,k:-1,(1,),.003)
        z=u.start(law,terms,(1,),.003)
        self.assertEqual(z["op"],"query")
        self.assertEqual(u.settle(1,-1)["state"],"queued")
        v=restore176(packet(u))
        while z["op"]=="query":
            args=(z["ticket"],z["index"],z["source"],-1)
            z=u.observe(*args)
            self.assertEqual(z,v.observe(*args))
        self.assertEqual(packet(u),packet(v))
        bad=packet(v)
        bad["content"]["state"]["format"]=175
        self.assertRaises(ValueError,restore176,bad)

    def test_10_unknown_replay(self):
        for probe in (True,False):
            u=Online176(2,seed=229,probe=probe)
            for task,c in b.deployment174(229,12):
                z=u.start(task.cue,task.contract,c)
                read=b.Sales172(task.tapes)
                while z["op"]=="query":
                    clone=restore176(packet(u))
                    self.assertEqual(u.status(),clone.status())
                    i=z["source"]
                    args=(z["ticket"],z["index"],i,read(i,z["source_index"]))
                    z=u.observe(*args)
                    self.assertEqual(clone.observe(*args),z)
                v=restore176(packet(u))
                self.assertEqual(u.settle(z["ticket"],task.answer),v.settle(z["ticket"],task.answer))
                self.assertEqual(packet(u),packet(v))

    def test_11_export(self):
        u=build176(labels=("a","b"))
        law,terms=b.puzzle174()
        z=u.solve(law,terms,lambda j,k:-1,(.1,.2),.003)
        self.assertRaises(ValueError,send176,u)
        u.settle(z["ticket"],-1)
        packet=clone(send176(u))
        v=build176(labels=("b","a"),packet=packet)
        self.assertEqual(v.gate.source[0].x[:2],(.2,.1))
        self.assertEqual(len(v.pending),0)
        self.assertRaises(ValueError,build176,labels=("c","b"),packet=packet)
        self.assertEqual(b.receive174(packet,("b","a")),v.gate.source)

    def test_12_original_motor_and_roles(self):
        seed=501
        world=b.ENGINE174.Bundle171(seed)
        actor,lab=prepare176(world)
        reference,oldlab=b.prepare174(b.ENGINE174.Bundle171(seed))
        self.assertEqual(actor.serial,reference.serial)
        self.assertEqual(lab.actions,oldlab.actions)
        self.assertEqual(actor.clock,reference.clock)
        agents,stats=b.controllers174(seed)
        session=Session176(b.VISIBLE174,agents["joint"].gate.source,seed=seed)
        session.bank=agents["guard"].bank
        memory=b.memory172()
        for scene in b.SCENES174:
            env,review,screen=b.inputs172(world,scene)
            ref=world.references(env)
            readings=tuple(ref(i) for i in range(3))
            for name in b.ROLES174:
                for observer in ("A","B"):
                    def source():
                        return b.ENGINE174.ReferenceSource171(readings)
                    args=memory,screen,observer,name
                    focus,z=actor.transfer_role(*args,source(),8,controller=session,frozen=True)
                    key="guard" if z["meta"]["plan"] else "skip"
                    prior,v=reference.transfer_role(*args,source(),8,controller=agents[key],frozen=True)
                    self.assertEqual(focus,prior)
                    for k in ("history","action","work","computation","fees","occupied","target"):
                        self.assertEqual(z[k],v[k])
        self.assertEqual(session.gate.issued,0)


if __name__=="__main__":
    unittest.main(verbosity=2)
