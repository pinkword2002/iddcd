"""Unit and counterexample tests. Run with python -m unittest -v."""
import unittest as u
from dataclasses import replace
from copy import deepcopy
import numpy as np
from model import Agent, Archive, Config, Rule, WORLDS, PAIRS, make_world, distribution, learn, evaluate, scope_event
from frontier import completion


class CheckModel(u.TestCase):
    def test_fixed_state_non_directional(self):
        r=np.random.default_rng(713)
        for _ in range(600):
            a=Agent(tuple(r.random(2)),z=r.normal(),h=r.uniform(-1,1))
            d,p,ps,k=distribution(a,scale=.5)
            d2,p2,ps2,k2=distribution(a,scale=2.)
            self.assertGreater(d,0)
            self.assertLess(p,p2)
            self.assertEqual(k,k2)
            self.assertEqual(ps,ps2)
            self.assertAlmostEqual(sum(ps),1.)
            _,p3,pr3,_=distribution(a,'ordinary',scale=.5)
            self.assertAlmostEqual(p3,p)
            np.testing.assert_allclose(ps,pr3,rtol=1e-14)

    def test_mediation(self):
        a=Agent((1.,0.)); b=Agent((0.,1.))
        self.assertEqual(a.z,b.z)
        a.orient(); b.orient()
        self.assertAlmostEqual(a.z,-b.z)
        self.assertGreater(a.z,0)
        a=Agent((.5,.5),c=1); b=Agent((.5,.5),c=-1)
        a.orient(); b.orient()
        self.assertGreater(a.m,b.m)
        self.assertEqual(a.c,0)

    def test_pending_not_stored(self):
        ones=np.ones((2,64,8),dtype=np.int16)
        ar=Archive(ones,ones[:,:,:3].copy(),(tuple(range(28)),)*2)
        a=Agent((.4,.4)); a.inspect(ar,0,1)
        self.assertIsNone(a.stored[0])
        self.assertIsNotNone(a.pending[0])
        ar.y[1,:,0]=-1
        a.inspect(ar,0,2)
        self.assertIsNone(a.stored[0])
        self.assertIsNone(a.pending[0])
        self.assertFalse(a.versions)

    def test_joint_requires_two(self):
        a=Agent((.4,.4))
        self.assertNotIn(2,a.available())
        a.stored[0]=Rule(0,1)
        self.assertNotIn(2,a.available())
        a.stored[1]=Rule(3,1)
        self.assertEqual(a.available(),[2])

    def test_budget_and_no_rule(self):
        w=make_world(91,'aligned')
        a,slots=learn(w,'dynamic',Config(budget=0))
        self.assertEqual(slots,((),()))
        self.assertFalse(a.versions)
        self.assertEqual(evaluate(a,w.test)['capabilities'],0)
        self.assertEqual(a.feedback,(0.,0.))

    def test_no_test_feedback(self):
        for name in WORLDS:
            w=make_world(92,name)
            x,y=w.test
            self.assertEqual(learn(w,'dynamic'),learn(replace(w,test=(-x,-y)),'dynamic'))

    def test_evaluation_is_read_only(self):
        w=make_world(93,'aligned')
        a,_=learn(w,'dynamic'); prior=deepcopy(a)
        r=evaluate(a,w.test)
        self.assertEqual(a,prior)
        self.assertAlmostEqual(r['accuracy']+r['reversed_accuracy'],1)

    def test_structure_scope(self):
        x={'A':True,'B':True,'C':False}
        e={('A','B'):1,('B','A'):1}
        self.assertTrue(scope_event('AB',x,e))
        self.assertFalse(scope_event('ABC',x,e))
        self.assertIsNone(scope_event('AB',x,{}))
        self.assertFalse(scope_event('AB',x,{('A','B'):0,('B','A'):0}))
        self.assertFalse(scope_event('AB',x,{('A','B'):1,('B','A'):0},True))
        self.assertTrue(scope_event('AB',x,{('A','B'):1,('B','A'):0}))

    def test_counterfactual_reachability(self):
        # Enumerate all possible route sequences through depth 7 as an independent check.
        w=make_world(35,'aligned')
        expected,_=completion(Agent(w.needs),w.archive)
        first=[float('inf')]*3
        def explore(a,d):
            for k in range(3):
                if a.stored[k]: first[k]=min(first[k],d)
            if d==7:return
            for j in a.available():
                b=deepcopy(a);b.inspect(w.archive,j,d+1)
                explore(b,d+1)
        explore(Agent(w.needs),0)
        self.assertEqual(first,[c if c<=7 else float('inf') for c in expected])

    def test_unused_labels(self):
        # The composite label is never read if neither prerequisite can be formed.
        w=make_world(63,'unrelated')
        a,t=learn(w,'dynamic',Config(budget=1))
        self.assertEqual(a.accesses[2],0)

    def test_third_party_data_not_needed(self):
        w=make_world(65,'aligned')
        a,slots=learn(w,'dynamic')
        self.assertEqual((a,slots),learn(w,'ordinary'))
        self.assertEqual(learn(w,'alternate',reference=slots)[1],slots)


if __name__=='__main__':u.main()
