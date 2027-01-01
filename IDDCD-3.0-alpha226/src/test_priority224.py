"""The matched alternative preserves the complete vote-count distribution."""
from fractions import Fraction as F
from itertools import product
from unittest import TestCase,main
from priority224 import value,specs


class Budget(TestCase):
    def test_preserve_number_of_grants_and_cost_formula(self):
        for p,q in product((F(3,20),F(2,5),F(1,2),F(4,5)),repeat=2):
            mass={a+b:(p if a=="1" else 1-p)*(q if b=="1" else 1-q)
                  for a,b in product("01",repeat=2)}
            random={x:(w+mass[x[::-1]])/2 for x,w in mass.items()}
            for k in range(3):
                calc=lambda table:sum(w for x,w in table.items() if x.count("1")==k)
                self.assertEqual(calc(mass),calc(random))
            for expr in product((0,F(1,7),1),repeat=4):
                table=dict(zip(mass,expr,strict=True))
                gain=sum((random[x]-mass[x])*table[x] for x in mass)
                info=value(float(p),float(q),{k:float(x) for k,x in table.items()})
                self.assertAlmostEqual(info["advantage"],float(gain))
                self.assertAlmostEqual(info["swapped"],-float(gain))
                self.assertLessEqual(abs(info["advantage"]),info["oracle"]+1.e-13)

    def test_cost_withdrawal_when_tied(self):
        m={"00":.75,"01":.6,"10":.6,"11":.5}
        self.assertEqual(value(.8,.4,m)["advantage"],0)
        m["10"]=.15
        self.assertEqual(value(.4,.4,m)["advantage"],0)
        self.assertGreater(value(.8,.2,m)["advantage"],0)
        self.assertLess(value(.2,.8,m)["advantage"],0)

    def test_independent_sample(self):
        block=list(specs())
        self.assertEqual(len(block),96)
        self.assertEqual(len({x[2] for x in block}),48)
        for a,b in zip(block[::2],block[1::2],strict=True):
            self.assertEqual((a[0],a[2]),(b[0],b[2]))
            self.assertNotEqual(a[1],b[1])
            self.assertTrue(32460000<=a[0]<=32460047)


if __name__=="__main__":
    main()
