"""Public-snapshot contract, fixed expiry, exact decision trade-off and replay."""
from dataclasses import replace
from fractions import Fraction as F
import unittest

import bench218
from bench219 import Observer
from rival219 import Rival219
from rival220 import Rival220
from rival_study220 import (DEV_STEPS, OPTIONS, arms,
                            policy, run, two_tick)
from scenes217 import World217


class TestRival220(unittest.TestCase):
    def test_counterexample(self):
        for i in range(101):
            out = two_tick(F(i, 100))
            self.assertEqual(out["D"] > 0., i <= 50)
            self.assertEqual(out["S"], -i/100)
        self.assertEqual(two_tick(F(3, 10)), dict(D=.01625, S=-.3))
        self.assertEqual(two_tick(F(4, 5)), dict(D=-.0239, S=-.8))
        self.assertEqual(two_tick(F(2017, 4015))["D"], 0.)

    def test_only_first_hop_receives_discount(self):
        a = Rival220()
        start, near, far, other = (False,0,1),(False,0,2),(False,0,3),(False,0,4)
        paths = {start:(),near:(1,),far:(1,2),other:(2,)}
        a.t = 100
        a.seen = {start:100, near:99, far:50}
        state = (.3,)*5
        ranked = [(1.,s,state,.1) for s in (*paths,None)]
        class Packet:
            site = start
        a._redirect217(Packet(), state, paths, ranked, (0,None,0,0))
        self.assertEqual([v[0] for v in ranked], [a.LOCAL_WEIGHT,1.-a.RETURN_COST,
                                                  1.-a.RETURN_COST,1.,1.])
        self.assertEqual([v[1:] for v in ranked],[(s,state,.1) for s in (*paths,None)])
        a.t += 3
        self.assertAlmostEqual(a._discount(near), 1.-a.RETURN_COST/2)
        self.assertEqual(a._discount(other), 1.)
        a.t += 500
        self.assertAlmostEqual(a._discount(near), 1.)

    def test_failures_do_not_become_fictitious_successes(self):
        a, w = Rival220(714, stream=0), World217(2208021, "patch")
        attempts = 0
        lookup = []
        for _ in range(512):
            o = w.public
            k = a.decide(o, w.gaps, lookup=lambda *x: lookup.append(x))
            state = a.t, a.calls, a.tokens, a.pending, a.hold.copy(), a.reg.closed
            self.assertEqual(k, a.decide(o, w.gaps))
            self.assertEqual(len(a.perspectives()["six"]),6)
            r = w.step(k, a.last["tokens"])
            with self.assertRaises(ValueError):
                a.receive(replace(r, serial=r.serial+1))
            self.assertEqual((a.t,a.calls,a.tokens,a.pending,a.hold,a.reg.closed), state)
            before = a.wm.service.get(r.site)
            a.receive(r)
            with self.assertRaises(ValueError):
                a.receive(r)
            if not any(r.intake):
                self.assertEqual(before, a.wm.service.get(r.site))
                if a.last["kind"] == "trial":
                    attempts += 1
                    self.assertEqual(a.hold[r.site],a.t+a.PAUSE)
            else:
                self.assertNotIn(r.site,a.hold)
        self.assertGreater(attempts,0)
        self.assertEqual((a.queries,a.queries215,lookup), (0,0,[]))
        a.enter()
        self.assertFalse(a.seen or a.hold or a.reg.closed or a.wm.service)

    def test_priorities_are_blind_to_assignment_stream(self):
        for a,b in ((0,1),(None,2208027)):
            x = run(Rival220(714, stream=a),2208024,"switch",160)
            y = run(Rival220(714, stream=b),2208024,"switch",160)
            self.assertEqual(x,y)
        for kwargs in (dict(cap=7),dict(window=33),dict(budget=3)):
            with self.assertRaises(ValueError):
                Rival220(**kwargs)

    def test_selection_and_deletions(self):
        from rival_study220 import TEST, DEVELOP
        self.assertFalse(set(TEST).intersection(DEVELOP))
        self.assertEqual(DEV_STEPS,896)
        a = policy("rival220")
        self.assertIn((a.PAUSE,a.LOCAL_WEIGHT,a.RETURN_COST),OPTIONS)
        direct = Rival219()
        direct.PAUSE,direct.LOCAL_WEIGHT = a.PAUSE,a.LOCAL_WEIGHT
        self.assertEqual(run(direct,2208022,"outage",400),
                         run(policy("no_discount"),2208022,"outage",400))
        self.assertEqual(policy("no_pause").PAUSE,0)
        duplicate = (a.PAUSE,a.LOCAL_WEIGHT)==(Rival219.PAUSE,Rival219.LOCAL_WEIGHT)
        self.assertEqual("rival219" in arms(),not duplicate)

    def test_main_observer(self):
        obs = Observer("rival220")
        result = bench218.trajectory(2208023, "burst", "rival220", 123, 224,
                                   factory=lambda m,stream:Rival220(714,stream=stream),
                                   observer=obs)
        obs.finish(result)
        bench218.validate("rival220",result,224)
        self.assertEqual(result["peak_budget"],[0,0,0])
        self.assertEqual(result["actions"],run(Rival220(714),2208023,"burst",224)["actions"])

    def test_no_learning_when_frozen(self):
        w, a = World217(2208025,"switch"), Rival220()
        a.freeze()
        for _ in range(100):
            act = a.decide(w.public,w.gaps)
            a.receive(w.step(act,a.last["tokens"]))
        self.assertEqual((a.reg.closed,a.models.n), (0,0))
        self.assertFalse(a.wm.service)


if __name__ == "__main__":
    unittest.main()
