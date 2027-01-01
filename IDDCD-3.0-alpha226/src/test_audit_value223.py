"""Permission values are algebraic contrasts, not a regression from the agent's scores."""
from itertools import product
import unittest

from audit_value223 import credit


class TestAttribution(unittest.TestCase):
    def test_decompose(self):
        for a,b,c,d,n in product(range(4),repeat=5):
            x=credit({"00":a,"10":b,"01":c,"11":d,"native":n})
            self.assertEqual(x["V"]+x["G"],2*(a-d))
            self.assertEqual(sum(x.values()),2*(n-d))
            self.assertEqual(x["V"]-x["G"],2*(c-b))
            self.assertEqual(x["R"],2*(n-a))

    def test_only_joint_benefit(self):
        self.assertEqual(credit({"00":1,"10":1,"01":1,"11":0,"native":1}),
                         {"V":1,"G":1,"R":0})

    def test_no_decision(self):
        self.assertEqual(credit({"00":7,"10":7,"01":2,"11":2,"native":5}),
                         {"V":0,"G":10,"R":-4})


if __name__=="__main__":
    unittest.main()
