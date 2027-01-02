"""Supplemental tests with artificial observations."""
from pathlib import Path
import sys
from unittest import TestCase,main
from random import Random
from math import log

sys.path.insert(0,str(Path(__file__).resolve().parent))
import echo238 as e


def courses(seed):
    rand=Random(seed)
    training=seed<31
    items=[]
    while len(items)<(320 if training else 160):
        key=(rand.choice([5,10]),*(rand.randint(1,99) for _ in range(4)),
             1,2,rand.randint(1,2),rand.randint(1,2))
        if key not in items:
            items.append(key)
    if not training:
        items+=items
        rand.shuffle(items)
    return [(key,rand.randint(0,1),int(rand.random()>.15)) for key in items]


class EchoTest(TestCase):
    def test_visible(self):
        self.assertEqual(e.state((5,30,30,40,50,1,2,2,2)),(-1,-60,1,-1))
        self.assertEqual(e.state((10,30,30,40,50,1,2,1,1)),(1,60,-1,1))
        with self.assertRaises(ValueError):
            e.state((10,30,30,40,50,1,1,1,1))

    def test_no_leakage(self):
        subject=courses(35)
        params=[[.12]*8,[.03]*16]
        observed,stats=e.episode(subject,params)
        self.assertGreater(stats[0],0)
        for cut in (0,1,115,280,319):
            changed=subject[:cut]+[(k,1-y,1-ok) for k,y,ok in subject[cut:]]
            second,_=e.episode(changed,params)
            self.assertEqual([row[-1] for row in observed[:cut+1]],
                             [row[-1] for row in second[:cut+1]])

    def test_nearest(self):
        a=(1,16,1,-1)
        prev={1:(a,1,0),2:((1,17,1,1),2,0),3:((1,17,1,-1),3,1)}
        self.assertEqual(e.choose_near(a,prev,1,.6),(1,True))
        self.assertEqual(e.choose_near((-1,16,1,-1),prev,1,.6),(.6,False))
        prev[4]=((1,15,1,1),4,0)
        self.assertEqual(e.choose_near(a,prev,1,.6),(1,True))

    def test_regret(self):
        for response in (0,1):
            mix=e.Mixture()
            for _ in range(160):
                pair=mix.predict(.3,1)
                mix.update(pair,response)
            mix.check()
            self.assertLessEqual(sum(mix.used)-min(mix.totals),log(4.)+1e-10)
            self.assertAlmostEqual(mix.coefficients[-1],.5 if response else 0.,places=3)

    def test_verdict(self):
        self.assertEqual(e.rank([0]*29,29)["verdict"],"uncertain")
        self.assertEqual(e.rank([10]*15,29)["verdict"],"support")
        self.assertEqual(e.rank([-10]*29,29)["verdict"],"opposite")
        self.assertEqual(e.rank([10]*14,29)["verdict"],"uncertain")


if __name__=="__main__":
    main()
