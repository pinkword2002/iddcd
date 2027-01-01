"""Counterexamples for the independent checks. No data file or controller run needed."""
from unittest import TestCase
import birth224
import cross224 as x


class Cross224(TestCase):
    def test_tied_pre_admission_warnings_are_half_points(self):
        self.assertEqual(x.area([0,0,1],[False,True,True],[0,1,2]),.75)
        self.assertEqual(x.area([0,1],[True,False],[0,1]),0.)
        self.assertEqual(x.area([0,1],[False,True],[0,1]),1.)

    def test_single_class_draw_is_not_chance(self):
        self.assertIsNone(x.area([1,2,3],[True,False,True],[0,2,2]))
        self.assertIsNone(x.area([1,2,3],[True,False,True],[1,1,1]))

    def test_true_counterfactual_depends_on_peer_odds_only(self):
        # Allowing the first helps when alone. When the peer is also given
        # permission the ordering is reversed, so a fair coin would hide it.
        vals={"00":1.,"10":0.,"01":0.,"11":1.}
        paths={k:{"means":[None,v,1-v]} for k,v in vals.items()}
        for own in (.15,.8):
            self.assertEqual(x.marginal(paths,0,[own,.25],"48"),.5)
            self.assertEqual(x.marginal(paths,0,[own,.25],"192"),-.5)
            self.assertEqual(x.marginal(paths,0,[own,.5],"48"),0.)
        with self.assertRaises(AssertionError):
            x.marginal({k:p for k,p in paths.items() if k!="01"},0,[own,.25],"48")

    def test_retirement_does_not_remove_a_first_opportunity(self):
        # 31 never appears again. Its first nomination must remain eligible
        # even when it drew 0, was later removed and left no descendants.
        events = [[1024,[31,2],[.2,.6],"01",[.4,.3]],
                  [1072,[38],[.3],"1",[.2]], [2080,[41],[.4],"1",[.1]]]
        self.assertEqual(list(birth224.select(events,{31,38,41})),[(1024,[31]),(1072,[38])])

    def test_interval_order_and_endpoints(self):
        a,b=x.bounds(reversed(range(50000)))
        self.assertEqual(a,x.Q(49999,160))
        self.assertEqual(a+b,49999)
        self.assertIsNone(x.bounds([1]*159))
