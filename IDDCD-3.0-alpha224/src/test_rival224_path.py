from unittest import TestCase
from rival224_path import signed,count,severe


class DecisionLinkTests(TestCase):
    def test_sign_and_opposite_labels(self):
        evidence = signed(5,3,[1,1,1],{0:1,1:1,2:2})
        self.assertEqual([x["site"] for x in evidence],[1,2])
        self.assertEqual([x["delta"] for x in evidence],[-47,-53])
        self.assertEqual(sum(x["delta"] for x in signed(3,5,[1,1,1],{0:1,1:1,2:2})),100)

    def test_action_time_and_partial_followup(self):
        rows = [dict(first_mask=m,first_action=a,severe=s,loss=v,follow=h)
                for m,a,s,v,h in [(None,None,0,0,{}),(1100,1100,-3,-13,{"12":0}),
                                  (2010,2050,1,-12,{"12":1}),(2240,None,0,40,{})]]
        x = count(rows)
        self.assertEqual((x["instant"],x["later"],x["no_command_change"]),(1,1,1))
        self.assertEqual((x["follow"]["12"]["n"],x["follow"]["48"]["n"]),(2,0))
        self.assertEqual(x["signs"]["better_worse"],1)
        self.assertEqual(severe(bytes((32,64,16,16,16,0,32,0,48))),2)
