from pathlib import Path
import copy,csv,json,tempfile,unittest
import numpy as np
from iddcd12.rules import (Environment,Pathway,RuleBank,practice,TRAIN,SEALED,F,T,
                             evidence,robust_evidence,rehearse,robust_approved)
from iddcd12.dynamics import Person,Parameters,orientation,mutual,initiate
from iddcd12.access import Workspace
from iddcd12.community import Community,Design
from iddcd12.state import Feedback
from iddcd12.mechanisms import dyad,shift,internal_edit
from iddcd12.empirical import split,features,prepare
from iddcd12.inference import next_probability,predict_many,_design
from iddcd12.study import prior
from iddcd12.switch import hazard_features

R=Path(__file__).resolve().parents[1]/'results'

class Motivation(unittest.TestCase):
    def test_idle_without_drive(self):
        self.assertEqual(initiate(0.,0.,1.,direct=0.)[0],0.)
        self.assertEqual(initiate(0.,0.,1.,direct=1.,gain=0.,lapse=.05),(.05,0.))
        self.assertGreater(initiate(0.,0.,1.,direct=1.)[1],0.)
    def test_observational_equivalence(self):
        u=np.linspace(0,1,25)
        p=initiate(.2,.5,u,direct=0.,gain=.8)
        q=initiate(.2,.5,u,direct=1.,gain=.4)
        np.testing.assert_allclose(p,q)
    def test_bad_arguments(self):
        with self.assertRaises(ValueError):Parameters(direct=1.1)
        with self.assertRaises(ValueError):initiate(1,1,1,cost=0)
        with self.assertRaises(ValueError):Person(1).begin(cue=np.nan)
        with self.assertRaises(ValueError):Pathway(slots=6)
    def test_time_order(self):
        p=Person(2)
        with self.assertRaises(RuntimeError):p.finish(0,experience=0)
        p.begin()
        with self.assertRaises(RuntimeError):p.begin()
        t=p.finish(0,experience=1)
        np.testing.assert_allclose(t['release'],0.)
        self.assertTrue(np.all(t['generation']>0))
        p.begin()
        x=p.finish(0,experience=1)
        np.testing.assert_allclose(x['release'],.65*t['closing'])
        np.testing.assert_allclose(x['closing'],x['opening']+x['generation']-x['release'])
    def test_no_activation(self):
        p=Person(1);p.need[:]=0
        p.begin()
        x=p.finish(0,experience=0)
        self.assertTrue(np.isnan(x['sat']).all())
        self.assertEqual(float(x['closing'][0]),0.)
    def test_satisfaction_is_not_release(self):
        p=Person(1);p.stock[:]=1.
        p.begin()
        x=p.finish(1,experience=0)
        self.assertEqual(x['release'][0],0.)
    def test_emotion_and_belief(self):
        p=Person(1)
        p.begin();p.finish(1,experience=0)
        self.assertLess(float(p.affect.max()),.09)
        self.assertGreater(p.value[0,0],.09)
    def test_triple_states(self):
        self.assertEqual([orientation(0,1),orientation(.8,.2),orientation(1,0)],['无我','超我','全我'])
        self.assertIsNone(orientation(0,0))
        self.assertIsNone(mutual(1,1,1,1,None,1))
        self.assertFalse(mutual(1,1,0,1,None,1))
    def test_relations(self):
        self.assertEqual(dyad('mixed')['pair'],1)
        self.assertEqual(dyad('mixed','teacher_school')['pair'],0)
        self.assertEqual(dyad('required')['pair'],0)
        self.assertEqual(dyad('unknown')['pair'],'unknown')
    def test_optional_upward_effect(self):
        x=Person(1);x.begin();z=x.finish(1,experience=0)
        self.assertGreater(shift(x.need[0],z)[1],x.need[0,1])
    def test_mental_event(self):
        self.assertGreater(internal_edit()[-1]['after'],.2)
        self.assertEqual(internal_edit(compile_on=False)[-1]['after'],.2)

class Access(unittest.TestCase):
    def test_precompilation(self):
        a=Workspace(2,access_on=False)
        a.reflection([.5,.1],0)
        self.assertTrue(np.isfinite(a.last['level0']).all())
        self.assertTrue(np.isnan(a.read('level0')).all())
    def test_old_access_and_new_inference(self):
        a=Workspace(1);a.reflection(.8,0)
        a.compile_on=False
        result=a.read('level0')*2
        new=a.transfer([('new',result,np.tanh)],[[1]],[[1]])
        self.assertTrue(np.isfinite(result).all())
        self.assertTrue(np.isnan(new['new']).all())
    def test_report_independent(self):
        a=Workspace(1,report=False);a.reflection(.6,2)
        self.assertTrue(np.isfinite(a.read('level2')).all())
        self.assertTrue(np.isnan(a.say('level2')).all())
        self.assertEqual(a.spent[0],3)
    def test_incomplete_compilation(self):
        a=Workspace(1,slots=1)
        p=a.transfer([('result',.5,np.tanh),('basis',.7,np.tanh)],[[1,.3]],[[1,1]])
        self.assertTrue(np.isfinite(p['result'][0]))
        self.assertTrue(np.isnan(p['basis'][0]))
    def test_budget(self):
        a=Workspace(2,slots=3)
        a.transfer([('X',1,np.tanh),('Y',2,np.tanh)],[[1,0],[0,1]],[[1,1],[1,1]],np.array([0,1]))
        self.assertEqual(a.spent.tolist(),[0,1])

class Learning(unittest.TestCase):
    def test_disjoint(self):
        self.assertFalse(set(map(tuple,TRAIN))&set(map(tuple,SEALED)))
        for arr in [F,T]:
            np.testing.assert_equal(arr.T@arr,np.eye(93)*128)
    def test_rule_legacy(self):
        w=Environment(8,17)
        acc,_=prior(w,20)
        self.assertEqual(acc.shape,(8,))
    def test_output_is_not_feedback(self):
        w=Environment(12,21)
        x,_=practice(w,22)
        before=x.score.copy()
        _=w.transfer(x)
        np.testing.assert_array_equal(x.score,before)
    def test_no_report_same(self):
        w=Environment(32,99)
        a,_=practice(w,24)
        b,_=practice(w,24,Pathway(report=False))
        self.assertTrue((a.first_report>0).any())
        self.assertFalse((b.first_report>0).any())
        np.testing.assert_array_equal(a.current,b.current)
        np.testing.assert_array_equal(a.cache,b.cache)
    def test_equivalent_computation(self):
        w=Environment(64,481)
        a,_=practice(w,24)
        b,_=practice(w,24,Pathway(compile_on=False,bypass=True))
        np.testing.assert_array_equal(a.current,b.current)
        np.testing.assert_array_equal(a.cache,b.cache)
        self.assertFalse(b.explicit.any())
    def test_memory_and_rule(self):
        w=Environment(48,33)
        a,_=practice(w,24)
        before=w.transfer(a)
        a.clear_episodes()
        np.testing.assert_array_equal(before,w.transfer(a))
        self.assertFalse(rehearse(a)[0].any())
        np.testing.assert_allclose(w.transfer(a,recall=False),.5)
    def test_post_training(self):
        w=Environment(80,19)
        a,_=practice(w,24,Pathway('random',compile_on=False))
        old=w.transfer(a)
        changed,b=rehearse(a)
        self.assertTrue(changed.any())
        self.assertGreater(w.transfer(a).mean(),old.mean())
    def test_bound(self):
        w=Environment(128,25)
        a,_=practice(w,24)
        self.assertTrue(np.all(robust_evidence(a)<=evidence(a)+1.e-9))
        self.assertTrue((robust_approved(a)<=a.licensed).all())
        a.current[:]=1
        self.assertFalse(robust_approved(a).any())
    def test_evidence_matches_direct_calculation(self):
        w=Environment(16,123,noise=0)
        a,_=practice(w,24)
        r=np.flatnonzero(a.licensed)[0]
        ix,y=a.cache[r,:24].T
        pred=F[ix,abs(a.current[r])-1]*np.sign(a.current[r])
        n=(y==1).mean()
        alt=np.prod(np.where(pred==y,.9,.1))/(2*F.shape[1])
        null=np.prod(np.where(y==1,n,1-n))
        self.assertAlmostEqual(robust_evidence(a)[r]/(alt/null),1.,places=10)
    def test_state_copy(self):
        a=Community(20); a.run(8)
        b=copy.deepcopy(a)
        self.assertEqual(a.run(8,True),b.run(8,True))
    def test_no_future_information(self):
        a=Community(8);b=copy.deepcopy(a)
        b.response[5:]=0
        b.env.flips[:,5:]=True
        self.assertEqual(a.run(5,True),b.run(5,True))
    def test_skip(self):
        a=Community(4)
        a.advance(force=False)
        self.assertFalse(a.rules.seen.any())
        self.assertFalse(a.feedback.seen.any())
        self.assertFalse(a.rules.ws.spent.any())
    def test_finite_trajectory(self):
        a=Community(18,Design(seed=663,context_change=True))
        for i in range(32):
            d=a.advance()
            self.assertTrue(np.all((d['willing']>=0)&(d['willing']<=1)))
            self.assertTrue(np.all(d['balance']>=0))
            self.assertTrue((d['pair']<=d['go']).all())
        with self.assertRaises(ValueError):a.advance()

class Choice(unittest.TestCase):
    def test_hash_before_input(self):
        with tempfile.TemporaryDirectory() as p:
            empty=Path(p)/'data.zip';empty.write_bytes(b'wrong')
            with self.assertRaises(ValueError):prepare(empty)
    def test_split(self):
        p=split(np.repeat([0,1],[199,201]))
        self.assertEqual(np.bincount(p).tolist(),[240,80,80])
    def test_sequence_has_no_future(self):
        a=np.tile(np.arange(310)%4,(2,1));b=1-a%2
        c=a.copy();d=b.copy()
        c[:,160:]=(c[:,160:]+1)%4;d[:,160:]=1-d[:,160:]
        g=np.arange(2)
        for fn in (features,_design):
            x,n=fn(g,a,b);x2,n2=fn(g,c,d)
            np.testing.assert_allclose(x[:,:101],x2[:,:101])
            z,_=hazard_features(x,n,a[:,60:],g,'dynamic')
            z2,_=hazard_features(x2,n2,c[:,60:],g,'dynamic')
            np.testing.assert_allclose(z[:,:100],z2[:,:100])
    def test_exported_predictor(self):
        s=[(a,int(j%3!=a)) for a in range(4) for j in range(15)]+[(3,0),(3,1)]
        p=next_probability(s)
        self.assertTrue(((p>0)&(p<1)).all())
        self.assertAlmostEqual(p.sum(),1.)
        with self.assertRaises(ValueError):next_probability(s[:7])
    def test_paired_loss(self):
        with (R/'paired_losses.csv').open() as f:rows=list(csv.DictReader(f))
        h=json.loads((R/'human.json').read_text())['conditions']['test']
        self.assertEqual(len(rows),h['ntest'])
        for k,r in h['scores'].items():
            self.assertAlmostEqual(np.mean([float(row[k]) for row in rows]),r['nll'])
    def test_feedback_no_outcome_on_inaction(self):
        f=Feedback(2,2)
        f.update([0,-1],[1,0])
        self.assertEqual(f.seen.sum(),1)
        with self.assertRaises(ValueError):f.update([0,1],[1,2])
