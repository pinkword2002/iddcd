"""Boundary checks for 216. No external service or pre-computed benchmark is used."""
from collections import deque
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from bench216 import group, simulate
from fork216 import schedule, pair
from kernel216 import Kernel216, Live216
from memory215 import event215
from mind216 import Individual216
from prev212 import Percept212, Receipt212
from regulator216 import Adapt216
from scenes214 import Habitat214
from state215 import encode_state,decode_state,dump

SITE=(False,0,1)
GAPS=(.42,.32,.25,.19,.13)
ZERO=(0.,)*5


class Assignment(unittest.TestCase):
    def test_double_miss_one_label(self):
        o=Percept212(SITE)
        a=Individual216()
        first=a.decide(o,GAPS)
        self.assertIn(first,(4,5))
        r=Receipt212(1,first,SITE,GAPS,ZERO,ZERO,o)
        a.receive(r)
        self.assertEqual((a.reg.closed,a.encoded,a.models.n),(0,1,1))
        self.assertEqual(a.counterfactual()["would_serve"],None)
        second=a.decide(o,GAPS)
        self.assertEqual(second,9-first)
        self.assertEqual(a.last["kind"],"trial")
        before=encode_state(a)
        with self.assertRaises(ValueError):
            a.receive(r)
        self.assertEqual(before,encode_state(a))
        a.receive(replace(r,serial=2,action=second))
        self.assertEqual((a.reg.closed,a.reg.no_service,a.encoded,a.models.n),(1,1,1,1))
        self.assertEqual(a.reg.pending,None)
        self.assertEqual(a.retry_count,1)

    def test_unready_is_censored(self):
        o=Percept212(SITE)
        a=Individual216()
        press=a.decide(o,GAPS)
        a.receive(Receipt212(1,press,SITE,GAPS,ZERO,ZERO,replace(o,ready=False)))
        self.assertIsNone(a.reg.pending)
        self.assertEqual((a.reg.closed,a.encoded),(0,1))

    def test_prequential_switches(self):
        x=Adapt216(714)
        with self.assertRaises(ValueError):
            x.finish(1,SITE,x.probs(SITE),None)
        self.assertEqual(x.closed,0)
        def feed(site,y):
            before=x.probs(site)
            x.finish(1+x.closed,site,before,y)
        for _ in range(18):
            feed(SITE,False)
        self.assertEqual(x.policy,"economy")
        for _ in range(9):
            feed(SITE,True)
        self.assertEqual(x.policy,"common")
        for i in range(80):
            feed((False,i%2,1),bool(i%2))
        self.assertEqual((x.policy,x.feature),("contrast",1))
        self.assertLess(x.probs(SITE)[3],x.probs((False,1,1))[3])
        for i in range(150):
            feed((False,i%2,1),False)
        self.assertEqual((x.policy,x.feature),("economy",None))
        times=[s[0] for s in x.switch_log]
        self.assertTrue(all(v-u>=4 for u,v in zip(times,times[1:])))
        self.assertGreaterEqual(len(times),3)

    def test_limits_and_reuse(self):
        for settings in ({"cap":0},{"cap":7},{"budget":3},{"budget":-1},{"window":33},
                         {"mode":"bad"},{"actor":"../A"}):
            with self.assertRaises(ValueError):
                Individual216(**settings)
        a=Individual216()
        a.t=48
        a.scope.direct[SITE]=(0,2,1)
        for _ in range(9):
            a.reg.grade_key(2,True)
        act,why=a._choose_key(Percept212(SITE),GAPS,False)
        self.assertEqual((act,why["route"],a.reg.saved_reads),(5,"familiar",1))
        self.assertEqual(a.calls,0)

    def test_exploration_epoch_clock(self):
        a=Individual216()
        w=Habitat214(2160260,"switch")
        for _ in range(380):
            act=a.decide(w.public,w.gaps)
            a.receive(w.step(act,a.last["tokens"]))
        self.assertGreater(a.queries215,0)
        prior=(a.reg.rng.getstate(),tuple(a.reg.costs),a.encoded,a.t)
        a.enter()
        self.assertEqual(prior,(a.reg.rng.getstate(),tuple(a.reg.costs),a.prior_encoded,a.t))
        self.assertEqual((a.epoch,a.encoded,a.models.n,len(a.episodes),a.reg.closed),(1,0,0,0,0))
        self.assertEqual(a.reg.mem,{})
        self.assertFalse(a.reg.groups)


class Memory(unittest.TestCase):
    def agent(self,mode="adaptive"):
        a=Individual216(mode=mode)
        a.t=50
        a.focal=(0,1)
        a.episodes.append(event215("A",0,42,SITE,4,False))
        a._trace=dict(strategy="economy",axis=None)
        a._intervention="read"
        a._grade=None
        return a

    @staticmethod
    def score(a,urgent=False):
        return a._memory(SITE,0,.5,.51,.5,1.,GAPS,urgent)

    def test_filtering_is_not_erasure(self):
        a=self.agent()
        a.reg.barrier=45
        self.assertEqual(self.score(a),.51)
        self.assertGreater(a.trace216["raw_change"],0.)
        self.assertTrue(a.trace216["blocked"])
        self.assertEqual(len(a.episodes),1)
        b=self.agent("unguarded")
        b.reg.barrier=45
        self.assertLess(self.score(b),.5)
        self.assertTrue(b.trace216["reversal"])
        self.assertEqual(b.models.n,0)

    def test_reliable_need_and_filter(self):
        a=self.agent()
        self.assertEqual(self.score(a,True),.51)
        self.assertIn("protect-need",a.trace216["reasons"])
        b=self.agent()
        for _ in range(5):
            b.reg.grade_memory(("economy",True),.2,.8,False)
        self.assertEqual(self.score(b),.51)
        self.assertIn("poor-prediction",b.trace216["reasons"])
        c=self.agent()
        c.episodes.append({**c.episodes[0],"success":True})
        self.assertEqual(self.score(c),.51)
        self.assertEqual(c.bindings[0]["refs"],())
        self.assertIsNone(c._grade)

    def test_budget_first_even_at_intervention(self):
        a=self.agent()
        a.reg.costs=deque(range(40,50))
        self.assertEqual(self.score(a),.51)
        self.assertEqual(a.trace216["gate"],"budget")
        self.assertEqual(a.queries215,0)

    def test_independent_branches(self):
        seed=2160262
        t,_,_=schedule(seed,"clean")
        a=Individual216()
        w=Habitat214(seed,"clean")
        n=min(t)
        for _ in range(n-1):
            act=a.decide(w.public,w.gaps)
            a.receive(w.step(act,a.last["tokens"]))
        prev=encode_state((a,w))
        row=pair(a,w,n,t[n])
        self.assertEqual(prev,encode_state((a,w)))
        self.assertEqual(row,pair(a,w,n,t[n]))

    def test_control_costs_and_fixed_seed(self):
        row=group(("switch",2160287,("adaptive","mute","monitor","always","fixed"),352,False))
        policies=row["arms"]
        self.assertEqual(policies["mute"]["reads"],0)
        self.assertGreater(policies["monitor"]["reads"],0)
        self.assertEqual(policies["fixed"]["switched"],0)
        self.assertLessEqual(policies["adaptive"]["peak_read"],10)
        self.assertEqual(policies["adaptive"],simulate("adaptive","switch",2160287,352))


class Recovery(unittest.TestCase):
    def test_snapshot_pending_and_repeated_request(self):
        a=Individual216()
        w=Habitat214(2160263,"burst")
        for i in range(450):
            act=a.decide(w.public,w.gaps)
            if a.trace216["read"]:
                seen=encode_state(a)
                copy=decode_state(seen)
                self.assertEqual(act,copy.decide(w.public,w.gaps,lookup=self.fail))
                self.assertEqual(encode_state(copy),seen)
                self.assertEqual(copy.trace216,a.trace216)
                changed=copy.explain()
                changed["control216"]["trace"]["reasons"].append("foreign")
                self.assertEqual(encode_state(copy),seen)
                view=copy.perspectives()
                self.assertEqual(len(view["six"]),6)
                r=w.step(act,a.last["tokens"])
                copy.receive(r)
                a.receive(r)
                self.assertEqual(encode_state(a),encode_state(copy))
                return
            a.receive(w.step(act,a.last["tokens"]))
        self.fail("no eligible request")

    def test_live_stream_recovery_during_memory_lookup(self):
        w=Habitat214(2160264,"switch")
        start=dict(observe=asdict(w.public),gaps=w.gaps)
        with TemporaryDirectory() as folder:
            with Live216(folder,start,mode="adaptive") as k:
                for _ in range(420):
                    m=k.request()
                    intent=m["intent"]
                    r=w.step(intent["action"],intent["tokens"])
                    packet=dict(key=intent["key"],receipt=asdict(r))
                    if intent["trace216"]["read"]:
                        break
                    k.confirm(packet)
                else:
                    self.fail("no memory request")
                self.assertEqual(k.status()["phase"],"intent")
                paid=k.agent.queries215
                with self.assertRaises(RuntimeError):
                    k.execute()
            with Live216(folder,start,mode="adaptive") as k:
                joined=k.request()
                self.assertEqual(joined["status"],"reconcile")
                self.assertEqual(joined["intent"],intent)
                self.assertEqual(k.agent.queries215,paid)
                before=encode_state(k.agent)
                with self.assertRaises(ValueError):
                    k.confirm({**packet,"key":"wrong"})
                self.assertEqual(encode_state(k.agent),before)
                first=k.confirm(packet)
                state=encode_state(k.agent)
                self.assertEqual(dump(first),dump(k.confirm(packet)))
                self.assertEqual(encode_state(k.agent),state)
                self.assertEqual(k.agent.queries215,paid)
                self.assertEqual(k.agent.t,r.serial)

    def test_profiles_cannot_mix(self):
        with TemporaryDirectory() as root:
            path=Path(root)/"local"
            with Kernel216(path,mode="adaptive") as k:
                k.run_until(72)
                state=encode_state(k.agent)
            with self.assertRaises(ValueError):
                Kernel216(path,mode="mute")
            with Kernel216(path,mode="adaptive") as k:
                self.assertEqual(encode_state(k.agent),state)
                self.assertEqual(k.status()["recovered_from"],64)


if __name__=="__main__":
    unittest.main()
