"""Exact finite-world checks for the two possible station assignments."""
import unittest

import bounds220 as b


class BlindPlanning(unittest.TestCase):
    graph = ((1,3),(0,2),(1,3),(2,0))
    roles = (0,2,1,2)

    def solve(self,*args):
        return b.solve(self.graph,self.roles,0,0,1,*args)

    def test_first_hit_and_irreducible_half_step(self):
        z = self.solve(0,False,0,0,0,3)
        self.assertEqual((z['informed'],z['hidden'],z['before'],z['later']),(1,.5,0,0))
        self.assertEqual((z['directed_route'],z['directed_later']),(3,0))

    def test_prefix_can_pay_for_key_or_force_a_reveal(self):
        z = self.solve(1,False,2,0,2,10)
        self.assertEqual((z['informed'],z['hidden'],z['before'],z['later']),(2,.5,1,2.5))
        z = self.solve(1,True,1,0,1,5)
        self.assertEqual((z['informed'],z['hidden'],z['before'],z['later']),(2.5,0,0,.5))

    def test_counter_sign_and_censoring(self):
        z = self.solve(0,False,4,2,10,4)
        self.assertEqual((z['directed_route'],z['directed_later']),(-3,-3))
        z = self.solve(0,False,31,2,32,31)
        self.assertEqual((z['directed_route'],z['later']),(-1,0))
        z = self.solve(0,False,32,None,32,32)
        self.assertEqual((z['before'],z['later'],z['avg']),(30.5,0,32))

    def test_impossible_traces_rejected(self):
        for row in ((0,False,0,0,0,1),(0,False,1,2,5,1),
                    (0,True,2,0,2,7),(0,False,1,1,1,6),
                    (0,False,2,0,2,2),(0,False,32,0,32,32)):
            with self.assertRaises(AssertionError):
                self.solve(*row)

    def test_directed_shortcut_and_wait(self):
        directed=((1,2),(2,),(3,),(0,))
        z = b.solve(directed,self.roles,0,0,1,0,False,0,0,0,2)
        self.assertEqual((z['informed'],z['hidden'],z['before'],z['later']),(.5,.5,0,0))
        self.assertNotEqual(b.distances(directed)[0][2],b.distances(directed)[2][0])


if __name__=='__main__':
    unittest.main()
