"""Held-out design checks. Only unscored development worlds in these tests."""
from itertools import product
from unittest import TestCase, main

import calibrate221
import rival224_study as study
import rival224_check as independent
from network222 import FAR
from rival224 import fit_duration


class ExposureTests(TestCase):
    def test_pair_identity_duration_and_first_possible_change(self):
        worlds = {}
        k = 52400006
        for c in study.CASES:
            _,phases = study.habitat(k,c,study.T)
            initial,ticks,signature = independent.clock(k,c)
            self.assertEqual(study.signature(phases),signature)
            worlds[c] = ticks
        self.assertEqual(calibrate221.calendar(k,"pair",study.T)[1],worlds["32-32"])
        for u,v in (("8-8","8-32"),("32-8","32-32")):
            self.assertEqual(worlds[u][:1094],worlds[v][:1094])
            self.assertNotEqual(worlds[u][1094],worlds[v][1094])
            self.assertEqual(11*24,sum(a!=b for a,b in zip(worlds[u],worlds[v],strict=True)))

    def test_design_is_balanced(self):
        tasks = list(study.jobs())
        self.assertEqual(len(tasks),160)
        self.assertEqual({(k,c) for k,c,_,_ in tasks}, set(product(study.WORLD,study.CASES)))
        self.assertEqual(len({s for k,c,s,i in tasks}),40)
        self.assertTrue(all(sum(q[3]==i for q in tasks)==32 for i in range(5)))
        self.assertTrue(study.WORLD.start > 52400099)

    def test_independent_fit_matches_single_scan(self):
        for ages,labels in (([6,7,FAR],[1,1,0]),([3,3],[0,1]),([1,2,3,4],[0,1,0,1]),
                            ([0,4,6,19],[1,0,1,0]),([0,1,2],[0,0,1])):
            samples = [((0,0,0,0,0,age),y) for age,y in zip(ages,labels,strict=True)] * 5
            self.assertEqual(fit_duration(samples),independent.duration(samples))

    def test_direction_ablation_keeps_critical_guard(self):
        f = study.FreeSign()
        p = f._add(0,1,1,(((0,22,1),),),"external")
        for i in range(1,5):
            p.see(i,i%2,(),1,False)
        x = (8,4,8,3,60,27)
        self.assertFalse(f.evaluate(x,f.eligible())[0])
        f.duration = 3
        self.assertTrue(f.evaluate(x,f.eligible())[0])
        f.urgent = True
        self.assertFalse(f.evaluate(x,f.eligible())[0])


if __name__ == "__main__":
    main()
