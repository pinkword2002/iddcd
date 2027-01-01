from fractions import Fraction
from math import comb
from unittest import TestCase, main

from cross226 import GROUPS,families,SIZE
from sensitivity226 import boundaries,integerize,calculate


class Tails(TestCase):
    def test_reference_enumeration(self):
        for n,family,q in ((60,1,1),(250,1,1),(410,2,7),(70,58,79)):
            a,b=boundaries(n,family,q)
            p=Fraction(1,40*family)
            levels=[comb(n,i)*p**i*(1-p)**(n-i) for i in range(n+1)]
            cutoff=Fraction(1,40*q)
            self.assertLessEqual(sum(levels[:a+1]),cutoff)
            self.assertGreaterEqual(sum(levels[:a+2]),cutoff)
            self.assertLessEqual(sum(levels[b:]),cutoff)
            self.assertGreaterEqual(sum(levels[b-1:]),cutoff)

    def test_constant_at_zero(self):
        paired={f:{} for f in SIZE}
        registered={f:{} for f in SIZE}
        for family,name,group,*_ in families():
            n=GROUPS[group][1]
            paired[family][name]=dict(seed=list(range(n)),delta=[0.]*n)
            protected=family=="protection"
            registered[family][name]=dict(margin=0.,strict=not protected,passed=protected)
        info=calculate(dict(paired=paired,comparisons=registered),5000)
        self.assertFalse(info["flip"])
        self.assertEqual(len(info["comparisons"]),79)
        for name,report in info["comparisons"].items():
            self.assertEqual(report["tail_count"],0 if name.startswith("protection") else 5000)

    def test_count_encoding(self):
        for metric in ("D","Y","S"):
            original=[.03,1.,-.101] if metric=="D" else [.25,.0,-.25]
            values,unit=integerize(dict(delta=original),"main",metric)
            self.assertEqual([x/unit for x in values],original)
        self.assertRaises(ValueError,integerize,dict(delta=[.3141592]),"main","S")


if __name__=="__main__":
    main()
