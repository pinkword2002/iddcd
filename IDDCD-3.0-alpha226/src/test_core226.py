"""Exercise clocks, censoring, quarantine, custody and the single-observer boundary."""
from copy import deepcopy
from dataclasses import asdict
import json
import math
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from induce226 import Induction226, Clause226, GRAMMAR
from kernel226 import Kernel226, Live226, study_id
from mind226 import Individual226, MODES
from mind225 import Individual225
from recovery226 import Duration226, lifetime, PRIOR, survival, AGE
from rights223 import E, A, P, D, G, ALL
from rights226 import Rights226
from rival222 import Teacher222
from state215 import encode_state, decode_state
from world221 import World221


def sample():
    q = Duration226()
    for t, s, k, v in [(1,"Y",None,0),(2,"X",None,0),(4,"X",0,0),
                        (10,"X",0,1),(13,"X",1,1),(17,"X",1,0)]:
        q.observe(t, s, k, v)
    return q


class Times(TestCase):
    def test_monotone(self):
        for lo in (0, 8, 60, 144):
            for a in (lo, lo+7, lo+70):
                for ratio in (.1,1.,8.):
                    pred = lifetime(PRIOR,lo,a,ratio,(0,1,8,24,48,96,150))
                    self.assertEqual(list(pred),sorted(pred,reverse=True))
                    self.assertTrue(0 < pred[-1] < pred[0] <= 1)
                    if a == lo:
                        self.assertEqual(pred[0],1.)
        self.assertRaises(ValueError, lifetime, PRIOR, 5, 3, 1.)

    def test_censoring_retains_last_real_lower_bound(self):
        q = Duration226()
        q.observe(1,"a",None,0)
        q.observe(2,"a",0,1)
        blank = deepcopy(q)
        blank.advance(2+AGE+1)
        self.assertEqual(blank.tally["silent"],1)
        self.assertEqual(blank.tally["updates"],0)
        self.assertAlmostEqual(sum(blank.mass[0]),0.)
        q.observe(15,"a",1,1)
        q.advance(2+AGE)
        self.assertEqual(sum(q.mass[0]),0)
        q.advance(3+AGE)
        self.assertEqual((q.tally["right"],q.tally["updates"]),(1,1))
        for i, w in enumerate(q.mass[0]):
            scale = (5,15,36,84,220,None)[i]
            z = scale**2/(13**2+scale**2) if scale else 1.
            self.assertAlmostEqual(w, PRIOR[i]*z/survival(PRIOR,13))
        self.assertFalse(q.open)

    def test_interval_and_run_replacement(self):
        q = sample()
        self.assertEqual(q.returned["X"],((0,1,10,13,True,False),17))
        self.assertEqual(q.tally["updates"],1)
        self.assertAlmostEqual(sum(q.mass[1]),1.)
        self.assertEqual(q.mass[1][-1],0.)
        self.assertEqual(q.change[0],"return")
        q.observe(18,"X",0,0)
        self.assertEqual(q.returned["X"][1],17)
        q.observe(19,"X",0,1)
        self.assertNotIn("X",q.returned)
        self.assertEqual(q.tally["reversal"],1)
        self.assertEqual(q.open["X"][2],19)
        self.assertRaises(ValueError,q.advance,19)

    def test_single_site_does_not_multiply(self):
        q = Duration226()
        q.observe(1,"a",None,0)
        q.observe(2,"b",None,0)
        q.observe(3,"a",0,1)
        q.observe(4,"b",0,1)
        q.observe(5,"b",1,0)
        f = q.forecast("a")
        self.assertLess(f[0],q.forecast("a",share=False)[0])
        for t in (7,10,13):
            q.observe(t,"b",0,0)
            self.assertEqual(q.signal(q.open["a"]),(1,0))
        q.observe(14,"a",1,1)
        self.assertEqual(q.signal(q.open["a"]),(0,0))
        self.assertEqual(q.tally["updates"],1)
        q.advance(21)
        self.assertEqual(q.returned,{})

    def test_third_role_quarantines_interval(self):
        q = Duration226()
        for t, (old,new) in enumerate(((None,0),(0,1),(1,2),(2,0)),1):
            q.observe(t,"a",old,new)
        self.assertEqual(q.tally["third"],1)
        self.assertEqual(q.tally["updates"],0)
        self.assertEqual(q.evidence("b",0,1)[1],"unknown")

    def test_reuse_requires_specific_version(self):
        q = sample()
        b = {"Y":(0,1,0,1),"X":(0,1,16,3)}
        before = deepcopy(b)
        z = deepcopy(q)
        left = q.release(b,("Y",),True,"adaptive226")
        right = z.release(b,("Y",),True,"noopen226")
        self.assertEqual((left[0],right[0]),(("Y",),()))
        self.assertEqual(left[1],right[1])
        self.assertEqual(vars(q),vars(z))
        z.observe(18,"Y",0,1)
        self.assertEqual(z.tally["tested"],1)
        self.assertEqual(q.release(b,("X",),False,"adaptive226")[0],())
        self.assertEqual(q.evidence("Y",0,11)[1],"unknown")
        self.assertEqual(b,before)
        q.observe(18,"Y",0,1)
        self.assertEqual((q.tally["tested"],q.tally["error"]),(1,1))
        self.assertEqual(q.evidence("Y",1,18)[1],"disputed")

    def test_no_update_from_unobserved_or_ineligible(self):
        q = sample()
        q.release({"Y":(0,0,0,1)},("Y",),False,"adaptive226")
        self.assertTrue(q.pending)
        q.observe(22,"Y",0,1)
        self.assertFalse(q.pending or q.tests)
        self.assertEqual(q.tally["tested"],0)
        self.assertEqual(q.evidence("other",0,2)[1],"counter")

    def test_weak_match_is_not_local_return(self):
        q = Duration226()
        q.observe(1,"a",None,0)
        q.observe(2,"b",None,0)
        q.observe(3,"a",0,1)
        q.observe(4,"b",0,0)
        self.assertFalse(q.returned)
        self.assertEqual(q.evidence("c",0,1)[1:],("duration",0,1))
        q.observe(5,"b",0,0)
        self.assertEqual(q.evidence("c",0,1)[-1],0)


class Programs(TestCase):
    def test_grammar_contains_published_rule_without_access(self):
        self.assertEqual(len(GRAMMAR),len(set(GRAMMAR)))
        rng = Random(32600088)
        for span, tail in ((24,6),(8,0),(16,3),(48,12)):
            r = Clause226((2,0,span,tail))
            teacher = Teacher222()
            teacher.span, teacher.tail = span, tail
            book = {}
            for t in range(1,810):
                site = rng.randrange(20)
                old,_,stamp,_ = book.get(site,(None,0,-1,0))
                new = rng.randrange(5) if old is None or rng.random() < .33 else old
                if old is not None:
                    r.mark(t,stamp+1,old,new)
                teacher.observe(t,site,old,new)
                book[site] = new,0,t-1,1
                self.assertEqual(set(r.mask(t,book,())),teacher.mask(t,book))
                self.assertNotIn(site,r.mask(t,book,()))

    def test_reject_bad_holdout_and_weak_personal_support(self):
        p = Induction226(1)
        p.chosen = Clause226((2,0,24,6))
        p.holdout = 10
        p.chosen.offered = p.chosen.matched = 10
        z = deepcopy(p)
        z.chosen.matched = 4
        z.finish(True)
        self.assertIsNone(z.chosen)
        p.finish(True)
        p.propose(1,{},(),False,False,True,"adaptive226")
        self.assertFalse(p.rights & D)
        self.assertFalse(p.live)

    def test_clock_ceiling_and_external_controls(self):
        p = Induction226(1)
        p.chosen = Clause226((2,0,24,6))
        p.holdout = p.chosen.offered = p.chosen.matched = 17
        p.finish(True)
        p.last_switch = 15
        p.live = True
        for bits in range(32):
            z = deepcopy(p)
            z.restrict(bits)
            z.propose(16,{},(),False,False,True,"adaptive226")
            m = z.rights
            self.assertFalse(m & ~bits)
            self.assertFalse(m&D and not m&P or m&P and not m&A or m&A and not m&E)
        for disabled, mode in ((True,"adaptive226"),(False,"mute226"),(False,"nonempty226")):
            p.propose(16,{},(),False,disabled,False,mode)
            self.assertEqual(p.rights,E|A|P)

    def test_revoke_and_recover(self):
        p = Induction226(1)
        p.chosen = Clause226((2,1,48,-1))
        p.holdout = p.chosen.offered = p.chosen.matched = 11
        p.finish(True)
        for t in range(2,42):
            p.chosen.mark(t-1,0,0,1)
            p.receive(t,t%2,0,int(t<7 or t>22),0)
            if t==6:
                self.assertTrue(p.live)
            if t==22:
                self.assertFalse(p.live)
        self.assertEqual((p.grants,p.revoked,p.live),(2,1,True))

    def test_multiple_sources_fresh_only(self):
        a = Individual226()
        for invalid in (1,4,2.5,True):
            self.assertRaises(ValueError,a.channels226,invalid)
        a.channels226(3)
        self.assertEqual(len(a.network222.sources),2)
        self.assertRaises(RuntimeError,a.channels226,2)
        self.assertRaises(RuntimeError,Individual226(mode="native226").channels226,2)
        a.limit226(0)
        self.assertFalse(any(p.search for p in a.network222.sources))
        a.enter()
        self.assertIsNone(a.teacher222)
        self.assertTrue(a.network222.program.sealed)
        self.assertFalse(a.network222.sources)

    def test_selection_uses_only_real_qualified_evidence(self):
        g = Rights226("adaptive225",87,512)
        g.sources = [Induction226(512), Induction226(512)]
        for p, y in zip([g.program,*g.sources],(2,10,4),strict=True):
            p.chosen = Clause226((2,0,16,3))
            p.holdout = p.chosen.offered = p.chosen.matched = 8
            p.correct, p.checked, p.y, p.n, p.sites = y,12,y,12,{0,1}
        g.disconnect(True)
        self.assertEqual(g.selected,1)
        self.assertTrue(g.program.live)
        self.assertEqual(g.sources,[])
        self.assertFalse(g.program.book or g.program.search)


class Public(TestCase):
    def test_no_source_native_and_aborted_source(self):
        a = Individual226(mode="native226")
        self.assertFalse(a.network222.program.search)
        self.assertIsNone(a.teacher222)
        self.assertRaises(ValueError,Individual226,mode="nonsense")
        b = Individual226()
        b.freeze()
        self.assertFalse(b.network222.program.search or b.teacher222)
        self.assertRaises(RuntimeError,b.limit226,E)
        self.assertEqual(len(set(MODES)),len(MODES))

    def test_simulated_journal_and_id(self):
        with TemporaryDirectory() as path:
            with Kernel226(path,mode="adaptive226",scene="wide48",seed=32600077) as k:
                k.run_until(5)
                a = k.issue()
                b = k.execute()
            with Kernel226(path,mode="adaptive226",scene="wide48",seed=32600077) as r:
                self.assertEqual((r.issue(),r.execute()),(a,b))
                self.assertEqual(r.step(),r.event(6))
                self.assertEqual(r.status()["study"],study_id())
            self.assertRaises(ValueError,Kernel226,path,mode="native226",scene="wide48",seed=32600077)

    def test_external_journal_reject_extra_receipt(self):
        w = World221(32600078,"wide48")
        start = dict(observe=asdict(w.public),gaps=w.gaps)
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"live"
            with Live226(Path(tmp)/"safe",start) as live:
                self.assertEqual(live.status()["mode"],"shadow")
            with Live226(path,start,mode="adaptive226") as live:
                event = live.request()["intent"]
                self.assertEqual(len(event["six"]),6)
                self.assertIn("isolation226",event)
            item = asdict(w.step(event["action"],event["tokens"]))
            body = json.loads(json.dumps(dict(key=event["key"],receipt=item)))
            with Live226(path,start,mode="adaptive226") as live:
                self.assertEqual(live.request()["status"],"reconcile")
                self.assertRaises(ValueError,live.confirm,body|dict(key="wrong"))
                self.assertEqual(live.confirm(body),live.confirm(body))
                self.assertEqual(live.status()["edition"],"226.1")

    def test_versioned_generic_codec(self):
        a = Individual226()
        a.channels226(3)
        view = encode_state(a)
        b = decode_state(view)
        self.assertEqual(encode_state(b),view)
        self.assertIsNot(a.network222.program.search[0],b.network222.program.search[0])
        self.assertEqual(b.explain()["policy226"],"adaptive226")


if __name__ == "__main__":
    main()
