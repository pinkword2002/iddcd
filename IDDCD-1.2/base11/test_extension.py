import csv,unittest,contextlib,io
import numpy as np
from demo import load, one_case, integrated
from learner import Policy, Student, Meta, EXPERTS
from study import DEST, simulate, course
from structures import Search, Catalog, TRAIN, SEALED, SPECS, all_values, use, mutate, test_accuracy, lesson
from recall import Guard

def read(name):
    with open(DEST/(name+'.csv'),encoding='utf-8-sig') as f:return list(csv.DictReader(f))

class Extension(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w,cls.prior=load()
    def sim(self,n=8,model='meta',bonus=.12):
        return Student(np.tile([.5,0.],(n,1)),Policy(model,bonus),self.w,self.prior)
    def test_bounds_and_order(self):
        with self.assertRaises(ValueError):Policy('missing')
        with self.assertRaises(ValueError):Policy('delta',-.01)
        with self.assertRaises(ValueError):Student([[.3,0]],Policy('meta'),self.w)
        s=self.sim()
        with self.assertRaises(RuntimeError):s.feedback([1]*8,[[0,0]]*8,0.)
        x=s.decide()
        with self.assertRaises(RuntimeError):s.decide()
        with self.assertRaises(ValueError):s.feedback([0]*8,[[1,1]]*8,0.)
        self.assertTrue(((x['p']>0)&(x['p']<1)).all())
        self.assertTrue(((x['intrinsic']>=0)&(x['intrinsic']<=.12)).all())
    def test_gate_and_silence(self):
        s=self.sim();s.need[:]=0
        self.assertTrue((s.decide()['intrinsic']==0).all())
        s.feedback([False]*8,[[0,0]]*8,0)
        self.assertTrue((s.count==0).all())
        self.assertTrue((s.v==.5).all())
    def test_bonus_not_supply(self):
        a,b=self.sim(bonus=0.),self.sim()
        self.assertGreater(b.decide()['p'].mean(),a.decide()['p'].mean())
        for s in [a,b]:s.feedback([1]*8,[[0,1]]*8,0)
        np.testing.assert_array_equal(a.observation(),b.observation())
    def test_distinct_attainment(self):
        a,b=self.sim(model='history'),self.sim(model='history')
        for s in [a,b]:
            s.decide();s.feedback([1]*8,[[0,0]]*8,0)
            s.decide();s.feedback([1]*8,[[1,0]]*8,float(s is b))
        self.assertGreater(a.process.stock.mean(),b.process.stock.mean())
        np.testing.assert_allclose(a.decide()['expected'],b.decide()['expected'])
    def test_prior_is_learned_and_normalized(self):
        np.testing.assert_allclose(self.prior.sum(0),[1.,1.])
        m=Meta();p=np.full((10,5,2),.5);p[:,0]=.95
        m.finish_task(p,np.ones((10,2)))
        self.assertGreater(m.prior()[0,0],.2)
        self.assertGreater(self.prior[:,1].max(),.2)
    def test_counterfactual(self):
        x=self.sim().observation()
        self.assertGreater(abs(self.w.latent(x,0)-self.w.latent(x,1)).max(),.01)
        for r in read('embedding'):
            self.assertGreater(float(r['target_std_min']),1.e-3)
            self.assertLess(float(r['mse']),float(r['copy_mse']))
    def test_future_and_external_scores_cannot_change_past(self):
        data=course(2313,16,assessment=True)
        changed={k:a.copy() for k,a in data.items()}
        changed['draw'][9:]=0.
        changed['reply'][8:]=1.
        changed['score'][:]=1.
        changed['right'][:,9:]=0.
        for key in ('history','meta','latent','direct'):
            r,t=[simulate(d,Policy(key,.12),self.w,self.prior,record=True) for d in (data,changed)]
            for k in ('p','x','expected'):
                np.testing.assert_array_equal(r[k][:9],t[k][:9])
            same=simulate(dict(data,score=changed['score']),Policy(key,.12),self.w,self.prior)
            np.testing.assert_array_equal(same['p'],r['p'])
    def test_archived_and_matched(self):
        data=read('actions')
        vals={(r['group'],r['model']):int(r['passed']) for r in data if r['setting']=='standard'}
        self.assertEqual([vals[g,'base'] for g in 'AB'],[1514,398])
        self.assertEqual({int(r['passed']) for r in data if r['setting']=='same12' and r['group']=='all'},{2680})
        for row in data:self.assertEqual(int(row['passed']),round(float(row['rate'])*int(row['n'])))
    def test_rule_pool_separation(self):
        self.assertTrue(set(map(tuple,TRAIN)).isdisjoint(map(tuple,SEALED)))
        for pool in (TRAIN,SEALED):
            f=all_values(pool)
            np.testing.assert_array_equal(f.T@f,128*np.eye(f.shape[1]))
    def test_mutation(self):
        keys=np.arange(9,37);sign=np.ones(28,int)
        child,s=mutate(keys,sign,200)
        for a,b in zip(keys,child):self.assertTrue(set(SPECS[a])<set(SPECS[b]))
    def test_no_practice(self):
        s=Search(3)
        x=TRAIN[:3]
        for j in range(24):s.observe(x,s.attempt(x),np.zeros(3,bool),np.zeros(3,bool))
        self.assertTrue((s.work==0).all() and (s.seen==0).all() and (s.rule<0).all())
    def test_sealed_evaluation_readonly(self):
        s=Search(4)
        scores=s.scores.copy()
        acc=test_accuracy(s,np.arange(10,14),np.ones(4,int))
        self.assertTrue((acc==.5).all())
        np.testing.assert_array_equal(scores,s.scores)
    def test_cache_and_guard(self):
        n=8;bank=Catalog();model=Search(n)
        model.rule[:]=10;bank.remember('A',model);model.rule[:]=23
        self.assertFalse(bank.restore('B',model).any())
        guard=Guard(n,bank,'A')
        k=np.full(n,10);sign=np.full(n,-1)
        self.assertTrue((test_accuracy(guard,k,sign)==0.).all())
        lesson(self.sim(),guard,k,sign,555,4,0.,True)
        self.assertTrue((test_accuracy(guard,k,sign)==1.).all())
    def test_case_demo(self):
        trace=io.StringIO()
        with contextlib.redirect_stdout(trace):
            one_case(1,'B',self.w,self.prior)
            result=integrated(self.w,self.prior,n=32)
        self.assertIn('发言 4 次',trace.getvalue())
        self.assertTrue(result['entered']<=result['n'] and result['solved']<=result['entered'])
    def test_independent_batches(self):
        for name,lo in [('fresh',910),('robust',970)]:
            rows=read(name+'_batches')
            self.assertEqual(set(int(r['seed']) for r in rows),set(range(lo,lo+12)))
            for r in read(name+'_summary'):
                rates=[float(a['rate']) for a in rows if (a['name'],a['setting'])==(r['name'],r['setting'])]
                self.assertEqual(len(rates),12)
                self.assertAlmostEqual(np.mean(rates),float(r['rate']))
