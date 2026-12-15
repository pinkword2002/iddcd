import unittest, itertools, math
from dataclasses import replace
from model import (move, Event, sequential, ordered_memory, unordered, bounds,parse,probe,
    State,Settings,Scene,Response,pressure,readout,turn,loop,orient,contrast,additive)
from scenarios import cases

class Tests(unittest.TestCase):
    def test_no_time_decay(self):
        self.assertEqual(sequential(parse('0 0 0'),d0=1.6),1.6)
    def test_no_upper_bound_and_readout(self):
        self.assertEqual(sequential(parse('A+ B+ A+ B+ A+')),2.25)
        self.assertEqual(readout(2.25),1.)
    def test_zero_floor(self):
        self.assertEqual(move(.1,Event('A',.02,1,1))['end'],0)
    def test_influence_no_charge(self):
        self.assertEqual(move(1,Event('A'))['end'],1)
        self.assertGreater(readout(1),readout(.5))
    def test_new_growth_not_immediately_released(self):
        self.assertAlmostEqual(move(1,Event('B',.25,1.))['end'],.75)
    def test_invalid_inputs(self):
        for v in [-1,2,float('nan'),float('inf')]:
            with self.assertRaises(ValueError):move(1,Event('A'),v)
        with self.assertRaises(ValueError):Event('-',1)
        with self.assertRaises(ValueError):ordered_memory([Event('A',0,1,.2)])
        with self.assertRaises(ValueError):unordered([Event('A',.1,1)])
    def test_accepted(self):
        self.assertEqual(pressure(.3,.6,1,1,1),0)
        self.assertGreater(pressure(.3,.6,1,1,.4),0)
        self.assertAlmostEqual(pressure(.7,.6,1,1,1),.1)
    def test_q25(self):
        vals=[readout(move(1,Event('B',0,b))['end']) for o,b in ((1,1),(0,1),(1,0),(0,0))]
        for v,w in zip(vals,[.4,.4,.6,.6]):self.assertAlmostEqual(v,w)
    def test_unknown(self):
        self.assertEqual(bounds(1.,Event('B',0,None)),(.5,1.))
        with self.assertRaises(ValueError):move(1,Event('A',0,None))
        s=cases()[0];options=(replace(s.options[0],attained=None),s.options[1])
        with self.assertRaises(ValueError):turn(State(),replace(s,options=options))
    def test_q25_two_rounds(self):
        for s,v in [('B* B*',.3),('0 B*',.4),('B* 0',.4),('0 0',.6)]:
            self.assertAlmostEqual(probe(parse(s))['shared'],v)
    def test_objective_hidden(self):
        scene=cases()[0]
        self.assertEqual(turn(State(),scene)[0],turn(State(),replace(scene,options=(
            replace(scene.options[0],actual=1),scene.options[1])))[0])
    def test_priority_and_orientation(self):
        x=State()
        self.assertTrue(x.needs[0]>x.needs[1])
        self.assertEqual(turn(x,cases()[0],mode="no_effect")[1]['action'],'defer')
        self.assertEqual([orient(a) for a in ((1,0),(.1,.1),(0,1))],['全我','超我','无我'])
        with self.assertRaises(ValueError):orient((0,0))
    def test_unchosen_expectation(self):
        y,_,_=turn(State(),cases()[0])
        self.assertNotEqual(y.expected[0],State().expected[0])
        self.assertEqual(y.expected[1],State().expected[1])
    def test_temporal_controls(self):
        z=contrast()['contrasts']
        for key in ['shared','ordered']:self.assertAlmostEqual(z[key]['adjusted'],.05)
        for key in ['additive','local','absolute','unordered']:
            self.assertAlmostEqual(z[key]['adjusted'],0)
        self.assertAlmostEqual(z['additive']['raw'],.048)
    def test_cross_task(self):
        self.assertAlmostEqual(contrast(source='B')['contrasts']['local']['adjusted'],.05)
        self.assertAlmostEqual(contrast(source='A')['contrasts']['local']['adjusted'],0.)
    def test_equivalence_including_concurrent(self):
        seq=[Event('A',.13,.37),Event('A',.2,0.),Event('B',.1,.61)]
        for r in (0.,.31,.5,1.):
            for es in itertools.product(seq,repeat=5):
                self.assertAlmostEqual(ordered_memory(es,r),sequential(es,r))
    def test_unordered_permutation_mean(self):
        es=parse('A+ B* A* B+ 0')
        for r in (0,.5,.73,1):
            values=[sequential(x,r) for x in itertools.permutations(es)]
            self.assertAlmostEqual(unordered(es,r),sum(values)/len(values))
    def test_closed_loop(self):
        shared=loop(cases());ordered=loop(cases(),'ordered');off=loop(cases(),'no_effect')
        self.assertEqual([z['action'] for z in shared],[z['action'] for z in ordered])
        self.assertEqual(sum(a['action']!=b['action'] for a,b in zip(shared,off)),3)
        for i,z in enumerate(shared):
            if i:self.assertEqual(z['start'],shared[i-1]['end'])
            self.assertAlmostEqual(z['end'],z['start']+z['growth']-z['release']-z['other'])
    def test_matched_histories(self):
        a,b=parse('B* A+ A+ 0'),parse('0 0 0 0')
        self.assertAlmostEqual(sequential(a),sequential(b))
        self.assertAlmostEqual(probe(a)['shared'],.6)
        self.assertAlmostEqual(additive(a)-additive(b),.0416)
    def test_no_unassigned_charge(self):
        for a in [0,.1,.25,.5]:
            for r in [0,.5,1.]:
                self.assertAlmostEqual(contrast(r,a)['contrasts']['shared']['adjusted'],.4*r*a)
if __name__=='__main__':unittest.main()
