"""Mechanisms that cannot be certified merely by correct simulation averages."""
from itertools import product
from math import prod
import unittest
from rights223 import A,D,E,P,G,ALL,loss,ht,score
from rights224 import Rights224, neighbourhood, risk_reason
from value224 import Prospective224,code,experiment,settle_credit
from routes224 import contrasts
from mind224 import Individual224


def node(g,sign,j=0,src=1,parents=(),kind=None):
    p = g._add(1,src,sign,(((j,10,1),),),
               kind or ("external" if src else "generated"),parents)
    p.live = True
    p.good,p.bad = (8,0) if sign else (0,9)
    g.profile[p.uid].update(net=2.,examples=4.)
    return p


def partitions(codes):
    if not codes:
        yield ()
    else:
        k = codes[0]
        for subset in partitions(codes[1:]):
            yield ((k,),)+subset
            for j,s in enumerate(subset):
                yield subset[:j]+((k,)+s,)+subset[j+1:]


def voting(mode="adaptive224"):
    g = Rights224(mode,1)
    i = node(g,1)
    j = node(g,0,1)
    g.rights = g._masks(10,True)
    g.memory.observe(8,0,1)
    # A rule in the keep direction cannot by itself change an already kept record.
    return g,i,j


def testopen(g,nodes,guard=True):
    g.shortlist = (("guard",False),.5,.3,True,nodes[0].uid,nodes[-1].uid,1) if guard else None
    g._open(12,(.2,)*5,[(0.,-p.uid,int(index==0)) for index,p in enumerate(nodes)])
    return g.block


class Math224(unittest.TestCase):
    def test_all_fifteen_partitions(self):
        summaries = list(partitions(tuple(range(4))))
        self.assertEqual(len(summaries),15)
        for p in product((.15,.33,.63,.80),repeat=2):
            masses = {k:prod(q if k&(1<<j) else 1.-q for j,q in enumerate(p)) for k in range(4)}
            for parts in summaries:
                x = [0.,0.,0.]
                observed = [0.,0.,0.]
                raw,rb = [0.]*3,[0.]*3
                for j,same in enumerate(parts):
                    y = .15+.21*j
                    est = settle_credit(p,same,.412,y)
                    vec = (*est["credit"],est["synergy"])
                    self.assertAlmostEqual(est["mass"],sum(masses[k] for k in same))
                    for k in same:
                        b = (bool(k&1),bool(k&2))
                        self.assertEqual(code(b),k)
                        first,both = ht(.412-y,b,p)
                        for h,v in enumerate((*first,both)):
                            x[h] += v*masses[k]
                            observed[h] += vec[h]*masses[k]
                            raw[h] += v*v*masses[k]
                            rb[h] += vec[h]**2*masses[k]
                for j in range(3):
                    self.assertAlmostEqual(observed[j],x[j])
                    self.assertLessEqual(rb[j],raw[j]+1.e-11)

    def test_no_discrimination_no_credit(self):
        self.assertEqual(experiment((.15,.8),(0,1,2,3)),((0.,0.),0.,1.))
        self.assertEqual(experiment((.37,),(0,1)),((0.,),None,1.))
        self.assertAlmostEqual(experiment((.37,),(1,))[0][0],1./.37)
        for args in [((0.,),(0,)),((.55,),()),((.42,),(0,0)),((.37,),(2,))]:
            self.assertRaises(ValueError,experiment,*args)

    def test_unknown_is_not_inactive(self):
        b = dict(ids=(1,2),match=(0,2),diverged=2,unresolved=8)
        self.assertEqual(contrasts(b),(None,0))
        b.update(diverged=10,unresolved=0)
        self.assertEqual(contrasts(b),(1,0))

    def test_no_postselection_of_team(self):
        # A toy veto is beneficial given the lead but their package is harmful.
        y = (.1,.5,.1,.3)
        matched = [(0,2),(1,),(0,2),(3,)]
        score_all=score_if_changed=interaction=0.
        for k,row in enumerate(matched):
            r=settle_credit((.5,.5),row,.4,y[k])
            v=(int(3 in row)-int(0 in row))*(.4-y[k])/r["mass"]
            score_all+=v/4.
            score_if_changed+=v*int(k in (1,3))/4.
            interaction+=r["synergy"]/4.
        self.assertAlmostEqual(score_all,-.2)
        self.assertAlmostEqual(score_if_changed,.1)
        self.assertAlmostEqual(interaction,.2)

    def test_rolling_forecast_includes_the_last_receipt(self):
        f=Prospective224()
        for k in range(49):
            f.observe(k,(.6 if k==48 else .1,)*5)
        n,total=f.cells[48,0]
        self.assertEqual(n,1.)
        self.assertAlmostEqual(total,(47*loss((.1,)*5)+loss((.6,)*5))/48.)
        self.assertRaises(ValueError,f.observe,50,(.1,)*5)


class RightsTests224(unittest.TestCase):
    def test_veto_cannot_change_alone(self):
        g,i,j = voting()
        base,single,pair = neighbourhood(good(g),[],[(1,)*11])
        self.assertEqual((base,single[i.uid],single[j.uid],pair[i.uid,j.uid]),(0,1,0,0))
        accepted = set()
        for t in range(32):
            a = g._offers(10,{1:(0,.5,1,1)},{},False)
            accepted.add(tuple(-n for _,n,_ in a))
        self.assertEqual(accepted,{(1,),(1,2)})
        self.assertGreater(g.counts224["veto_chosen"],0)
        g.policy224="noveto224"
        self.assertEqual(len(g._offers(10,{1:(0,.5,1,1)},{},False)),1)

    def test_distinct_predictive_and_delayed_credits(self):
        g,i,j = voting()
        b = testopen(g,(i,j))
        for tick in range(13,61):
            g.settle(tick,(.65,)*5)
            self.assertEqual(g.last_settlement is not None,tick==24)
            self.assertEqual(g.matured224 is not None,tick==60)
        self.assertEqual(g.profile[i.uid]["net"],2.)
        self.assertEqual(g.summary()["delayed"],1)
        self.assertEqual(g.matured224["credit"],(0.,0.))
        self.assertEqual(g.summary()["meta_updates"],1)
        self.assertEqual(g.complements[i.uid,j.uid][3],0)

    def test_interventions_do_not_train(self):
        g,i,j = voting()
        g.force=(True,False)
        b=testopen(g,(i,j))
        b.update(match=(1,),diverged=13)
        for t in range(13,61):
            g.settle(t,(.7,)*5)
        self.assertEqual((g.scores,g.future,g.choices),({},{},{}))
        self.assertIsNone(g.matured224["credit"])

    def test_delayed_evidence_survives_retirement_without_reviving(self):
        g,i,j=voting()
        testopen(g,(i,j)).update(match=(1,),diverged=13)
        for t in range(13,25):
            g.settle(t,(.5,)*5)
        g._remove(24,i)
        for t in range(25,61):
            g.settle(t,(.6,)*5)
        self.assertNotIn(("id",i.uid),g.future)
        self.assertNotIn(i.uid,g.profile)
        self.assertFalse(g.complements)
        self.assertEqual(g.summary()["slow_retired"],1)

    def test_g_requires_behavior_and_retains_p(self):
        g,leader,j = voting()
        child = node(g,1,3,parents=(leader.uid,),kind="differentiated")
        b=testopen(g,(child,),False)
        b.update(action=(None,),credit=(-.2,),synergy=None)
        for t in range(4):
            g._score(b,100+t,True)
        self.assertTrue(g.develop(leader.uid,104))
        b.update(action=(1,))
        g._score(b,104,True)
        self.assertFalse(g.develop(leader.uid,105))
        self.assertTrue(g._masks(105,True)[leader.uid]&P)
        self.assertTrue(g.develop(leader.uid,200))

    def test_risk_is_preassignment_only(self):
        g,i,j = voting()
        i.history.extend([((1,)*11,0)]*4)
        self.assertEqual(risk_reason(i,g.profile[i.uid],10),"prediction")
        self.assertEqual(g._offers(10,{1:(0,.4,1,1)},{},False),[])
        self.assertTrue(i.live)
        self.assertTrue(g.develop(i.uid,10))
        i.history.extend([((1,)*11,1)]*6)
        self.assertTrue(g._offers(10,{1:(0,.4,1,1)},{},False))

    def test_transfer_requires_own_observation_and_score(self):
        a=Individual224(teacher_steps=0)
        g=a.network222
        i,j=node(g,1),node(g,0,1)
        self.assertEqual(a.select224()["rules"],[])
        g.complements[i.uid,j.uid]=(1,1.,1.,0)
        self.assertFalse(a.select224()["rules"])
        g.complements[i.uid,j.uid]=(2,1.,1.,1)
        self.assertEqual(len(a.select224()["rules"]),2)
        self.assertEqual(len(a.select224("positive")["rules"]),0)
        g.future["id",i.uid]=(1.,.4)
        g.profile[i.uid]["observed"]=1
        self.assertEqual(len(a.select224("positive")["rules"]),1)
        b=Individual224(teacher_steps=0)
        b.start224(a.select224())
        self.assertFalse(b.export222()["rules"])
        self.assertTrue(all(not p.live for p in b.network222.nodes.values()))
        self.assertRaises(RuntimeError,b.start224,a.select224())

    def test_zero_cap_or_no_imported_evidence(self):
        g,i,j=voting()
        g.restrict(i.uid,E|G|P)
        self.assertEqual(g._masks(1,True)[i.uid],E|G)
        g.restrict(i.uid,0)
        self.assertNotIn(i.uid,g.profile)
        a=Individual224(teacher_steps=0)
        packet={"format":"predicate-222.1","rules":[[0,[[[0,3,1]]]]]*2}
        self.assertRaises(ValueError,a.start224,packet)
        self.assertEqual(a.report224()["units"],0)


def good(g):
    return [(max(.01,p.margin),p) for p in g.nodes.values()]


if __name__=="__main__":
    unittest.main()
