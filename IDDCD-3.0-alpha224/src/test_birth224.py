"""Causality, eligibility and unit weights for the pre-birth intervention."""
from unittest import TestCase
from unittest.mock import patch
import birth224 as b


class Birth224(TestCase):
    def test_select_only_first_with_complete_followup(self):
        events = [[1050,[1,4]],[1062,[4,7]],[2048,[8,9]],[2060,[3,4]]]
        self.assertEqual(list(b.select(events,{3,4,7,8,9})),
                         [(1050,[4]),(1062,[7]),(2048,[8,9])])

    def test_no_same_clock_feedback_and_no_undeclared_pooling(self):
        birth = [[5,100,"fused",0,[1,2],0.],[6,110,"fused",0,[1,4],0.],
                 [7,111,"differentiated",0,[2],0.],[8,112,"fused",0,[1,6],.11/11]]
        data = b.forecasts(birth,[(110,[(5,.11),(4,42.)])])
        self.assertEqual(data[6]["pooled"],0.)
        self.assertAlmostEqual(data[7]["pooled"],.01)
        self.assertAlmostEqual(data[8]["family"],.01)
        birth[1][-1]=.01
        with self.assertRaises(AssertionError):
            b.forecasts(birth,[(110,[(5,.11)])])

    def test_both_children_enter_in_slate_order(self):
        born = [[4,80,"differentiated",0,[2],0.],[6,100,"fused",1,[3,4],0.],
                [7,180,"differentiated",1,[6],0.]]
        data = b.forecasts(born,[(170,[(4,.3),(6,-.1)])])
        self.assertAlmostEqual(data[7]["pooled"],(.93*.3-.1)/(10+.93+1))
        self.assertAlmostEqual(data[7]["family"],0.)

    def test_forecast_credit_cannot_shift_to_other_birth_type(self):
        born = [[4,80,"differentiated",0,[2],0.],[6,100,"fused",1,[3,4],0.],
                [7,180,"differentiated",1,[6],-.1/11]]
        with self.assertRaises(AssertionError):
            b.forecasts(born,[(170,[(4,.3),(6,-.1)])])

    def test_same_scene_weight_empty_scenes_tie(self):
        item=dict(family=.1,zero=0.,pooled=.05,effects={"48":.1,"192":-.1})
        self.assertEqual(b.difference([],"48","zero"),0)
        with patch.object(b,"SIZE",2),patch.object(b,"REPS",50):
            report=b.summarize([[[item]*3,[]],[[],[item]]])
        self.assertAlmostEqual(report["tests"]["48-zero"]["mean"],-.005)
        self.assertAlmostEqual(report["tests"]["192-zero"]["mean"],.015)
        self.assertTrue(report["supported"])
        self.assertFalse(report["tests"]["192-pooled"]["passed"])
        self.assertEqual(report["descriptive"]["48"]["correct"],4)
