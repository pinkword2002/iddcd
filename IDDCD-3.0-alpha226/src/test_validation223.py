"""Check identification, publication contracts, historical definitions and replay failure modes."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
from random import Random
from unittest import TestCase,main

import bench223 as b
import check223 as chk
import fork223 as f
import fork_check223 as independent
from network222 import VERSION
import stats223 as st
from verify222 import core


class Verification(TestCase):
    def test_frozen(self):
        core()
        self.assertEqual(b.lock(),"6ada6d38897fba62904cc0e68bc26d908acb80c3b28432c08830dcb46fba63df")
        self.assertEqual(f.check(),"0f5aef563a46c3ac533ace1dffdcadd88c2c8c755645512c3ad88e4cc39392f6")
        sp=list(b.specs())
        self.assertEqual(len(sp),324)
        self.assertEqual(sum(len(r[-1]) for r in sp),3376)
        self.assertEqual(sum(len(r[-1])*r[-2] for r in sp),8326400)
        self.assertFalse({r[1] for r in sp}&{r[0] for r in f.specs()})
        self.assertEqual(len({r[1] for r in sp}),116)
        self.assertEqual(len({r[0] for r in f.specs()}),32)
        self.assertEqual(len(list(f.specs())),64)

    def test_integer_support_and_family(self):
        self.assertEqual(st.percentile([1,2,7],Fraction(3,4)),Fraction(9,2))
        worlds=[bytes(row) for row in product(range(3),repeat=3)]
        a=st.integer_pair([0,0,0],10,worlds,4,0,True)
        self.assertEqual(a["interval"],[0.,0.])
        self.assertFalse(a["passed"])
        zero=st.integer_pair([1,1,1],100,worlds,48,.01,False)
        self.assertTrue(zero["passed"])
        rows=[]
        for k in range(2):
            for t in range(2):
                rows.append(dict(case=t,seed=k,arms={"a":dict(post=dict(n=1216,S=144/1216)),
                    "b":dict(post=dict(n=1216,S=(144+12*(2*t-1))/1216))}))
        self.assertEqual(st.differences(rows,"a","b","S"),([0,0],2432))

    def test_shocks_and_assignments_are_disjoint(self):
        old=dict(windows=60)
        self.assertIs(chk.physical_view(old,60),old)
        with self.assertRaises(AssertionError):
            chk.physical_view(old,20)
        new=dict(windows=[[1],[2]],summary={})
        self.assertEqual(chk.physical_view(new,20)["windows"],20)
        self.assertEqual(new["windows"],[[1],[2]])

    def test_tampered_assignment(self):
        p=.25
        z=Random("IDDCD223/rights/80").random()<p
        win=[1,[1],[["role","external",1,False]],[2],[p],[z],[.06,[0.],None]]
        s=dict(starts=1,complete=1,waiting=0,pairs=0,paired_complete=0,slot_trials=1,
               slot_allow=int(z),no_decision=int(not z),rejected=int(not z),canceled=0,
               cells=1,units=1,added=1,removals=0,decision_nodes=0,eligible_proposals=1,
               active=1,kept=12,proposal_checks=0,proposal_wins=0,proposal_losses=0,
               guarded_steps=0,gated_steps=1)
        row=dict(windows=[win],summary=s,rights="aa"*32,selected={"rules":[]},all={"rules":[]},
                 peak_cells=1,network={"present":1})
        gaps=[(.1,)*5]*13
        ok=chk.accounting(b.OWN,row,80,0,gaps)
        self.assertEqual(ok["completed"],1)
        for i,value in ((0,0),(1,[1,1]),(3,[0]),(4,[.99]),(5,[not z]),
                        (6,None),(6,[.06,[.07],None]),(6,[.06,[0.],0.])):
            bad=deepcopy(row)
            bad["windows"][0][i]=value
            with self.assertRaises(AssertionError):
                chk.accounting(b.OWN,bad,80,0,gaps)
        with self.assertRaises(AssertionError):
            chk.accounting(b.OWN,row,80,0,[(.75,)*5]+gaps[1:])
        with self.assertRaises(AssertionError):
            chk.accounting(b.OWN,row,80,0,gaps[:-1])

    def test_interaction_sign_and_marginals(self):
        costs={"00":.7,"10":.5,"01":.6,"11":.1}
        values=independent.estimands(.7,[.25,.75],costs,"00",[.7,[0.,0.],0.])
        self.assertAlmostEqual(values["joint"][0]["truth"],.3)
        self.assertAlmostEqual(values["marginal"][0]["truth"],.425)
        self.assertAlmostEqual(values["marginal"][1]["truth"],.175)
        with self.assertRaises(AssertionError):
            independent.estimands(.7,[.25,.75],costs,"00",[.7,[0.,0.],.1])
        with self.assertRaises(AssertionError):
            independent.estimands(.7,[.25,.75],{"00":.7},"00",[.7,[0.,0.],0.])

    def test_transport_balancing(self):
        def packet(n):
            return dict(format=VERSION,rules=[[1,[[[0,k,1]]]] for k in range(n)])
        for a,c in ((0,0),(1,4),(4,1)):
            row=dict(group="relation",case="pair",seed=0,
                 arms={b.OWN:dict(all=packet(5),selected=packet(a)),"sham223":dict(selected=packet(c))})
            p=b.transfer(row)
            self.assertEqual(p["filtered"],packet(a))
            self.assertEqual(len(p["sample"]["rules"]),a)
            self.assertEqual(len(p["tight"]["rules"]),min(a,c))
            self.assertEqual(len(p["placebo"]["rules"]),min(a,c))
            self.assertEqual(p["blank"],packet(0))


if __name__=="__main__":
    main()
