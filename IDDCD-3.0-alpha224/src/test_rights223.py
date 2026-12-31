"""Constructive tests for the operational five rights and separated outcomes."""
from copy import deepcopy
from itertools import product
from unittest import TestCase, main

from rights223 import Rights223,E,A,P,D,G,ALL,WINDOW,ht,loss,flags
from network222 import Network222
from test_network222 import rule,x,experience
from mind223 import Individual223

CALM=(.1,)*5
HIGH=(.75,.3,.1,.2,.1)
BOOK={"A":(0,0,0,0),"B":(1,0,0,0)}


def ready(mode="open223"):
    g=Rights223(mode,2)
    p=g._add(0,1,1,rule(0,65),"external")
    for t in range(1,6):
        experience(g,t,x(3),1)
    return g,p


class Rights(TestCase):
    def test_all_32_ceilings(self):
        observed=set()
        for cap in range(32):
            g,p=ready()
            g.restrict(p.uid,cap)
            g.prepare(5,BOOK,{},CALM,0)
            if not cap&E:
                self.assertNotIn(p.uid,g.nodes)
                self.assertNotIn(p.uid,g.profile)
                self.assertEqual(g.eligible(),[])
                self.assertIsNone(g._add(6,1,1,p.clauses,"external"))
                continue
            m=g.rights[p.uid]
            observed.add(m)
            self.assertEqual(m&~cap,0)
            self.assertEqual(bool(m&D),bool(g.eligible()))
            self.assertEqual(bool(m&D),cap&(D|A|P)==D|A|P)
            self.assertEqual(bool(m&P),cap&(P|A)==P|A)
            self.assertEqual(bool(m&G),bool(cap&G))
        self.assertEqual(len(observed),8)

    def test_growth_without_vote(self):
        g,p=ready()
        g.restrict(p.uid,E|G)
        g.prepare(5,BOOK,{},CALM,0)
        self.assertEqual(g.rights[p.uid],E|G)
        clause=(((0,65,1),(1,3,0)),)
        child=g._add(6,1,0,clause,"differentiated",(p.uid,))
        self.assertFalse(child.live)
        self.assertEqual(g.summary()["external_births"],1)
        g.restrict(p.uid,ALL^G)
        self.assertIsNone(g._add(7,1,1,clause,"differentiated",(p.uid,)))
        g.restrict(p.uid,0)
        self.assertIn(child.uid,g.nodes)
        self.assertNotIn(p.uid,g.profile)

    def test_decline_to_develop_after_harm(self):
        g,p=ready()
        child=g._add(6,1,0,(((0,65,1),(1,3,1)),),"differentiated",(p.uid,))
        for t in range(7,13):
            experience(g,t,x(0,0),1)
        self.assertTrue(g.meter["development_harm"])
        self.assertFalse(g.develop(p.uid,13))
        self.assertTrue(g.develop(p.uid,120))
        self.assertTrue(g.develop(child.uid,13))

    def test_proposal_only_and_urgency(self):
        g,p=ready()
        g.prepare(5,BOOK,{},CALM,1024)
        self.assertEqual(g.rights[p.uid],E|A|P|G)
        g.prepare(5,BOOK,{},HIGH,0)
        self.assertFalse(g.eligible())
        self.assertTrue(g.rights[p.uid]&P)
        g.prepare(5,BOOK,{},CALM,0)
        self.assertEqual(g.rights[p.uid],ALL)
        g.disabled=True
        g.prepare(5,BOOK,{},CALM,0)
        self.assertEqual(g.rights[p.uid],E|A|P|G)
        self.assertTrue(g.develop(p.uid,6))

    def test_redundancy_is_temporary(self):
        g,p=ready("adaptive223")
        q=g._add(5,1,1,rule(1,65),"external")
        for t in range(6,11):
            experience(g,t,x(1),1)
        g.prepare(10,BOOK,{},CALM,0)
        self.assertEqual(g.meter["duplicates"],1)
        self.assertEqual(len(g.opened["ids"]),1)
        self.assertEqual(set(g.nodes),{p.uid,q.uid})
        # Equal solo effects need not agree against an opposing rule.
        other=g._add(10,1,0,rule(2,65),"external")
        other.live=True
        options=[(.1,p),(.2,q),(.09,other)]
        cells=[(x(1,1),0.,0.)]
        self.assertNotEqual(g._pair_key(options[0],options,cells),g._pair_key(options[1],options,cells))

    def test_window_recovery_and_absent_node(self):
        g,p=ready("adaptive223")
        g.prepare(5,BOOK,{},CALM,0)
        self.assertIsNotNone(g.block)
        g.restrict(p.uid,0)
        for t in range(6,6+WINDOW):
            if t>6:
                g.prepare(t-1,BOOK,{},CALM,0)
            g.settle(t,HIGH)
        self.assertIsNone(g.block)
        self.assertEqual(g.meter["starts"],1)
        self.assertEqual(g.meter["retired_credit"],1)
        self.assertNotIn(("id",p.uid),g.scores)
        self.assertEqual(g.last_settlement["n"],WINDOW)
        self.assertAlmostEqual(g.last_settlement["mean"],loss(HIGH))

    def test_randomization_estimand(self):
        p,q=.33,.73
        m=[0.,0.,0.]
        for a,b in product((False,True),repeat=2):
            chance=(p if a else 1-p)*(q if b else 1-q)
            effect=.33+.07*a-.06*b+.12*a*b
            first,second=ht(effect,(a,b),(p,q))
            for k,v in enumerate((*first,second)):
                m[k]+=chance*v
        for y,z in zip(m,(.07+.12*q,-.06+.12*p,.12)):
            self.assertAlmostEqual(y,z)
        self.assertNotAlmostEqual(m[0]+m[1],.13)
        for args in [((True,),(.0,)),((False,True),(.4,)),((1,),(.5,))]:
            with self.assertRaises(ValueError):
                ht(1.,*args)

    def test_selective_reverification(self):
        a=Individual223(teacher_steps=0)
        a.network222,p=ready()
        net=a.network222
        self.assertFalse(a.selective223()["rules"])
        net.profile[p.uid].update(examples=3.,net=.6)
        packet=a.selective223()
        self.assertEqual(len(packet["rules"]),1)
        b=Individual223(teacher_steps=0)
        b.import222(packet)
        self.assertEqual(b.network222.eligible(),[])
        self.assertFalse(b.selective223()["rules"])
        self.assertFalse(b.report222()["live"])
        net.profile[p.uid]["sleep"]=10
        self.assertFalse(a.selective223()["rules"])

    def test_parent_cut(self):
        g,p=ready("child223")
        self.assertFalse(g.profile[p.uid]["cap"]&D)
        self.assertTrue(g.develop(p.uid,1))
        g,p=ready("nogrowth223")
        self.assertFalse(g.develop(p.uid,1))
        self.assertTrue(g.profile[p.uid]["cap"]&D)


if __name__=="__main__":
    main()
