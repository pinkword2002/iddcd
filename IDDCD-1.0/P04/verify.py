"""P4 verification. Python >= 3.9, standard library only."""
from pathlib import Path
from itertools import product
from dataclasses import replace
from statistics import mean
import json,csv,math,tempfile,unittest
from growth import (CUBE,TRAIN,TEST,PAIRS,PHI,BASIC,Case,Adapt,Policy,fit,evaluate,track,analytic,
        limit,harmonic,dot,k2,pair_score,best,apply,Learner,choice,features)
from experiment import FAST,BASE,CONDITIONS,run,gate_grid,trace0,retention_probe
from insight import RULES,TRIPLES,trial,matching,predict,query,disagreement,verify_examples,redundancy
DIR=Path(__file__).resolve().parent
class Audit(unittest.TestCase):
    def test_adaptation_analytic(self):
        for a in CONDITIONS.values():
            for i,z in enumerate(track(1000,a),1):
                if i in (1,2,20,1000):
                    self.assertAlmostEqual(analytic(a,i),z['stock'],places=7)
    def test_p3_initial(self):
        z=next(track(1))
        self.assertEqual((z['growth'],z['stock'],z['c'],z['e']),(20,120,0,0))
        self.assertAlmostEqual(z['next_c'],.4)
        self.assertAlmostEqual(z['next_e'],.1)
    def test_limit(self):
        self.assertAlmostEqual(limit(Adapt()),306.52173913043475)
        self.assertAlmostEqual(limit(FAST),133.19046311441159)
        for a in ['fixed','only_c','partial','shortage']:
            self.assertTrue(math.isinf(limit(CONDITIONS[a])))
        self.assertEqual(limit(Adapt(0,0,restriction=0)),100.)
        self.assertEqual(limit(Adapt(1,1)),120.)
    def test_harmonic(self):
        out=list(harmonic(1000))
        self.assertAlmostEqual(out[-1]['stock'],100+20*math.fsum(1/i for i in range(1,1001)))
        self.assertAlmostEqual(out[-1]['growth'],.02)
    def test_pressure_ceiling(self):
        self.assertLess((limit(FAST)-100)/20,BASE.budget)
        slow=fit(Case().history(),replace(BASE,trigger='pressure'))[0]
        fast=fit(Case().history(),replace(BASE,trigger='pressure',adaptation=FAST))[0]
        self.assertTrue(slow.opens);self.assertEqual(fast.opens,[])
        for z in gate_grid():
            if z['strictly_impossible']:self.assertIsNone(z['trigger_by_32'])
    def test_action_first(self):
        m=Learner()
        x=TRAIN[0]
        self.assertEqual(m.act(x),1)
        self.assertEqual(m.time,0)
        m.observe(x,1,False)
        self.assertEqual(m.history,[(x,-1)])
        self.assertEqual(m.misses,1)
    def test_feedback_asymmetry(self):
        seq=Case().history()
        u,log=fit(seq,log=True)
        self.assertEqual(u.promotions,[10])
        self.assertEqual(log[5]['phase'],'propose')
        self.assertEqual(log[9]['feedback'],0)
        self.assertEqual(log[9]['phase'],'promote')
        self.assertEqual(log[10]['feedback'],1)
        self.assertEqual(log[5]['checked'],0)
    def test_split_integrity(self):
        self.assertEqual(len(TRAIN),32);self.assertEqual(len(TEST),32)
        self.assertTrue(set(TRAIN).isdisjoint(TEST))
        self.assertEqual(set(CUBE),set(TRAIN)|set(TEST))
        for d in (TRAIN,TEST):
            for a,b in product(range(15),repeat=2):
                self.assertEqual(sum(PHI[x][a]*PHI[x][b] for x in d),32 if a==b else 0)
            for a,b in product(range(7),range(15)):
                self.assertEqual(sum(BASIC[x][a]*PHI[x][b] for x in d),0)
    def test_all_signed_tasks(self):
        for k,s in product(range(15),(-1,1)):
            case=Case(k,s)
            model,_=fit(case.history())
            self.assertEqual(model.rule,(k,s));self.assertEqual(evaluate(model,case),1.)
            old,_=fit(case.history(),Policy(trigger='never'))
            self.assertEqual(evaluate(old,case),.5)
    def test_no_training_leakage(self):
        h=Case().history()
        m,_=fit(h)
        snap=repr(vars(m))
        evaluate(m,Case());evaluate(m,Case(1,-1))
        self.assertEqual(repr(vars(m)),snap)
        self.assertEqual(len({x for x,_ in h}),32)
        self.assertTrue(all(x not in TEST for x,_ in h))
    def test_blind_cache_equivalence(self):
        for seed,z in product(range(10),[0.,.1,.2]):
            c=Case(3,-1,seed,z)
            a,r=fit(c.history(),log=True)
            b,w=fit(c.history(),Policy(cached=True),log=True)
            self.assertEqual(a.rule,b.rule)
            for u,v in zip(r,w):
                u.pop('work');v.pop('work');self.assertEqual(u,v)
    def test_pair_kernel(self):
        for x,y in product(CUBE,repeat=2):
            self.assertEqual(dot(features(x),features(y)),k2(x,y))
        self.assertTrue(all(z['replay_same_score'] for z in trace0()[0]))
    def test_ablation(self):
        seq=Case().history()
        m,_=fit(seq)
        m.rule=None
        self.assertEqual(evaluate(m,Case()),.5)
        m.rule=(0,1)
        self.assertEqual(evaluate(m,Case()),1.)
    def test_no_reset_by_default(self):
        m,_=fit(Case().history())
        new=Case(sign=-1,seed=24)
        m,_=fit(new.history(),learner=m)
        self.assertEqual(m.resets,[])
        self.assertEqual(evaluate(m,new),0.)
    def test_rebuild(self):
        m,_=fit(Case().history(),Policy(reset_after=3))
        new=Case(sign=-1,seed=24)
        m,_=fit(new.history(),learner=m)
        self.assertEqual(m.resets,[35])
        self.assertEqual(evaluate(m,new),1.)
    def test_critical_event(self):
        _,a=trace0()
        self.assertEqual([z['score'] for z in a],[.5,1.,.5,1.,.5,1.])
    def test_two_remaining(self):
        for t in product(TRIPLES,(-1,1)):
            kept=matching(RULES,[(x,predict(t,x)) for x in TRAIN[1:]])
            self.assertEqual(len(kept),2);self.assertIn(t,kept)
            self.assertEqual(disagreement(kept,TRAIN[0]),0)
            self.assertEqual(disagreement(kept,TEST[0]),1)
            self.assertEqual(query(kept,(TRAIN[0],TEST[0])),TEST[0])
    def test_single_no_prior(self):
        self.assertEqual(len(RULES),84)
        self.assertEqual(trial((TRIPLES[0],1),n=0)['odd_n'],42)
    def test_active_query(self):
        for t in product(TRIPLES,(-1,1)):
            r=trial(t,1)
            self.assertEqual(r['chosen'],'odd')
            self.assertEqual((r['even_n'],r['odd_n'],r['odd_acc'],r['bad_acc']),(2,1,1.,0.))
    def test_independent_evidence(self):
        tests=verify_examples()
        self.assertEqual(len(tests),1280)
        for p in [.05,.1,.2,.4]:
            calc=math.fsum((p**z['errors'])*(1-p)**(5-z['errors'])*z['score'] for z in tests)/40
            exp=next(z['expected_score'] for z in redundancy() if z['error']==p and z['questions']==5)
            self.assertAlmostEqual(exp,calc)
    def test_varying_order(self):
        self.assertNotEqual(Case().history(),Case(seed=2).history())
        self.assertEqual(Case(noise=.2).history(),Case(noise=.2).history())
    def test_configuration(self):
        for f in [lambda:Case(key=15),lambda:Case(noise=1.1),lambda:Adapt(-.1),lambda:Policy(hold=0),
                  lambda:Policy(errors_allowed=5),lambda:Policy(trigger='unknown')]:
            with self.assertRaises(ValueError):f()
    def test_random_labels(self):
        summary=json.loads((DIR/'results/summary.json').read_text())
        self.assertTrue(.45<summary['null']['fail']['accuracy']<.55)
        self.assertGreater(summary['null']['tolerant']['adopted'],summary['null']['fail']['adopted'])
    def test_retention_probe(self):
        rows=retention_probe()
        self.assertEqual(len(rows),720*7)
        self.assertTrue(all(r['deferred_rule']==r['cached_rule'] for r in rows if r['kept']==12))
        self.assertTrue(any(r['deferred_rule']!=r['cached_rule'] for r in rows if r['kept']==2))
        for k in (1,2,4,6,8,10,12):
            self.assertEqual([r['cached_rule'] for r in rows if r['kept']==k],
                             [r['cached_rule'] for r in rows if r['kept']==12])
        self.assertGreater(mean(r['cached_acc']-r['deferred_acc'] for r in rows if r['kept']==2),.25)
    def test_reproducibility(self):
        def equal(a,b):
            if isinstance(a,list):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
            if isinstance(a,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
            try:return math.isclose(float(a),float(b),abs_tol=1e-9,rel_tol=1e-10)
            except (ValueError,TypeError):return a==b
        def load(p):
            with p.open(encoding='utf-8-sig',newline='') as f:
                return json.load(f) if p.suffix=='.json' else list(csv.DictReader(f))
        names=lambda p:{x.name for x in Path(p).iterdir() if x.suffix in ('.csv','.json')}
        with tempfile.TemporaryDirectory() as td:
            run(td)
            self.assertEqual(names(td),names(DIR/'results'))
            for f in names(td):
                self.assertTrue(equal(load(Path(td)/f),load(DIR/'results'/f)),f)
if __name__=='__main__':unittest.main(verbosity=2)
