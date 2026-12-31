import unittest
from focus219 import impacts


class Priority(unittest.TestCase):
    def test_early_dimension_is_fixed(self):
        a=[(.3,.8,0.,0.,0.)]*32
        b=[(.7,.1,0.,0.,0.)]*32
        out=impacts(a,b,(.77,.77,.1,.3,.2))
        self.assertAlmostEqual(out[12]["D"],-.06)
        self.assertAlmostEqual(out[12]["S"],-1.)
        self.assertAlmostEqual(out[32]["F"],.4)

    def test_support_and_time(self):
        a=[(.9,0.,0.,0.,0.)]*12+[(0.,0.,0.,0.,0.)]*20
        b=[(.7,.6,0.,0.,0.)]*32
        out=impacts(a,b,(.9,.1,.1,.1,.3))
        self.assertGreater(out[12]["D"],0)
        self.assertLess(out[12]["F"],0)
        self.assertGreater(out[32]["F"],0)
        with self.assertRaises(AssertionError):
            impacts(a[:-1],b,(.6,.5,.1,.3,.2))
