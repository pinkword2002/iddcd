"""Behavioral invariants for horizons, screening, version timers and links."""
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from copy import deepcopy
from rights223 import D,P,A,E,G,ALL
from rights225 import Rights225
from value225 import Return225
from expiry225 import Quarantine225
from gate225 import permissions
from joint225 import slate


def add(g,j=0,sign=1,source=1):
    p=g._add(1,source,sign,(((j,10,1),),),"external" if source else "generated",())
    p.live=True
    p.good,p.bad=(9,0) if sign else (0,8)
    g.profile[p.uid].update(net=2.,examples=4.,cap=ALL)
    g.rights[p.uid]=ALL
    return p


def receipt(purpose,time):
    return (purpose,None,time-1,None)


class Versions(TestCase):
    def setUp(self):
        self.clock=Quarantine225()
        self.book={"a":receipt(0,1),"b":receipt(0,2),"c":receipt(1,4),
                   "d":receipt(3,5),"z":receipt(1,8)}
        self.clock.observe(8,self.book,("z",0,1))

    def test_old_only_and_lens_priority(self):
        c=self.clock
        self.assertEqual(set(c.held(8,self.book,())),{"a","b","c"})
        self.assertEqual(set(c.held(8,self.book,("c",))),{"a","b"})
        self.assertFalse(c.held(7,self.book,()))
        self.assertEqual(len(c.held(31,self.book,())),3)
        self.assertFalse(c.held(32,self.book,()))

    def test_new_personal_version_cannot_inherit_old_clock(self):
        c=self.clock
        frozen=c.snapshot(8,self.book)
        self.book["a"]=receipt(0,10)
        c.observe(10,self.book,("a",0,0))
        self.assertEqual(c.counts["confirmed"],1)
        self.assertEqual(c.counts["shorten"],1)
        self.assertEqual(set(c.held(15,self.book,())),{"b","c"})
        self.assertEqual(c.held(16,self.book,()),("c",))
        self.book["z"]=receipt(0,17)
        c.observe(17,self.book,("z",1,0))
        self.assertIn("a",c.held(17,self.book,()))
        self.assertNotIn("a",c.held(17,self.book,(),frozen))
        self.assertNotIn("b",c.held(17,self.book,(),frozen))

    def test_extension_bounded_and_cannot_extend_frozen_set(self):
        begin=self.clock.snapshot(8,self.book)
        for t in (16,28,40):
            old=self.book["z"][0]
            self.book["z"]=receipt(1-old,t)
            self.clock.observe(t,self.book,("z",old,1-old))
        self.assertEqual(max(q[1] for q in self.clock.watch.values()),44)
        self.assertFalse(self.clock.held(40,self.book,(),begin))
        self.clock.observe(44,self.book)
        self.assertFalse(self.clock.watch)
        self.assertEqual(self.clock.counts["timeout"],3)

    def test_changed_role_removes_old_version(self):
        self.book["a"]=receipt(2,13)
        self.clock.observe(13,self.book,("a",0,2))
        self.assertEqual(self.clock.counts["replaced"],1)
        self.assertNotIn("a",self.clock.held(13,self.book,()))


class LongValue(TestCase):
    def run_path(self,n,override=False):
        g=SimpleNamespace(future={},scores={},nodes={1:SimpleNamespace(sign=1)},last_settlement=None,matured224=None)
        x=Return225()
        data={}
        for t in range(1,n+1):
            gap=(.75 if t%4==1 else .74,)*5
            if (t-1)%12==0:
                f=x.forecasts(g,[(.4,-1,1)],gap)
                data[t]=dict(start=t,ids=(1,),p=(.5,),z=(True,),match=(1,),
                             override=override,forecast225=f)
            g.last_settlement=data.get(t-11)
            g.matured224=data.get(t-47)
            x.observe(t,gap,g)
        return x,g

    def test_only_after_receipt_192(self):
        x,_=self.run_path(191)
        self.assertEqual((len(x.wait),x.done,x.peak,len(x.table)),(15,0,15,0))
        self.assertTrue(all(q for q in x.shorter.values()))
        x,_=self.run_path(192)
        self.assertEqual((len(x.wait),x.done,x.peak),(15,1,15))
        self.assertAlmostEqual(x.latest["means"],.25)
        self.assertAlmostEqual(x.latest["base"],.2)
        self.assertAlmostEqual(x.latest["credit"][0],-.1)
        self.assertEqual((x.latest["start"],x.latest["stop"]),(1,192))
        self.assertEqual(x.latest["pre"][0][0],0.)
        self.assertEqual(len(x.history),192)

    def test_sequence_gaps_rejected_and_horizon_constant(self):
        x,g=self.run_path(3000)
        self.assertEqual(x.peak,15)
        self.assertEqual(x.done,235)
        self.assertEqual(x.total,750)
        self.assertEqual(x.running,48)
        self.assertRaises(RuntimeError,x.observe,3002,(0.,)*5,g)
        self.assertRaises(RuntimeError,x.observe,3000,(0.,)*5,g)
        x.clear()
        self.assertEqual(x.canceled,15)
        self.assertIsNone(x.latest)

    def test_overridden_permission_does_not_become_evidence(self):
        x,_=self.run_path(384,True)
        self.assertEqual((len(x.wait),x.done,x.skipped),(0,0,32))
        self.assertFalse(any(x.shorter.values()))
        self.assertFalse(x.table)

    def test_retire_and_clipping(self):
        x,_=self.run_path(192)
        x._learn(("node",2),1000)
        self.assertEqual(x.table[("node",2)],(1.,.35))
        x.retire(1)
        self.assertNotIn(("node",1),x.table)
        self.assertTrue(all(("node",1) not in a for a in x.shorter.values()))
        self.assertTrue(any(k[0]=="kind" for k in x.table))

    def test_no192_changes_only_propensity_at_this_opening(self):
        g=Rights225("adaptive225",71)
        p=add(g)
        g.trail.table[("node",p.uid)]=(4,1.4)
        b=deepcopy(g)
        b.policy225="no192_225"
        for a in (g,b):
            a._open(200,(.4,)*5,[(.45,-p.uid,1)])
        self.assertEqual(g.block["ids"],b.block["ids"])
        self.assertEqual(g.block["draws"],b.block["draws"])
        self.assertEqual(g.block["forecast225"],b.block["forecast225"])
        self.assertGreater(g.block["p"][0],b.block["p"][0])
        self.assertEqual(b.extra["adjusted"],0)


class Screening(TestCase):
    def setUp(self):
        self.g=Rights225("adaptive225",17)
        self.p=add(self.g)
        self.i=self.p.uid
        self.g.block={"ids":(self.i,)}
        self.g.high=True

    def test_urgent_unknown_withheld_but_proposal_retained(self):
        g=self.g
        self.assertEqual(g.risk(self.i,True),(.5,0))
        self.assertEqual(g.permits(30),())
        g.trace=dict(high=True,step=31)
        g.meter["decision_nodes"]=1
        permissions(g,())
        self.assertEqual(g.rights[self.i],E|A|P|G)
        self.assertEqual(g.meter["decision_nodes"],0)
        self.assertEqual(g.meter["withheld"],1)
        g.high=False
        self.assertEqual(g.permits(31),(self.i,))

    def test_confirmation_and_urgent_controls(self):
        g=self.g
        i=self.i
        g.reliability[(i,True)]=(6.,0.)
        self.assertEqual(g.permits(22),(i,))
        self.assertEqual(g.extra["high_votes"],1)
        g.rights[i]&=~D
        self.assertEqual(g.permits(23),(i,))
        self.assertEqual(g.extra["high_votes"],1)
        g.profile[i]["examples"]=1
        self.assertEqual(g.permits(24),())
        g.policy225="allhigh225"
        self.assertEqual(g.permits(24),(i,))
        g.policy225="quieted225"
        self.assertEqual(g.permits(24),())

    def test_borrow_evidence_support_and_risk(self):
        g=self.g
        i=self.i
        g.reliability[i,False]=(12.,6.)
        self.assertEqual(g.risk(i,True),(.5,3.))
        self.assertTrue(g.warning()["flag"])
        self.assertEqual(g.warning()["coverage"],2)
        self.assertEqual(g.permits(30),())
        g.policy225="norisk225"
        self.assertEqual(g.permits(30),(i,))
        g.escrow=40
        self.assertEqual(g.permits(39),())
        self.assertEqual(g.permits(40),(i,))
        g.disabled=True
        self.assertEqual(g.permits(41),())

    def test_warning_does_not_impute_an_unseen_risk(self):
        g=self.g
        g.reliability[self.i,True]=(2.99,2.99)
        self.assertIsNone(g.warning()["risk"])
        g.reliability[self.i,True]=(3.,1.2)
        self.assertTrue(g.warning()["flag"])
        self.p.live=False
        self.assertEqual(g.warning(),dict(exposed=0,risk=None,coverage=0,flag=False))

    def test_permanent_removal_clears_links_not_just_votes(self):
        g=self.g
        j=add(g,1).uid
        edge=self.i,j
        g.links={edge}
        g.possibilities[edge]=(1,3,0)
        g.trail._learn(("node",self.i),.1)
        g.reliability[self.i,False]=(5.,2.)
        g._remove(20,self.p)
        self.assertFalse(g.links or g.possibilities or g.reliability)
        self.assertNotIn(("node",self.i),g.trail.table)

    def test_link_requires_two_independently_permitted_rules(self):
        g=self.g
        j=add(g,1).uid
        g.links={(self.i,j)}
        regular=[(.4,-self.i,1)]
        with patch("joint225.neighbourhood",return_value=(0,{self.i:1,j:2},{})):
            g.profile[j]["cap"]&=~D
            self.assertEqual(slate(g,5,{},(),regular,False),regular)
            g.profile[j]["cap"]|=D
            all_items=slate(g,6,{},(),regular,False)
            self.assertEqual({-i for _,i,_ in all_items},{self.i,j})
            self.assertEqual(g.extra["changed_pair"],1)
            self.assertIs(slate(g,7,{},(),all_items,False),all_items)
            self.assertEqual(g.extra["changed_pair"],1)
            self.assertEqual(g.possibilities[(self.i,j)][0],1)
            g.policy225="unlink225"
            self.assertIs(slate(g,19,{},(),regular,False),regular)
            self.assertEqual(g.possibilities[(self.i,j)][0],2)

    def test_no_foreign_mask_can_overrule_an_existing_native_vote(self):
        g=self.g
        own=add(g,1,source=0)
        g.trace=dict(step=1,high=False)
        permissions(g,())
        self.assertFalse(g.rights[self.i]&D)
        self.assertTrue(g.rights[own.uid]&D)


if __name__=="__main__":
    main()
