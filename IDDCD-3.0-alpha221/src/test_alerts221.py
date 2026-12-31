"""Edge cases for the parallel warning diagnostic. No new main treatment."""
import unittest
from unittest.mock import patch
from alerts221 import eligible,Supplement,H,specs,TAGS,STUDIES
from mind221 import Individual221
from attribution221 import specs as before


class Warnings(unittest.TestCase):
    def setUp(self):
        self.book={i:(i,.2,2,1) for i in range(5)}
        self.marks=[11,11,8,8,-1]

    def test_expire_independently(self):
        self.assertEqual(H,12)
        self.assertEqual(eligible(11,self.book,{},self.marks),((0,1),(2,3)))
        self.assertEqual(eligible(8+H-1,self.book,{},self.marks),((0,1),(2,3)))
        self.assertEqual(eligible(8+H,self.book,{},self.marks),((0,1),()))
        self.assertEqual(eligible(11+H,self.book,{},self.marks),((),()))

    def test_respect_lens_and_freshness(self):
        self.book[2]=(2,.2,7,1)
        self.book[3]=(3,.2,8,1)
        self.book[4]=(4,.2,-1,1)
        self.assertEqual(eligible(12,self.book,{1:None},self.marks),((0,),()))
        self.assertEqual(eligible(12,self.book,{},[-1]*5),((),()))

    def test_exception_restores_facts(self):
        for both in (True,False):
            p=Supplement(257,both)
            original=self.book.copy()
            p.wm.service=original
            p.marks=self.marks
            p.t=12
            def fail(*a):
                self.assertIsNot(p.wm.service,original)
                self.assertIsNone(p.wm.service[0][0])
                self.assertEqual(p.wm.service[2][0],None if both else 2)
                raise ArithmeticError("interrupt planning")
            with patch.object(Individual221,"_navigate",side_effect=fail):
                with self.assertRaisesRegex(ArithmeticError,"interrupt"):
                    p._navigate(None,None)
            self.assertIs(p.wm.service,original)
            self.assertEqual(original,self.book)

    def test_fresh_seeds_and_schedule(self):
        tasks=list(specs())
        self.assertEqual(len(tasks),448)
        self.assertFalse({r[0] for r in tasks}&{r[0] for r in before()})
        self.assertEqual(len({t[:2] for t in tasks}),64)
        self.assertEqual(len(TAGS)*sum(t[-1] for t in tasks),5058560)
        self.assertEqual(sum(map(len,STUDIES.values())),7)


if __name__=="__main__":
    unittest.main()
