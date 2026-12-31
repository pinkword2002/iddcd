"""Construct specific cases where development evidence and deployed votes diverge."""
import unittest

from lineage223 import Monitor, classify
from test_network222 import x,rule


class DevelopmentChecks(unittest.TestCase):
    def construct(self, sign=0):
        g=Monitor(2)
        p=g._add(0,0,1,rule(0,65),"generated")
        q=g._add(1,0,sign,(((0,65,1),(1,3,1)),),"differentiated",(p.uid,))
        return g,p,q

    def test_dormant_child_can_suspend_growth(self):
        g,p,q=self.construct()
        for t in range(2,8):
            g.grade(t,x(0,0),1,{p.uid:1,q.uid:1})
        a=g.summary["personal_early"]
        self.assertEqual(a["stops"],1)
        self.assertEqual(a["no_eligible_proposal_at_any_contrast"],1)
        self.assertEqual(a["no_vote_right_at_any_contrast"],1)
        self.assertEqual(a["contrasts"],6)
        self.assertEqual(g.measures[p.uid].rest,7+96)

    def test_matching_direction_never_blames(self):
        g,p,q=self.construct(sign=1)
        for t in range(2,20):
            g.grade(t,x(0,0),t%2,{p.uid:1,q.uid:1})
        self.assertEqual(g.summary["personal_early"]["all_identical_predictions"],18)
        self.assertEqual(g.measures[p.uid].rest,0)

    def test_eligibility_separated_from_permission(self):
        g,p,q=self.construct()
        q.live=True
        for t in range(2,8):
            g.grade(t,x(0,0),1,{p.uid:1,q.uid:7})
        a=g.summary["personal_early"]
        self.assertEqual(a["no_eligible_proposal_at_any_contrast"],0)
        self.assertEqual(a["no_vote_right_at_any_contrast"],1)
        self.assertEqual(a["with_proposal"],6)
        self.assertEqual(a["with_vote"],0)

    def test_keep_is_the_fusion_fallback(self):
        for sign in (0,1):
            g=Monitor(1)
            p=g._add(0,1,sign,rule(0,3),"external")
            q=g._add(0,1,sign,rule(1,3),"external")
            c=g._add(1,1,sign,p.clauses+q.clauses,"fused",(p.uid,q.uid))
            first,second=g.measures[c.uid].birth
            self.assertEqual(classify(c,first,x(4,2))[2],bool(sign))
            self.assertFalse(classify(c,second,x(4,2))[2])


if __name__=="__main__":
    unittest.main()
