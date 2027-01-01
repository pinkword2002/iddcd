"""Public histories, independent mask replay and nonanticipation checks."""
from base64 import b64encode
from copy import deepcopy
from random import Random
import unittest
from unittest.mock import patch

from lab225 import clone, monitored
from mind224 import Individual224
from rival222 import Teacher222
from rival226_cross import compare, recover, weighted
from rival226 import Anchor226, Rival226, attach, RULES
from rival226_check import (ABLATE, ARMS, BASE, CASES, CUT, EXTRA, LENGTH, NEW,
                            Reference, clock, movement, unblinding)
import rival226_study as study


class ChallengerTests(unittest.TestCase):
    def setUp(self):
        self.rule = Anchor226()
        self.book = {}

    def take(self, t, s, k):
        old = self.book.get(s,(None,))[0]
        self.rule.observe(t, s, old, k)
        self.book[s] = k, 0, t-1, 0

    def prepare(self):
        # Site 4 now says 1 but its modal purpose is 2.
        for i,(site,role) in enumerate([(4,2), (4,2), (4,1), (1,0),
                                        (2,1), (0,0), (0,0)], 1):
            self.take(i,site,role)
        self.take(10,0,1)
        self.assertEqual(self.rule.mask(10,self.book), {1,2,4})
        self.take(11,0,0)

    def test_disputed_records_stay_hidden_and_ordinary_timers_continue(self):
        self.prepare()
        q = self.rule
        self.assertEqual(Teacher222.mask(q,11,self.book), {1,2,4})
        self.assertEqual(q.mask(11,self.book), {4})
        self.take(16,0,0)
        snapshot = deepcopy((self.book, q.__dict__))
        self.assertEqual(q.mask(22,self.book), {4})
        self.assertEqual(q.mask(23,self.book), {1,2,4})
        self.assertFalse(q.mask(35,self.book))
        self.assertEqual((self.book, q.__dict__), snapshot)

    def test_departure_cancels_before_expiry(self):
        self.prepare()
        self.take(12,2,3)
        self.assertEqual(self.rule.mask(12,self.book), {1,4})
        self.assertFalse(self.rule.until)

    def test_cannot_break_own_tie(self):
        self.take(1,0,1)
        self.take(2,0,2)
        self.assertIsNone(self.rule.anchor[0])
        self.take(5,0,1)
        self.assertEqual(self.rule.anchor[0],1)
        self.assertFalse(self.rule.until)

    def test_random_paid_histories(self):
        rng = Random(32670002)
        judge = Reference("anchor")
        for t in range(1,5001):
            if rng.random() < .6:
                site = rng.randrange(20)
                role = rng.randrange(5)
                self.take(t,site,role)
                judge.deliver(t,site,role)
            live = sum(1 << s for s in self.rule.mask(t,self.book))
            self.assertEqual(live,judge.mask(t))

    def test_bad_configuration(self):
        self.assertEqual(RULES,("anchor",))
        self.assertRaises(ValueError,Rival226,rule="missing")
        self.assertRaises(ValueError,attach,Individual224(),"anchor",[])


class StudyTests(unittest.TestCase):
    def test_calendar_reconstruction(self):
        for seed in (32670003,32670004):
            env, prior = study.opening(seed)
            original = env.law.copy()
            for case in CASES:
                tail = study.later(seed, original, case)
                self.assertEqual(len(tail),LENGTH)
                self.assertEqual(study.signature(prior+tail), clock(seed,case)[2])
                self.assertEqual(env.law, original)
                self.assertTrue(all(p.law[s][1] == original[s][1] for p in tail for s in p.law))

    def test_shared_prefix_reconstruction(self):
        seed, stream = 32670005, 32670006
        with monitored() as tools:
            env, prior = study.opening(seed)
            tail = study.later(seed,env.law.copy(),"remap")[:156]
            donor = study.build(BASE,stream)
            history = []
            wire = study.walk(donor,env,prior,tools,history)
            subject, other = clone(donor,env)
            for bad in (history[:-1], history[::-1], history[:1]+history):
                self.assertRaises(ValueError,attach,subject,"anchor",bad)
                self.assertIs(type(subject),Individual224)
            self.assertIs(attach(subject,"anchor",iter(history)),subject)
            self.assertEqual(subject.t, CUT)
            self.assertFalse(subject.teacher222)
            actual = study.walk(subject,other,tail,tools)
            direct = Rival226(stream=stream)
            env2,_ = study.opening(seed)
            self.assertEqual(study.walk(direct,env2,prior,tools),wire)
            self.assertEqual(study.walk(direct,env2,tail,tools),actual)
            self.assertEqual(subject.judge225.__dict__,direct.judge225.__dict__)
            self.assertEqual(subject.wm.service,direct.wm.service)
            subject.freeze()
            self.assertFalse(subject.judge225.counts)
            direct.enter()
            self.assertFalse(direct.judge225.counts)

    def test_first_receipt_and_first_mask(self):
        a = [(0,0,0,0), (4,32,2,0)]
        b = [(0,0,0,0), (4,48,2,0)]
        self.assertEqual(unblinding((a,[0,2]),(b,[0,3]), CUT+1), CUT+2)
        self.assertRaises(AssertionError,unblinding,(a,[0,2]),(b,[0,2]),CUT+1)
        b[1] = (4,48,1,0)
        self.assertRaises(AssertionError,unblinding,(a,[0,2]),(b,[0,3]),CUT+1)
        self.assertEqual(movement(a,b,[0,2])["distance"],[0,2])
        b[0] = (1,0,0,0)
        self.assertNotIn("distance",movement(a,b,[0,2]))

    def test_independent_decoder(self):
        empty = dict(S=0,L=0,D=.1,Y=0,C=0,**dict.fromkeys(EXTRA,0))
        data = b64encode(bytes(LENGTH*11))
        self.assertFalse(any(recover(data,empty)))
        self.assertRaises(ValueError,recover,data,dict(empty,hidden=1))

    def test_paired_endpoints(self):
        branches, reveal = {},dict.fromkeys(ARMS,CUT+4)
        for j,c in enumerate(CASES):
            metrics = {m:dict(S=1 if m==NEW else 2+j, C=0,D=.3,L=1,Y=1,
                              **dict.fromkeys(EXTRA,0)) for m in ARMS}
            moves = {m:dict(commands=1,difference=1050) for m in ARMS if m != NEW}
            moves[ABLATE[0]]["distance"] = [0,1]
            branches[c] = dict(metrics=metrics,moves=moves)
        rows = [dict(branches=branches,seed=k,reveal=reveal) for k in (32670001,32670002)]
        rows = deepcopy(rows)
        rows[1]["branches"] = deepcopy(branches)
        rows[1]["branches"]["remap"]["metrics"]["timer"]["S"] = 5
        with patch.object(study,"DRAWS",1000), patch.object(study,"BOOT",32670007):
            data = study.pool(rows)
        tests = data["contrasts"]
        self.assertEqual((len(tests),len(data["protection"])),(23,18))
        self.assertEqual(tests[f"{NEW}-timer/both"]["mean"],-2/LENGTH)
        self.assertEqual(tests[f"{NEW}-timer/shift"]["mean"],-2/LENGTH)
        draws = tuple(weighted(2,1000,32670007))
        for scope in ("both","shift"):
            compare(rows,tests[f"{NEW}-timer/{scope}"],draws,NEW,"timer",scope)
        self.assertTrue(data["verdict"]["supported"])


if __name__ == "__main__":
    unittest.main()
