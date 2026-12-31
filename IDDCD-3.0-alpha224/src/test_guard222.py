"""Tests for the separately labelled post-audit safeguards, using researcher-built fixtures."""
from unittest import TestCase,main
from guard222 import EvidenceGuard222
from test_network222 import x,rule,experience


class RiskCases(TestCase):
    def test_shared_receipts_same_rule(self):
        for arm,expected in (("instrumented",True),("distinct",False),("joint_guard",False)):
            g=EvidenceGuard222(arm)
            for s in (0,1):
                g._add(0,s,1,rule(0,15),("generated","external")[s])
            for t,y in enumerate((1,1,0,1,0),1):
                experience(g,t,x(10),y)
            self.assertEqual(g.evaluate(x(10),g.eligible(),True)[0],expected)
            self.assertEqual(g.audit["bonus_flip"],1)
            self.assertEqual(g.audit["shared_receipts"],1)
            self.assertEqual(g.audit["same_expression"],1)
            self.assertEqual(g.stats["masked"],int(expected))
            self.assertEqual(g.stats["external_pivotal"],int(expected))

    def test_nonidentical_overlap(self):
        g=EvidenceGuard222("distinct")
        g._add(0,0,1,rule(0,12),"generated")
        g._add(0,1,1,rule(1,12),"external")
        for t,y in enumerate((1,1,0,1,0),1):
            experience(g,t,x(9,8),y)
        self.assertFalse(g.evaluate(x(9,8),g.eligible(),True)[0])
        self.assertEqual(g.audit["same_expression"],0)
        self.assertEqual(g.audit["shared_receipts"],1)

    def test_known_disjoint_history(self):
        g=EvidenceGuard222("distinct")
        g._add(0,0,1,rule(0,12),"generated")
        g._add(0,1,1,rule(1,12),"external")
        for t,y in enumerate((1,1,0,1,0),1):
            experience(g,t,x(9,16),y)
        for t,y in enumerate((1,1,0,1,0),6):
            experience(g,t,x(16,8),y)
        self.assertTrue(g.evaluate(x(9,8),g.eligible(),True)[0])
        self.assertEqual(g.audit["agreement_filtered"],0)

    def test_local_expiry_and_revalidation(self):
        first,second=x(1,9),x(9,1)
        for arm,expected in (("instrumented",True),("regional",False)):
            g=EvidenceGuard222(arm)
            g._add(0,1,1,rule(0,1)+rule(1,1),"imported")
            for t in range(1,481):
                experience(g,t,first if t<=4 else second,1)
            self.assertTrue(g.nodes[1].live)
            self.assertEqual(g.evaluate(first,g.eligible(),True)[0],expected)
            self.assertTrue(g.evaluate(second,g.eligible(),True)[0])
            self.assertEqual(g.audit["local_expiry"],int(not expected))
            if arm=="regional":
                for t in range(481,485):
                    experience(g,t,first,1)
                    self.assertEqual(g.evaluate(first,g.eligible())[0],t==484)

    def test_union_parent_has_no_authority_over_untried_child(self):
        g=EvidenceGuard222("joint_guard")
        g._add(0,1,1,rule(0,1)+rule(1,1),"imported")
        for i,features in enumerate([x(1,9)]*2+[x(9,1)]*2,1):
            experience(g,i,features,1)
        self.assertTrue(g.nodes[1].live)
        self.assertEqual(len(g.packet()["rules"]),1)
        self.assertFalse(g.evaluate(x(1,9),g.eligible())[0])
        self.assertFalse(g.evaluate(x(9,1),g.eligible())[0])


if __name__=="__main__":
    main()
