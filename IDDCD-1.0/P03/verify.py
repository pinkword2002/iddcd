"""Run unit, metamorphic and reproduction tests. Python standard library only."""
import unittest,tempfile,math,csv,json
from pathlib import Path
from itertools import product
from dataclasses import replace
from model import *
from experiment import (GOAL,challenge,opportunity,correction,recall_trial,legacy,
                        p1_action,stability,save,structure_cases,sensitivity)
root=Path(__file__).resolve().parent
class P3(unittest.TestCase):
    def test_q15_no_D_without_obstruction(self):
        for x,m,z in product([0,.5,1.],repeat=3):
            self.assertEqual(pressure((Need(link=m),),x,z)['pressure'],0.)
        self.assertEqual(run([Frame(gap=1.),Frame()])[-1]['end'],100)
    def test_q15_delayed(self):
        a,b=run([Frame(gap=1),opportunity()])
        self.assertEqual((a['growth'],b['growth']),(0.,8.))
        self.assertEqual(run([Frame(gap=1),opportunity(0)])[-1]['end'],100)
    def test_full_acceptance(self):
        p=Need(.5,restricted=1.,acceptance=1.,emotional=1.)
        self.assertEqual(pressure((p,),1.,1.)['pressure'],0)
        self.assertAlmostEqual(pressure((replace(p,residual=.8),),1.,1.)['pressure'],.4)
    def test_many_needs(self):
        p=Need(.5,restricted=.2)
        self.assertAlmostEqual(pressure((p,p),1.,0.)['pressure'],.4)
    def test_amplification_only(self):
        self.assertEqual([run([challenge(.5,x)])[0]['growth'] for x in (0.,1.)],[20.,40.])
    def test_rivals(self):
        for b in (0.,.5):
            res=[run([challenge(b)],Config(rule=m))[0]['growth'] for m in ['both','saturating']]
            self.assertEqual(res[0],res[1])
        self.assertEqual([run([challenge(.25)],Config(rule=m))[0]['growth'] for m in ['both','saturating']],[20.,30.])
        self.assertEqual(run([challenge(0.)],Config(rule='direct'))[0]['growth'],20.)
    def test_early_gate(self):
        a=run([GOAL])[0];b=run([replace(GOAL,actual=True)])[0]
        self.assertEqual(a['end'],b['end'])
        self.assertAlmostEqual(a['end'],70)
        self.assertEqual(run([replace(GOAL,actual=True,psychological=False)])[0]['end'],100.)
        self.assertEqual(run([replace(GOAL,channels=(0.,)*4)])[0]['end'],100.)
    def test_ambiguous_not_imputed(self):
        with self.assertRaises(ValueError):run([replace(GOAL,psychological=None)])
        with self.assertRaises(ValueError):run([GOAL,Frame(),Frame(kind='recall',event='task')])
    def test_not_ongoing(self):
        m=Frame(kind='maintain',event='task',channels=(1.,0.,0.,0.))
        self.assertEqual(run([GOAL,Frame(),m])[-1]['release'],0.)
    def test_maintenance_all_channels(self):
        for i in range(4):
            m=Frame(kind='maintain',event='task',channels=tuple(float(k==i) for k in range(4)))
            self.assertAlmostEqual(run([GOAL,m])[-1]['end'],49.)
            self.assertAlmostEqual(run([GOAL,replace(m,channels=(1.,)*4)])[-1]['end'],49.)
    def test_memory_specific(self):
        rec=Frame(kind='recall',event='task',channels=(1.,0.,0.,0.),permission=True)
        self.assertEqual(run([rec])[0]['release'],0.)
        self.assertEqual(run([GOAL,Frame(),replace(rec,event='other')])[-1]['release'],0.)
        self.assertEqual(run([GOAL,Frame(),replace(rec,permission=False)])[-1]['release'],0.)
        self.assertGreater(run([GOAL,Frame(),rec])[-1]['release'],0.)
        with self.assertRaises(ValueError):run([GOAL,rec])
    def test_fading(self):
        a=recall_trial(60);b=recall_trial(60,fixed=True)
        self.assertAlmostEqual(a[1]['end'],b[1]['end'])
        self.assertAlmostEqual(a[-1]['end'],49.)
        self.assertLess(b[-1]['end'],.002)
        self.assertGreater(b[1]['release'],b[2]['release'])
    def test_no_rollback(self):
        self.assertAlmostEqual(run(correction(n=0))[-1]['end'],110.)
    def test_conservation_and_floor(self):
        for d,g,k,l,dt in product([0.,1.,100.],[0.,20.,40.],[0.,1e-12,.4,2.,1000.],
                                  [0.,1.,400.],[.1,1.,4.]):
            for eff in ('end','continuous'):
                z=integrate(d,g,k,dt,l,eff)
                self.assertGreaterEqual(z['end'],0.)
                self.assertGreaterEqual(z['release'],0.)
                self.assertAlmostEqual(d+g*dt,z['end']+z['release']+z['other'])
    def test_flow_composition(self):
        for v,g in product([0.,1e-12,.4,10.],[0.,10.,80.]):
            one=integrate(100.,g,v,2.)
            a=integrate(100.,g,v,.33);b=integrate(a['end'],g,v,1.67)
            self.assertAlmostEqual(one['end'],b['end'])
            self.assertAlmostEqual(one['release'],a['release']+b['release'])
    def test_routing(self):
        both=run(correction());blocked=run(correction(m=0.));direct=run(correction(False))
        self.assertEqual([round(z['end'],2) for z in both[:4]],[70.,110.,118.,122.])
        self.assertEqual(direct[3]['end'],120.)
        self.assertEqual(blocked[3]['end'],110.)
    def test_units(self):
        a=integrate(100.,40.,.3)
        b=integrate(1.,.4,.3)
        for k in ['end','release']:self.assertAlmostEqual(a[k],100*b[k])
    def test_long_run(self):
        self.assertTrue(all(x['abs_error']<1e-9 for x in stability()))
        self.assertEqual(integrate(13.,0.,0.,10000.)['end'],13.)
        self.assertEqual(integrate(100.,20.,0.,1000.)['end'],20100.)
    def test_ordered(self):
        for seq in product([Frame(),opportunity(),challenge(),Frame(loss=12.)],repeat=4):
            result=run([GOAL]+list(seq))
            self.assertAlmostEqual(replay(result),result[-1]['end'])
    def test_legacy_profiles(self):
        for z,t,s,c,e in product([0.,.25,.5,.75,1.],repeat=5):
            b=pressure((Need(z,t,s,c,e),),0.,0.)
            self.assertAlmostEqual(b['pressure'],max(0,z-t)+z*s*(1-c*e))
    def test_stock_and_action(self):
        self.assertEqual(p1_action(120.)['action'],p1_action(122.)['action'])
        self.assertNotEqual(p1_action(120.,.9235)['action'],p1_action(122.,.9235)['action'])
    def test_p2(self):
        self.assertEqual([round(z['choice_probability'],4) for z in legacy()],
                         [.6,.4,.4,.7,.7,.45,.45,.45,.45,.30,.30,.30,.30,.325,.325])
    def test_bad_inputs(self):
        for f in [lambda:Frame(gap=2),lambda:Config(rate=-1.),lambda:Need(residual=float('nan')),
                  lambda:Config(rho=1.1),lambda:Frame(kind='goal'),lambda:State(stock=-3),
                  lambda:Frame(duration=0),lambda:run([GOAL,GOAL]),lambda:Config(rule='unregistered')]:
            with self.assertRaises(ValueError):f()
    def test_grid(self):
        g=sensitivity()
        self.assertEqual(len(g),750)
        self.assertEqual(sum(q['sign_flip_by_2'] for q in g),40)
        self.assertLess(max(max(q['max_formula_error'],q['max_history_error']) for q in g),1e-10)
    def test_reproduction(self):
        def match(a,b):
            if isinstance(a,dict):return a.keys()==b.keys() and all(match(v,b[k]) for k,v in a.items())
            if isinstance(a,list):return len(a)==len(b) and all(match(v,w) for v,w in zip(a,b))
            try:return math.isclose(float(a),float(b),abs_tol=1e-10,rel_tol=1e-10)
            except (TypeError,ValueError):return a==b
        def load(p):
            with p.open(encoding='utf-8-sig',newline='') as f:
                return json.load(f) if p.suffix=='.json' else list(csv.DictReader(f))
        names=lambda p:{z.name for z in Path(p).iterdir() if z.suffix in ('.csv','.json')}
        with tempfile.TemporaryDirectory() as temp:
            save(temp)
            base=root/'results'
            self.assertEqual(names(base),names(temp))
            for name in names(base):self.assertTrue(match(load(base/name),load(Path(temp)/name)),name)

if __name__=='__main__':unittest.main(verbosity=2)
