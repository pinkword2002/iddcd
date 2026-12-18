import unittest
from dataclasses import replace
import numpy as np
from dynamics import Process, Rules
from prediction import schedule, features, fit, truth
from classroom import prepared, simulate
from iddcd.engine import Engine
from probes import probe


class BoundaryTests(unittest.TestCase):
    def single(self,cue=1.,supply=0.,**conditions):
        a=Process(1)
        a.start(cue)
        return a.finish(supply,**conditions)

    def test_inactive_not_zero_satisfaction(self):
        for s in (0.,1.):
            a=self.single(0.,s,restraint=1.,denial=1.)
            self.assertTrue(np.isnan(a['satisfaction']).all())
            self.assertEqual(a['growth'][0],0.)

    def test_active_unnoticed(self):
        a=Process(1)
        x=a.start([1,0],awareness=0.)
        self.assertTrue(np.isnan(x['reported']).all())
        self.assertGreater(a.finish(0.)['growth'][0],0.)

    def test_report_silence_no_behavior_change(self):
        a,b=Process(1),Process(1)
        x,y=a.start(.3),b.start(.3,awareness=0.)
        np.testing.assert_array_equal(x['effort'],y['effort'])
        np.testing.assert_array_equal(a.finish(0.)['closing'],b.finish(0.)['closing'])

    def test_satisfied_no_pressure(self):
        self.assertEqual(self.single(1.,1.,denial=1.)['growth'][0],0.)

    def test_two_acceptance_channels(self):
        a=self.single(accept_cog=1.,accept_em=1.,floor=0.,restraint=1.,accept_act=1.)
        b=self.single(accept_cog=1.,accept_em=1.,floor=0.,restraint=1.,accept_act=0.)
        c=self.single(accept_cog=1.,accept_em=0.,floor=0.,restraint=1.,accept_act=1.)
        self.assertEqual(a['growth'][0],0.)
        self.assertGreater(b['growth'][0],0.)
        self.assertGreater(c['growth'][0],0.)

    def test_floor(self):
        a=self.single(accept_cog=1.,accept_em=1.,floor=.08)
        self.assertAlmostEqual(a['pressure'][0,1],.08)

    def test_restrictions(self):
        vals=[self.single(restraint=b,denial=v,accept_act=0.)['growth'][0]
              for b,v in [(0,0),(1,0),(1,1)]]
        self.assertTrue(vals[0]<vals[1]<vals[2])

    def test_reactivation_no_spending(self):
        p=Process(1)
        p.stock[:]=1.
        p.start(0.)
        x=p.finish(1.8)
        self.assertGreater(x['act'].min(),0.)
        self.assertEqual(x['closing'][0],1.)

    def test_inactive_with_latent_stock(self):
        p=Process(1)
        p.stock[:]=.01
        p.start(0.)
        x=p.finish(0.)
        self.assertTrue(np.isnan(x['satisfaction']).all())
        self.assertEqual(x['closing'][0],.01)

    def test_release_without_satisfaction(self):
        p=Process(1)
        p.stock[:]=1.
        p.start(1.)
        x=p.finish(0.,attained=1.)
        self.assertGreater(x['release'][0],0.)
        self.assertGreater(x['growth'][0],0.)
        self.assertAlmostEqual(x['closing'][0],1.+x['growth'][0]-x['release'][0])

    def test_release_from_opening_only(self):
        self.assertEqual(self.single(attained=1.)['release'][0],0.)

    def test_no_release_from_supply_alone(self):
        p=Process(1)
        p.stock[:]=1.
        p.start(1.)
        self.assertEqual(p.finish(1.)['release'][0],0.)

    def test_retained_structure_after_release(self):
        p=Process(1,Rules(release=1.))
        p.stock[:]=1.
        p.start(1.)
        p.finish(1.8,attained=1.)
        x=p.start(1.)
        self.assertEqual(x['opening'][0],0.)
        self.assertTrue((x['mutation']>0).all() and (x['habit']>0).all())
        self.assertLess(p.finish(1.)['satisfaction'].max(),1.)

    def test_direction_and_regulation(self):
        levels=[]
        for c in (-.18,0.,.18):
            p=Process(2,Rules(cross=c))
            p.m[:]=[1,0]
            p.stock[:]=1.
            x=p.start(0.,regulation=[[1],[0]])
            self.assertEqual(x['act'][0,1],x['act'][1,1])
            self.assertLess(x['effort'][0,1],x['effort'][1,1])
            levels.append(x['act'][0,1])
        self.assertTrue(levels[0]<levels[1]<levels[2])

    def test_influence_not_conserved(self):
        p=Process(2)
        p.stock[:]=1.
        x=p.start(0.,susceptibility=[[1,0],[1,1]])
        self.assertEqual(x['influence'][0,0],x['influence'][1,0])
        self.assertGreater(x['influence'][1].sum(),x['influence'][0].sum())

    def test_bound_and_order_checks(self):
        p=Process(1)
        with self.assertRaises(RuntimeError):p.finish(0.)
        with self.assertRaises(ValueError):p.start(-1.)
        with self.assertRaises(ValueError):Rules(gain=1.01)
        p.start(1.)
        with self.assertRaises(RuntimeError):p.start(.5)
        with self.assertRaises(ValueError):p.finish(0.,attained=np.nan)
        self.assertEqual(p.finish(0.,loss=100.)['closing'][0],0.)

    def test_history_equivalence(self):
        data=schedule(92,50,45,True)
        np.testing.assert_allclose(features(data,Rules()),features(data,Rules(mode='replay')),atol=1e-12,rtol=0.)

    def test_no_lookahead(self):
        for mode in ('stock','off','trace','replay'):
            data=schedule(100,5,8)
            rule=Rules(mode=mode)
            a=features(data,rule)
            for k in ('supply','z','draw','ac','ae','aa','b','v'):
                data[k][3:]=0.
            for k in ('cost','cue','reg','sus'):
                data[k][4:]=0.
            np.testing.assert_array_equal(a[:4],features(data,rule)[:4])

    def test_probe(self):
        self.assertGreater(probe('stock',0,0)[1],probe('stock',1,0)[1])
        for mode in ('off','trace'):
            self.assertEqual(probe(mode,0,0),probe(mode,1,0))

    def test_learning(self):
        data=schedule(7,180,22)
        x=features(data,Rules())
        y=(data['draw']<truth(x)).astype(float)
        w=fit(x,y)
        self.assertTrue(np.isfinite(w).all())
        self.assertLess(w[1],0.)
        self.assertGreater(w[2],0.)

    def test_old_engine(self):
        pre=prepared()
        out=simulate(pre,'legacy')
        for i in (0,4,50,1777,1919):
            old=Engine(i+1).run(24)
            for j in (0,1):
                np.testing.assert_allclose([r[j]['p'] for r in old.log],out['p'][:,i*2+j],rtol=0,atol=1e-12)
                self.assertEqual(old.agents[j].skill.accuracy==1.,out['passed'][i*2+j])


if __name__=='__main__':
    unittest.main()
