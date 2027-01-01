"""Controls for the after-opening lottery test, independent of any result files."""
from random import Random
from statistics import fmean
import unittest
import future225 as u
from future_stats225 import score


class ContinuationTests(unittest.TestCase):
    def test_draw_suffix_only(self):
        a,b=Random(100),Random(100)
        for _ in range(39):
            self.assertEqual(a.random(),b.random())
        c=u.AfterFirst(a,200)
        d=Random(200)
        anchor=b.random()
        self.assertEqual(c.random(),anchor)
        self.assertEqual(a.random(),anchor)
        self.assertEqual([c.random() for _ in range(100)],[d.random() for _ in range(100)])

    def test_different_suffix_shared_anchor(self):
        a=Random(210)
        c,d=u.AfterFirst(a,101),u.AfterFirst(a,102)
        self.assertEqual(c.random(),d.random())
        self.assertNotEqual(c.random(),d.random())

    def test_unchanged_initial_state(self):
        old=Random(8)
        state=old.getstate()
        c=u.AfterFirst(old,23)
        c.random()
        c.random()
        self.assertEqual(state,old.getstate())

    def test_population(self):
        worlds=u.specs()
        self.assertEqual(len(worlds),128)
        self.assertEqual(len({w[0] for w in worlds}),128)
        self.assertEqual(len({v for w in worlds for v in [w[2]]+w[3]}),128*4)

    def test_zero_and_opposite(self):
        gains=[-.125,.25,0.,-.125]
        for f,m in [(.01,-.04),(.01,0.),(0.,-.2),(-.2,.005)]:
            row=score(f,m,gains,[.25]*4,[.15]*4)
            self.assertEqual(row["agree"],.15)
            self.assertEqual(row["mseAgree"],row["mse0"])
            self.assertAlmostEqual(row["mse192"]-row["mse0"],f*f)

    def test_double_negative(self):
        row=score(-.01,-.04,[0.,.2,-.1,.3],[.4]*4,[.15]*4)
        self.assertEqual(row["agree"],.4)
        self.assertEqual(row["mseAgree"],row["mse192"])

    def test_realized_vs_mean(self):
        fx=.015
        g=[.25,.25,-.25,.25]
        row=score(fx,.01,g,[.4]*4,[.15]*4)
        self.assertAlmostEqual(row["mse192"]-row["mse0"],
                               (fx-fmean(g))**2-fmean(g)**2)
        self.assertAlmostEqual(row["variance"],.0625)


if __name__=="__main__":
    unittest.main()
