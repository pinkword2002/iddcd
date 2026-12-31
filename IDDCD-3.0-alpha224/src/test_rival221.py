"""Tests on synthetic inputs and allocated engineering seeds, not evaluation worlds."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from mind220 import Individual220
from prev212 import ARCS179
from rival_rules221 import PairRule221, RULES
from scenes217 import World217
import rival_study221 as study

def fact(role, step):
    return role,.4,step-1,1.


class PairRules(TestCase):
    def setUp(self):
        self.a = PairRule221('swap12',stream=41)
        self.a.wm.service.update(A=fact(1,4), B=fact(2,8), C=fact(1,9), D=fact(4,6))
        self.a.t=9
        self.a._observe_pair(fact(2,2),1)

    def test_scope_excludes_todays_and_unrelated_records(self):
        view=self.a._temporary_view()
        self.assertEqual([v[0] for v in view.values()],[2,1,1,4])
        self.assertEqual([v[0] for v in self.a.wm.service.values()],[1,2,1,4])
        self.a.transpose=False
        self.assertEqual([v[0] for v in self.a._temporary_view().values()],[None,None,1,4])

    def test_copy_does_not_change_lease_or_reliability(self):
        self.a.t=12
        self.a._observe_pair(fact(1,6),2)
        self.a.t=15
        self.a._observe_pair(fact(2,5),1)
        self.assertEqual(self.a.pair,(2,1,9))
        self.a.t=20
        self.assertTrue(self.a._temporary_view())
        self.a.t=21
        self.assertIsNone(self.a._temporary_view())

    def test_first_observation_and_negative_evidence(self):
        self.a.t=11
        self.a._observe_pair(None,1)
        self.a._observe_pair(fact(1,10),1)
        self.a._observe_pair(fact(0,2),0)
        self.assertEqual(self.a.pair,(2,1,9))
        self.a._observe_pair(fact(1,3),1)
        self.assertIsNone(self.a.pair)

    def test_no_falsification_ablation(self):
        other=PairRule221('open12')
        other.t=9
        other._observe_pair(fact(2,2),1)
        other.t=11
        other._observe_pair(fact(2,3),2)
        self.assertEqual(other.pair,(2,1,9))

    def test_reversal_or_other_pair(self):
        self.a.t=19
        self.a._observe_pair(fact(1,9),2)
        self.assertEqual(self.a.pair,(1,2,19))
        self.a.t=23
        self.a._observe_pair(fact(2,3),4)
        self.assertEqual(self.a.pair,(2,4,23))
        self.a.t=35
        self.a._observe_pair(fact(2,4),4)
        self.assertEqual(self.a.pair,(2,4,35))

    def test_restored_on_exception_and_no_new_imputed_links(self):
        old=self.a.wm.service
        def probe(agent,o,d):
            self.assertIsNot(agent.wm.service, old)
            agent.near220[o.site]={2:('A',1,agent.t,3),4:('D',2,agent.t,5)}
            raise RuntimeError('stop')
        with patch.object(Individual220,'_navigate',probe):
            with self.assertRaisesRegex(RuntimeError,'stop'):
                self.a._navigate(SimpleNamespace(site='C'),())
        self.assertIs(self.a.wm.service,old)
        self.assertEqual(self.a.near220['C'],{4:('D',2,9,5)})

    def test_migration_and_lock(self):
        b=deepcopy(self.a)
        b.enter()
        self.assertIsNone(b.pair)
        self.a.freeze()
        self.assertIsNone(self.a.pair)
        self.assertIsNone(self.a._temporary_view())

    def test_negative_control_and_guarded_clocks(self):
        with patch.object(study,'T',320):
            baseline=study.trial(32189600,41,'adaptive220','stable')
            for option in ('swap12','hide6','open12'):
                result=study.trial(32189600,41,option,'stable')
                self.assertEqual(result,baseline)

    def test_rival_selection_and_deployment(self):
        from rival221 import Rival221, SELECTED
        a=Rival221(714,stream=433)
        b=PairRule221(SELECTED,714,stream=433)
        w=World217(32189603,'patch')
        routes=set()
        for _ in range(640):
            o=w.public
            action=a.decide(o,w.gaps)
            self.assertEqual(action,b.decide(o,w.gaps))
            self.assertEqual(a.last,b.last)
            self.assertEqual(action,a.decide(o,w.gaps))
            v=a.perspectives()
            self.assertEqual(v['route'],ARCS179[a.last['route']])
            routes.update(v['route'])
            self.assertEqual(len(v['six']),6)
            self.assertEqual(tuple(v['six'][2:4]),(o.present, not o.present and not o.trace))
            self.assertIsNone(v['six'][1])
            self.assertIsNone(v['six'][5])
            receipt=w.step(action,a.last['tokens'])
            a.receive(receipt)
            b.receive(receipt)
            self.assertEqual(a.pair,b.pair)
            self.assertEqual(a.wm.service,b.wm.service)
        self.assertEqual(len(routes),6)

    def test_rejected_receipt_cannot_trigger(self):
        x=PairRule221('swap6',714,stream=44)
        w=World217(32189604,'clean')
        action=x.decide(w.public,w.gaps)
        r=w.step(action,x.last['tokens'])
        with self.assertRaises(ValueError):
            x.receive(replace(r,serial=r.serial+1))
        self.assertIsNone(x.pair)
        x.receive(r)
        pair=x.pair
        with self.assertRaises(ValueError):
            x.receive(r)
        self.assertEqual(x.pair,pair)

    def test_replay_catches_changed_facts(self):
        with patch.object(study,'T',340):
            seed=32189605
            record=study.trial(seed,412,'swap12','exchange')
            clock=study.confirm.schedule(seed,'exchange')
            stats,first=study.replay(record,*clock,'swap12')
            self.assertGreater(stats['alerts'],0)
            self.assertGreaterEqual(first,217)
            with self.assertRaises(AssertionError):
                study.replay(record,*clock,None)
            record['code'][0]+=8
            with self.assertRaises(AssertionError):
                study.replay(record,*clock,'swap12')

    def test_disjoint_and_complete(self):
        dev=set(study.jobs(True))
        val=set(study.jobs(False))
        self.assertEqual((len(dev),len(val)),(8,24))
        self.assertTrue({x for x,y in dev}.isdisjoint(x for x,y in val))
        self.assertTrue({y for x,y in dev}.isdisjoint(y for x,y in val))
        self.assertEqual(len(RULES),8)
        self.assertEqual(len(study.CASES)*study.T*(len(dev)*len(RULES)+len(val)*4),1966080)


class Counterexamples(TestCase):
    def test_pairwise_observations_cannot_identify_triples(self):
        from rival_bound221 import certificate
        result=certificate()
        self.assertEqual(result['matched_site_pairs'],28)
        self.assertEqual(result['conditional_hit'],[['0','1'],['1','0']])
        self.assertEqual(result['minimax'],'1/2')
        self.assertEqual(result['probe_increment_by_retention']['1/4'],'-1/10')
        self.assertEqual(result['probe_increment_by_retention']['3/4'],'1/10')

    def test_signed_correlation(self):
        from rival_probe221 import evidence
        models=evidence()['models']
        self.assertEqual(models['fixed'][1],'-1/12')
        self.assertEqual(models['varying'][1],'1/12')
        self.assertEqual(models['region'][1],'1/4')
        self.assertEqual(models['region'][-1],'0')

    def test_prevalidation_lock(self):
        import json
        from pathlib import Path
        from rival221 import SELECTED
        here=Path(__file__).resolve().parent
        report=json.loads((here/'rival_lock221.json').read_bytes())
        self.assertEqual(report['selection'],SELECTED)
        for name,sha in report['before_validation'].items():
            self.assertEqual(study.digest(here/name),sha,name)


class AdversarialChecks(TestCase):
    def test_role_permutations_and_boundary_cases(self):
        # Only the additional pair mechanism is permutation-equivariant. Five
        # embodied needs in the inherited policy may have distinct dynamics.
        from itertools import permutations
        for rule,(transpose,span,refute) in RULES.items():
            a=PairRule221(rule)
            for x,y,z,t,k in permutations(range(5)):
                a.pair=None
                a.t=11
                a._observe_pair(fact(x,4),y)
                a.wm.service={0:fact(x,2),1:fact(y,3),2:fact(z,1),3:fact(t,4),
                              4:fact(k,5),5:fact(y,11)}
                v=a._temporary_view()
                self.assertEqual(tuple(row[0] for row in v.values()),
                                 (y if transpose else None,x if transpose else None,z,t,k,y))
                a.t=11+span-1
                a._observe_pair(fact(x,1),x)
                self.assertEqual(a.pair is None,refute)
                a.t=11+span
                self.assertIsNone(a._temporary_view())

    def test_probe_counts_only_earlier_evidence(self):
        from rival_probe221 import contact
        record=next(study.load_rows(study.files(study.HERE,True)[0]))
        for case in ('exchange','mixed'):
            table=study.confirm.schedule(record['seed'],case)
            for rule in ('open12','hide24'):
                entry=record['paths'][case][rule]
                c=contact(entry,*table,rule)
                self.assertEqual(sum(sum(v.values()) for k,v in c.items() if k.startswith('to')),
                                 sum(c['all'].values()))
                self.assertTrue(c['delivered']<=c['all'])
                self.assertTrue(sum(c['all'].values())>0)
                self.assertTrue('to48' not in c)
                rule2='hide6' if rule=='hide24' else 'swap24'
                with self.assertRaises(AssertionError):
                    contact(entry,*table,rule2)
