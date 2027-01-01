"""End-to-end development contracts, without touching a held-out seed."""
from copy import deepcopy
from contextlib import contextmanager
from random import Random
import sys
from unittest import TestCase, main
from unittest.mock import patch
from bench225 import warm, follow
from calibrate221 import world
from horizon224 import unpack
from kernel226 import Individual226
from lab225 import monitored, tick, clone
from mind225 import Individual225
from rights223 import E, A, P, D, G
from state215 import encode_state, decode_state


class Loop(TestCase):
    @classmethod
    def setUpClass(cls):
        a = Individual226(stream=317)
        w, parts = world(32600000,"pair",2240)
        cls.line = [p for p in parts for _ in range(p.count)]
        with monitored() as tools:
            path, receipts = warm(a,w,cls.line,tools)
        cls.agent, cls.habitat = a, w
        cls.head, cls.events = path, receipts

    def run_branch(self, mode):
        a,w = clone(self.agent,self.habitat)
        a.mode226 = mode
        with monitored() as tools:
            row = follow(a,w,self.line,tools)
        return row,a

    def test_empty_path_same_as_225(self):
        a = Individual225(stream=317)
        w = world(32600000,"pair",2240)[0]
        with monitored() as tools:
            head, events = warm(a,w,self.line,tools)
            expected = follow(a,w,self.line,tools)
        row,b = self.run_branch("empty226")
        self.assertEqual((head,events),(self.head,self.events))
        self.assertEqual(row,expected)
        self.assertEqual(a.wm.service,b.wm.service)
        self.assertEqual(a._report222,b._report222)

    def test_no_donor_module_after_withdrawal(self):
        a,w = clone(self.agent,self.habitat)
        g = a.network222
        self.assertFalse(g.program.search or g.program.book or g.examples or g.imitation)
        self.assertIsNone(a.teacher222)
        self.assertEqual(g.program.chosen.expr,(2,0,24,6))
        with monitored() as tools, patch.dict(sys.modules,{"rival222":None,"rival226":None}):
            for p in self.line[1024:1190]:
                tick(a,w,p,tools)
                if a._report226["rights"] & D:
                    self.assertFalse(a._report225["voted"] or any(r&D for r in g.rights.values()))
        self.assertGreater(g.program.stats["used"],0)
        self.assertEqual(g.program.labels,g.stats["teacher_labels"])
        self.assertEqual(g.program.fit+g.program.holdout,g.stats["teacher_positive"])

    def test_journal_with_eligibility_survives(self):
        a,w = clone(self.agent,self.habitat)
        b,v = clone(self.agent,self.habitat)
        b = decode_state(encode_state(b))
        with monitored() as tools:
            for part in self.line[1024:1320]:
                self.assertEqual(tick(a,w,part,tools),tick(b,v,part,tools))
                self.assertEqual(a.trace226,b.trace226)
                self.assertEqual(a.forecasts226(),b.forecasts226())
        self.assertEqual(a.report226(),b.report226())
        self.assertEqual(a.wm.service,b.wm.service)
        a.enter()
        self.assertFalse(a.network222.duration.open or a.network222.duration.last)
        self.assertIsNone(a.teacher222)
        self.assertTrue(a.network222.program.sealed)
        with monitored() as tools:
            tick(a,w,self.line[1320],tools)

    def test_cap_and_mute_keep_observation(self):
        a,w = clone(self.agent,self.habitat)
        b,v = clone(self.agent,self.habitat)
        b.mode226 = "mute226"
        a.limit226(E|A|P|G)
        with monitored() as tools:
            for part in self.line[1024:1230]:
                self.assertEqual(tick(a,w,part,tools),tick(b,v,part,tools))
                self.assertEqual(a.trace226,b.trace226)
                self.assertEqual(a._report226["source"],"225")
        self.assertGreater(a.network222.program.checked,self.agent.network222.program.checked)
        self.assertTrue(a.network222.program.stats["proposals"])

    def test_noopen_changes_only_execution_at_first_gate(self):
        a,w = clone(self.agent,self.habitat)
        b,v = clone(self.agent,self.habitat)
        b.mode226 = "noopen226"
        with monitored() as tools:
            for part in self.line[1024:]:
                x,y = tick(a,w,part,tools),tick(b,v,part,tools)
                first,other = dict(a._report226),dict(b._report226)
                release = first.pop("released")
                self.assertEqual(other.pop("released"),())
                self.assertEqual(first,other)
                if release:
                    self.assertEqual(set(b._report225["hold"])-set(a._report225["hold"]),set(release))
                    return
                self.assertEqual(x,y)
                self.assertEqual(vars(a.network222.duration),vars(b.network222.duration))
        self.fail("development fixture needs at least one eligible release")


if __name__ == "__main__":
    main()
