"""Scope, action-branch integrity and conditional-credit checks without study samples."""
from copy import deepcopy
from math import nextafter
from random import Random
from types import SimpleNamespace
import unittest

import horizon224 as h
import horizon224_check as c
import horizon224_v224 as bridge


def toy():
    # First permission alone changes the action and outcome. The second only edits the mask.
    result = {}
    p = [.37,.52]
    for code in h.arms(2):
        a,b = map(int, code)
        group = [code[0]+"0", code[0]+"1"]
        cost = .4 - .13*a
        block = dict(credit=[(.42-cost)/(p[0] if a else p[0]-1),0.], synergy=0.,
                     origin=.44,anchor=.42,mean=cost,action=[1,0],match=group)
        result[code] = dict(log=h.pack([(a,0,b)]*192),events=[[0,[1,2],p,code]],
                            credit={"12":block,"48":dict(block)},updates="x",means=[cost]*3)
    return result


class HorizonChecks(unittest.TestCase):
    def test_previsible_sampling_and_last_clock(self):
        events = [(1024,[1]),(1050,[2]),(1421,[1,2]),(1524,[1,2]),(1536,[1]),
                  (2048,[1,2]),(2049,[1,2])]
        self.assertEqual(list(h.sample(events)),[(1024,["first"]),(1421,["pair"]),
                                                  (1536,["first"]),(2048,["pair"])])
        self.assertEqual(list(h.sample([(1536,[1,2]),(2049,[1,2])])),[(1536,["first","pair"])])
        self.assertEqual(list(h.sample([(2049,[1])])),[])

    def test_quantile_transport(self):
        for p in (.15,.5,.8):
            for value in (0., .12, .65, nextafter(p,0.), p, nextafter(1.,0.)):
                own = str(int(value < p))
                self.assertEqual(h.transport(value,p,own),value)
                peer = h.transport(value,p,str(int(value>=p)))
                self.assertEqual(peer<p, value>=p)
                self.assertAlmostEqual(h.transport(peer,p,own),value)
        for p in (1.,0.):
            with self.assertRaises(AssertionError):
                h.transport(.2,p,"0")

    def test_same_future_random_source(self):
        v = SimpleNamespace(rng=Random(242))
        clone = Random(242)
        tape = [clone.random(),clone.random()]
        event = [1024,[1,3],[.3,.5],"10",tape]
        with h.intervened(v,event,"01"):
            self.assertGreaterEqual(v.rng.random(),.3)
            self.assertLess(v.rng.random(),.5)
        self.assertEqual(v.rng.getstate(),clone.getstate())
        with self.assertRaises(AssertionError):
            with h.intervened(v,event,"01"):
                v.rng.random()

    def test_physics_alignment_and_budget(self):
        root = 0,(.1,)*5,(0,)*20,0
        tick = [(0,1,2)]*20,[4]*20,[0]*20,set(),[0]*5,0,0,1,0
        log = [(0,0,1)]*32
        self.assertEqual(h.unpack(h.pack(log),32),log)
        with self.assertRaises(AssertionError):
            h.unpack(h.pack(log),31)
        states,_ = c.physics(log,root,[tick]*32,0,[])
        self.assertTrue(all(state == root for state in states))
        bad = [(1 << 12,3,1)]*11
        with self.assertRaises(AssertionError):
            c.physics(bad,root,[tick]*32,0,[])
        with self.assertRaises(AssertionError):
            c.physics([(0,16,1)],root,[tick]*32,0,[])

    def test_conditional_mse(self):
        pool = toy()
        base = {z:q["means"][0] for z,q in pool.items()}
        tested = c.estimate(base,[.37,.52],.44,pool,48,224)["nodes"]
        self.assertAlmostEqual(tested[0]["truth"],.13)
        self.assertAlmostEqual(tested[1]["truth"],0.)
        self.assertAlmostEqual(tested[1]["policy"]["mse"],0.)
        for row in tested:
            self.assertLessEqual(row["class"]["mse"],row["ht"]["mse"]+1e-12)
            self.assertLessEqual(row["policy"]["mse"],row["forecast"]["mse"]+1e-12)
            self.assertLess(row["policy"]["max_error"],1e-12)
        bad = deepcopy(pool)
        bad["10"]["credit"]["48"]["credit"][0] += .001
        with self.assertRaises(AssertionError):
            c.estimate(base,[.37,.52],.44,bad,48,224)
        pool.pop("00")
        with self.assertRaises(AssertionError):
            c.estimate(base,[.37,.52],.44,pool,48,224)

    def test_congruence_detects_delayed_differences(self):
        pool = toy()
        bridge.congruence(pool)
        for field,value in (("log",h.pack([(0,0,1)]*191+[(1,0,1)])),
                            ("updates","changed"),("means",[.4,.4,.41])):
            bad = deepcopy(pool)
            bad["01"][field] = value
            with self.assertRaises(AssertionError):
                bridge.congruence(bad)

    def test_witness_and_unsupported_arms(self):
        self.assertEqual(bridge.code(2,2),"01")
        self.assertEqual(bridge.code(1,2),"10")
        with self.assertRaises(AssertionError):
            bridge.code(4,2)
        for tag in ([0,0],[1,1]):
            pool = toy()
            for q in pool.values():
                for b in q["credit"].values():
                    b["action"] = tag
            with self.assertRaises(AssertionError):
                bridge.congruence(pool)
        pool = toy()
        pool["00"]["credit"]["12"]["match"] = ["00","11"]
        with self.assertRaises(AssertionError):
            bridge.congruence(pool)

    def test_directional_tolerance(self):
        ui = [("",1,-1),("",0,1),("",1,0),("",.005,.005),("",1,1)]
        d = c.transitions(ui,12,192,.005)
        self.assertEqual(set(d["counts"].values()),{1})
        self.assertEqual(d["n"],5)
        self.assertEqual(set(d["examples"]),{"reversed","delayed"})


if __name__ == "__main__":
    unittest.main()
