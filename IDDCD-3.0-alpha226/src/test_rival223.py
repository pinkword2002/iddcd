"""Constructed cases for prediction order, mixed-source reversals and scoring scope."""
from copy import deepcopy
from unittest import TestCase, main
from rival223 import Rival223, Selector223
from network222 import Network222


def feat(out=2, fresh=1):
    return (1, out, 1, 1, 9, fresh, 5, 2, 1, 1, 1)


def make():
    g=Selector223()
    g._add(0,1,1,(((0,15,1),),),"external")
    for i in range(1,5):
        g.feedback(i,i%2,0,1,feat(),None)
    return g


class SelectorTests(TestCase):
    def test_teacher_does_not_grant_or_credit(self):
        g=Selector223()
        for i in range(1,12):
            g.demonstrate(i,[(feat(k),int(k<10)) for k in range(20)])
        self.assertTrue(g.nodes)
        self.assertFalse(g.eligible())
        self.assertFalse(sum(g.observations))

    def test_prospective_scoring_and_return(self):
        g=make()
        self.assertTrue(g.nodes[1].live)
        self.assertEqual(sum(g.observations),0)
        self.assertTrue(Network222.evaluate(g,feat(),g.eligible())[0])
        self.assertFalse(g.evaluate(feat(),g.eligible(),True)[0])
        self.assertEqual((g.contests,g.accepted),(1,0))
        g.feedback(5,0,0,1,feat(),False)
        self.assertEqual((g.observations[7],g.advantage[7]),(1,.53))
        self.assertTrue(g.evaluate(feat(),g.eligible(),True)[0])
        self.assertFalse(g.evaluate(feat(25,65),g.eligible(),True)[0])
        self.assertEqual((g.contests,g.accepted),(3,1))
        g.feedback(6,0,1,1,feat(),True)
        g.feedback(7,1,1,1,feat(),True)
        self.assertAlmostEqual(g.advantage[7],(.53*.94-.47)*.94-.47)
        self.assertFalse(g.evaluate(feat(),g.eligible())[0])
        self.assertTrue(g.nodes[1].live)

    def test_protecting_an_accurate_record(self):
        g=Selector223()
        for src,sign,count in ((0,1,4),(1,0,12)):
            p=g._add(0,src,sign,(((0,15,1),),),"external" if src else "generated")
            for j in range(1,count+1):
                p.see(j,j%2,feat(),sign,False)
        self.assertFalse(Network222.evaluate(g,feat(),g.eligible())[0])
        self.assertTrue(g.evaluate(feat(),g.eligible(),True)[0])
        g.feedback(13,1,1,1,feat(),True)
        self.assertAlmostEqual(g.advantage[6],.47)
        self.assertFalse(g.evaluate(feat(),g.eligible(),True)[0])
        self.assertEqual(g.stats["external_pivotal"],1)
        self.assertEqual(g.accepted,1)

    def test_cutoffs_and_ablations(self):
        g=make()
        self.assertEqual(g.context(feat(24,24),True),7)
        self.assertEqual(g.context(feat(25,25),False),0)
        self.assertEqual(g.context(feat(24,65),False),2)
        g.disabled=True
        g.feedback(5,1,1,1,feat(),True)
        self.assertFalse(sum(g.observations))
        self.assertFalse(g.evaluate(feat(),g.eligible(),True)[0])
        self.assertEqual((g.contests,g.accepted),(0,0))

    def test_selector_snapshot_and_empty_history(self):
        a=Rival223(stream=87, teacher_steps=0)
        a.network222=make()
        a.network222.feedback(5,1,0,1,feat(),False)
        before=a.meter223()
        z=a.meter223()
        z["scores"].clear()
        c=deepcopy(a,{id(a.port.bank):a.port.bank})
        self.assertEqual(c.meter223(),before)
        self.assertIsNone(c.teacher222)
        c.enter()
        self.assertIsNone(c.teacher222)
        self.assertEqual(c.meter223()["opportunities"],0)
        self.assertFalse(c.export222()["rules"])


if __name__=="__main__":
    main()
