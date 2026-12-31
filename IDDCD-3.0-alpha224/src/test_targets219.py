"""Only the predeclared development pilots run in these tests."""
from copy import deepcopy
from unittest import TestCase, main

from targets219 import (Individual219, Observer, World217, contrasts, H, recheck,
                        simulate, target_value, tick)


class Targets(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job = (2194290, "patch", 2194291)
        cls.n = 250
        cls.row = simulate(cls.job,cls.n)
        cls.pos = next(i for i,r in enumerate(cls.row["events"]) if "paths" in r)

    def test_same_policy(self):
        w, a = World217(2194292,"switch"), Individual219(714,stream=2194293)
        b = Observer(714,stream=2194293)
        count = 0
        for _ in range(320):
            cmd = a.decide(w.public,w.gaps)
            event = tick(b,w)
            self.assertEqual((cmd,a.last), (event[1].action,b.last))
            a.receive(event[1])
            self.assertEqual(a.trace219,b.trace219)
            self.assertEqual(a.progress219(),b.progress219())
            count += int(bool(a._choice219))
        self.assertGreater(count,0)

    def test_four_continuations(self):
        trials = recheck(self.row,self.n)
        self.assertTrue(trials)
        self.assertEqual(len(trials),sum("paths" in e for e in self.row["events"]))
        for v in trials:
            self.assertNotEqual(v["first"]["site"],v["second"]["site"])
            for arm in (v["first"],v["second"]):
                self.assertEqual(arm["C"], int(arm["no"][1:]!=arm["yes"][1:]))
                self.assertEqual(len(arm["yes"]),H)
                self.assertAlmostEqual(arm["M"],arm["D0"]-arm["p"]*arm["G"])

    def test_terminal_censoring(self):
        r = deepcopy(self.row)
        n = r["events"][self.pos]["start"]
        r["history"] = r["history"][:n]
        r["events"] = r["events"][:self.pos+1]
        for x in r["events"]:
            x.pop("paths",None)
            x.pop("scores",None)
        self.assertEqual(recheck(r,n),[])

    def test_reject_corrupt_archive(self):
        for name in ("target","event","prob","feedback","coin","winner"):
            with self.subTest(field=name):
                row = deepcopy(self.row)
                v = row["events"][self.pos]
                if name == "target":
                    v["paths"][0][0][0] ^= 1<<25
                elif name == "event":
                    del row["events"][self.pos]
                elif name == "prob":
                    v["cards"][1][2][10] += .01
                elif name == "coin":
                    v["paths"][1][0][0] ^= 2<<12
                elif name == "winner":
                    v["winner"] ^= 1
                else:
                    v["scores"][2] += 1.
                with self.assertRaises(AssertionError):
                    recheck(row,self.n)

    def test_skip_value_and_gain_are_distinct(self):
        def item(t, d0, d1, p):
            base = dict(S=0.,F=0.)
            return target_value(dict(cmd="1"+"0"*11,D=d0,**base),
                                dict(cmd="2"+"0"*11,D=d1,**base),
                                dict(p=p, p0=p, raw=0., score=0., gain=0.,
                                     site=t, target=t,p_change=0.))
        a = item(0,.50,.20,.4)
        b = item(1,.34,.29,.2)
        d = contrasts(a,b,1)
        self.assertAlmostEqual(d["M_first"],.05)
        self.assertAlmostEqual(d["skip_first"],.16)
        self.assertAlmostEqual(d["active_first"],-.11)
        self.assertLess(d["G_first"],0)
        self.assertEqual(a["C"],0)
        self.assertGreater(a["G"],0)


if __name__=="__main__":
    main()
