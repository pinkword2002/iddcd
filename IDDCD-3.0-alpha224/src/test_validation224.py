"""Independent failure tests for the archived-draw and warning checkers."""
from copy import deepcopy
from itertools import product
from unittest import TestCase, main
from unittest.mock import patch
from math import prod
from random import Random
from fractions import Fraction
from pathlib import Path
import bench224 as b
import check224 as c
import prospect224 as prospect
from data219 import load_rows
from value224 import Prospective224,settle_credit,code


class Accounting(TestCase):
    def test_design(self):
        results=list(b.conditions())
        self.assertEqual(len(results),696)
        self.assertEqual(sum(x[4]*len(x[-1]) for x in results),21529600)
        self.assertEqual(sum(len(x[-1]) for x in results),8648)
        self.assertEqual(len({s[1] for s in results}),248)
        self.assertEqual(len({s[1] for s in results if "nopair224" in s[-1]}),64)

    def test_forecasts_are_measurable_at_draw(self):
        rand=Random(1011)
        gaps=[tuple(rand.random() for _ in range(5)) for _ in range(500)]
        costs=[c.old.burden(d) for d in gaps]
        starts=[10,23,90,280,499]
        actual=c.predictions(costs,gaps,starts)
        f=Prospective224()
        computed=[f.observe(t,g) for t,g in enumerate(gaps)]
        for i in starts:
            expected=c.predictions(costs[:i],gaps[:i],[i])
            for j,n in enumerate((12,48)):
                self.assertAlmostEqual(computed[i-1][j],expected[i,n])
                self.assertAlmostEqual(expected[i,n],actual[i,n])

    def test_factorial_residuals(self):
        costs=[.25]*24+[.75]*24
        p=(.155,.65)
        for members in ([0],[1,3],[0,2,3],[0,1,2,3]):
            x=settle_credit(p,tuple(members),.2,.5)
            self.assertTrue(c.same((.5,x["credit"],x["synergy"]),c.expected(costs,48,p,members,.2)))

    def test_wrong_credit_rejected(self):
        p=(.25,)
        params=["adaptive224",p,[0,1],0,0,(True,),[0],
                [.25,[0.],None],[.25,[0.],None],[.25]*48,.5,.4]
        self.assertEqual(c.evidence(*params),[0,1])
        for idx,item in ((2,[0]),(3,4),(4,1),(6,[1]),(8,[.25,[.5],None])):
            changed=deepcopy(params)
            changed[idx]=item
            self.assertRaises(AssertionError,c.evidence,*changed)

    def test_auroc_half_ties_and_no_signal(self):
        x=[(0,False),(0,True),(1,True),(2,False)]
        g=prospect.weighted_auc
        self.assertAlmostEqual(g(range(4),x,[1,1,1,1]),.375)
        self.assertIsNone(g(range(4),x,[0,0,1,0]))
        self.assertEqual(g(range(4),x,[2,2,0,0]),.5)

    def test_rank_formula_matches_pairs(self):
        r=Random(91)
        values=[(Fraction(r.randrange(5),5),r.randrange(2)) for i in range(20)]
        ordered=sorted(range(len(values)),key=values.__getitem__)
        for _ in range(48):
            weight=[r.randrange(4) for i in values]
            pairs=[(v,w,u*z) for (v,t),u in zip(values,weight) if t
                    for (w,s),z in zip(values,weight) if not s]
            denom=sum(c for x,y,c in pairs)
            correct=sum(((x>y)+.5*(x==y))*c for x,y,c in pairs)
            self.assertAlmostEqual(prospect.weighted_auc(ordered,values,weight),correct/denom)

    def test_warning_trigger_locked(self):
        inp=bytearray(768)
        self.assertFalse(prospect.warning(inp)["alarm"])
        inp[:4]=[6,2,6,1]
        self.assertTrue(prospect.warning(inp)["alarm"])
        inp[2]=4
        self.assertFalse(prospect.warning(inp)["alarm"])
        inp[3]=5
        self.assertRaises(AssertionError,prospect.warning,inp)


if __name__=="__main__":
    main()
