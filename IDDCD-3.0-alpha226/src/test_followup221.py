"""Expected signs, symmetries and failure cases for post-audit analyses."""
from unittest import TestCase,main
from types import SimpleNamespace
from attribution221 import ARMS,values,specs
from location221 import assignments,group,first_witness,HORIZON


class PairedSites(TestCase):
    def test_equal_reported_probabilities_give_no_gap(self):
        q=[(2,17,0,0,0,(.7,0,.2),(.7,0,.2))]
        d=group(q,"unvisited")
        self.assertEqual(d["gap"],0)
        self.assertAlmostEqual(d["loss"],.29)
        self.assertAlmostEqual(d["receipt"],.5)
        self.assertIsNone(group(q,"visited"))

    def test_signal_propagation_requires_another_success(self):
        rows=[(2,17,0,0,1,(.9,0,.9),(.1,0,.9)),
              (4,31,1,0,0,(.5,0,.4),(.5,0,.4)),
              (6,31,1,1,1,(1.,1,.8),(0.,0,.7))]
        self.assertEqual(group(rows,"all")["n"],3)
        self.assertEqual(group(rows,"visited")["loss"],0.)
        self.assertEqual(group(rows,"unvisited")["n"],2)
        self.assertAlmostEqual(group(rows,"other_witness")["loss"],.01)
        self.assertEqual(group(rows,"no_witness")["gap"],0.)

    def test_no_early_information(self):
        a=SimpleNamespace(mark=(1,2),intake=(0,1),gaps=(.8,.2))
        b=SimpleNamespace(mark=(1,2),intake=(1,0),gaps=(.5,.3))
        self.assertEqual(first_witness([a,b],[a,b]),HORIZON)
        self.assertEqual(first_witness([a,b],[a,a]),1)
        with self.assertRaises(AssertionError):
            first_witness([a],[SimpleNamespace(mark=(1,3),intake=b.intake,gaps=b.gaps)])


class Factorial(TestCase):
    def test_additive_and_joint_cost(self):
        for interaction in (0,12,-6):
            def penalty(k):
                if k=="one":return 5
                if k=="local":return 4
                x,y,z=map(int,k)
                return 8+3*x-y+4*z+interaction*x*y*z
            data={tag:{"high":penalty(tag),"D":penalty(tag)/1000} for tag in ARMS}
            out=values(data,"S")
            self.assertEqual(out["retain"],6)
            self.assertEqual(out["residual"],18)
            self.assertEqual(out["replace"],18+2*interaction)
            self.assertEqual(out["verify"],-6+2*interaction)
            self.assertEqual(out["brake"],24+2*interaction)
            self.assertEqual(out["brake_alone"],24+6*interaction)
            self.assertEqual(out["total"],6*(10+interaction))
            for k,v in values(data,"D").items():
                self.assertAlmostEqual(v,out[k]/1000.)

    def test_streams_do_not_reuse_primary_seeds(self):
        jobs=list(specs())
        a={s[0] for s in jobs}
        b={k for k,v in assignments()}
        self.assertFalse(a&b)
        self.assertTrue(min(a|b)>32172009 and max(a|b)<32180000)
        self.assertEqual(len(ARMS)*sum(r[-1] for r in jobs),12057600)
        self.assertEqual(len({(r[0],r[1]) for r in jobs}),96)


if __name__=="__main__":
    main()
