"""Focused public-receipt, common-prefix and independent replay tests."""
from collections import Counter
from copy import deepcopy
from random import Random
from types import MethodType
import unittest
from unittest.mock import patch

from audit218 import record_calls
from audit220 import NoWorld
from fork223 import step
from handoff224 import alternative
from mind224 import Individual224
from prev212 import Habitat212
from rival222 import Teacher222
from rival225 import attach, Quorum225, Rival225, RULES
from rival225_check import clock, CUT, LENGTH, Witnesses, unpack
from rival225_study import calendar_id, Hold, later, opening, walk
from signals221 import cached


class RuleTest(unittest.TestCase):
    def test_confirmation(self):
        q = Quorum225()
        for i in range(5):
            q.observe(i+1, i, None, 0)
        q.observe(8, 0, 0, 1)
        q.observe(9, 1, 0, 1)
        q.observe(10, 2, 0, 0)
        q.observe(11, 2, 0, 0)
        self.assertEqual(q.balance[0], 1)
        book = {0:(1,None,7,0), 2:(0,None,10,0), 4:(0,None,4,0)}
        self.assertEqual(q.mask(11, book), {4})
        q.observe(12, 3, 0, 0)
        self.assertFalse(q.mask(12, book))
        self.assertGreater(q.until[1], 12)

    def test_newer_reversal(self):
        q = Quorum225()
        q.observe(1, "x", None, 2)
        q.observe(4, "x", 2, 3)
        q.observe(7, "x", 3, 2)
        self.assertEqual(q.cut[2:4], [7,7])
        book = {"x":(2,None,6,0), "y":(3,None,5,0), "z":(4,None,1,0)}
        original = deepcopy(book)
        self.assertEqual(q.mask(38, book), {"y"})
        self.assertFalse(q.mask(39, book))
        self.assertEqual(book, original)

    def test_control_ablates_only_early_release(self):
        a, b = Quorum225(), Hold()
        for event in [(1,"x",None,1), (2,"y",None,1), (5,"x",1,0)]:
            for r in (a,b):
                r.observe(*event)
        self.assertEqual(a.__dict__, b.__dict__)
        for r in (a,b):
            r.observe(7,"y",1,1)
        self.assertEqual(a.last, b.last)
        self.assertEqual(a.until[1], 7)
        self.assertEqual(b.until[1], 37)
        self.assertEqual(a.until[0], b.until[0])

    def test_reconstruct_from_disjoint_site_sets(self):
        for m, cls in (("local",Quorum225), ("timer",Teacher222), ("hold", Hold)):
            q, check, notes = cls(), Witnesses(m), {}
            rng = Random(32570002)
            for t in range(1,5001):
                if rng.random() < .65:
                    s = rng.randrange(20)
                    v = notes.get(s, (None,))[0]
                    y = rng.randrange(5) if v is None or rng.random()<.36 else v
                    q.observe(t,s,v,y)
                    check.delivery(t,s,y)
                    notes[s] = (y,0,t-1,0)
                self.assertEqual(sum(1 << j for j in q.mask(t,notes)),check.mask(t))

    def test_user_configuration(self):
        self.assertRaises(ValueError, Rival225, rule="observer")
        self.assertRaises(ValueError, attach, Individual224(), "local", [])
        self.assertRaises(ValueError, attach, Individual224(teacher_steps=0), "local", [(1,"x",None,3)])
        self.assertIsInstance(attach(Individual224(teacher_steps=0), "plain", []), Rival225)
        self.assertRaises(AssertionError, unpack, "AA==", 123)


class ProtocolTest(unittest.TestCase):
    def test_calendars(self):
        k = 32570003
        w, prefix = opening(k)
        full = later(k,w.law,"full")
        partial = later(k,w.law,"partial")
        self.assertEqual((len(prefix),len(full),len(partial)), (CUT,LENGTH,LENGTH))
        for c, suffix in zip(("full","partial"),(full,partial)):
            self.assertEqual(calendar_id(prefix+suffix), clock(k,c)[2])
        for i,(x,y) in enumerate(zip(full, partial, strict=True)):
            self.assertEqual(x.shock, y.shock)
            self.assertEqual(sum(x.law[s] != y.law[s] for s in x.law),
                             4*int(i < 1152 and 36 <= i % 96 < 72))

    def test_common_history(self):
        seed, rng = 32570004, 32570005
        baseline = Individual224(stream=rng)
        w, line = opening(seed)
        tail = later(seed,w.law,"partial")[:96]
        calls_ledger = Counter()
        with cached(), record_calls() as calls, patch.object(Habitat212,"__getattribute__",NoWorld.read):
            log = []
            p = walk(baseline,w,line,calls,calls_ledger,log)
            self.assertRaises(ValueError, attach, deepcopy(baseline), "timer", log[:-1])
            book = deepcopy(baseline.wm.service)
            for label in RULES:
                agent, env = deepcopy((baseline,w))
                self.assertIs(agent, attach(agent, label, log))
                outcome = walk(agent,env,tail,calls,calls_ledger)
                direct = Rival225(stream=rng, rule=label)
                other, intro = opening(seed)
                self.assertEqual(p, walk(direct,other,intro,calls,calls_ledger))
                self.assertEqual(outcome, walk(direct,other,tail,calls,calls_ledger))
                self.assertEqual(book, baseline.wm.service)
                if label == "timer":
                    # Cross-check the fixed reference against the 224 intervention.
                    saved, env = deepcopy((baseline,w))
                    saved.network222.disabled = True
                    saved.branch = "always"
                    saved.rule = Teacher222()
                    for event in log:
                        saved.rule.observe(*event)
                    saved._navigate = MethodType(alternative, saved)
                    for item, part in zip(unpack(outcome,len(tail)),tail,strict=True):
                        s = env.public.site
                        old = saved.wm.service.get(s)
                        record = step(saved, env, part, calls, calls_ledger)
                        self.assertEqual(item[:3], record)
                        if record[1]&32:
                            saved.rule.observe(saved.t, s, old[0] if old else None, saved.wm.service[s][0])


if __name__ == "__main__":
    unittest.main()
