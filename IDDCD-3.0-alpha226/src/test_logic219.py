"""Independent counterfactual and ledger checks, no main-study seeds used in tests."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import logic219 as L
from scope217 import Scope217

A,B,C = L.SITES212[:3]


class IdentificationTests(unittest.TestCase):
    def test_observational_equivalence(self):
        x = L.example()
        self.assertEqual(x['value'],['1/5','0'])
        self.assertEqual(x['expected_loss']['natural'],'3/10')
        self.assertEqual(x['expected_loss']['hidden_gap_policy'],'3/10')
        self.assertEqual(x['expected_loss']['hidden_receipt_policy'],'1/2')

    def test_raw_ledger_is_kept_and_only_one_label_omitted(self):
        old = Scope217()
        old.observe(2,A,True)
        direct = deepcopy(old)
        hidden = L.WithoutVote(old,3,A)
        self.assertEqual(direct.observe(3,A,True),hidden.observe(3,A,True))
        self.assertIsNone(hidden.hidden)
        self.assertEqual(direct.observe(4,B,False)['label'],'local')
        self.assertEqual(hidden.observe(4,B,False)['label'],'unknown')
        self.assertEqual(hidden.events,direct.events)
        self.assertEqual(hidden.hidden,4)
        self.assertEqual(list(old.events),[(2,A,True)])
        direct.observe(5,C,True)
        hidden.observe(5,C,True)
        self.assertEqual(hidden.hidden,4)
        self.assertEqual(hidden.events,direct.events)
        self.assertEqual(hidden.report(5,C)['observed'],2)
        self.assertEqual(direct.report(5,C)['observed'],3)
        self.assertEqual(hidden.report(22,C),direct.report(22,C))

    def test_inclusive_sixth_and_excluded_seventh(self):
        old = Scope217()
        old.observe(1,A,True)
        sixth = L.WithoutVote(old,2,A)
        late = L.WithoutVote(old,2,A)
        sixth.observe(7,B,True)
        late.observe(8,B,True)
        self.assertEqual(sixth.hidden,7)
        self.assertIsNone(late.hidden)
        self.assertEqual(late.report(8,B)['observed'],2)
        self.assertEqual(sixth.report(7,B)['observed'],1)

    def test_revisit_supersedes_hidden_entry(self):
        direct = Scope217()
        direct.observe(1,A,True)
        hidden = L.WithoutVote(direct,2,A)
        direct.observe(2,B,True)
        hidden.observe(2,B,True)
        self.assertNotEqual(hidden.report(2,B),direct.report(2,B))
        self.assertEqual(hidden.observe(4,B,False),direct.observe(4,B,False))

    def test_cohorts(self):
        j,k = L.design(218),L.design(219)
        self.assertEqual((len(j),len(k),L.MULTIPLE),(320,320,24))
        self.assertEqual(len({x[1] for x in j+k}),128)
        self.assertEqual(len({x[3] for x in j+k}),640)
        self.assertEqual(j,L.design(218))

    def test_zero_exposure_is_not_a_null_effect(self):
        raw = [dict(n=2, known=0, **{k:0 for k in L.FAMILY}) for _ in range(4)]
        with patch.object(L,'REPS',100):
            b = L.bootstrap(raw,218)
        self.assertIsNone(b['accA']['mean'])
        self.assertIsNone(b['accA']['interval'])
        self.assertEqual(b['IA12']['interval'],[0.,0.])
        self.assertEqual(b['IA12']['verdict'],'uncertain')


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps = 112
        cls.base = L.world((218,2196401,'patch',32980),cls.steps)
        if not cls.base['pairs']:
            raise AssertionError('development fixture has no six-way contrast')

    def test_six_paths(self):
        for q in self.base['pairs']:
            b = q['branches']
            self.assertEqual(set(b),set(L.ARMS))
            self.assertEqual(L.prefix(b['S+'],6),L.prefix(b['Q+'],6))
            self.assertEqual(L.prefix(b['S-'],6),L.prefix(b['Q-'],6))
            for arm in L.VIEWS:
                self.assertEqual(L.first(b[arm+'+']),L.first(b[arm+'-']))
            for h in L.TIMES:
                x = L.effects(q,h)
                self.assertAlmostEqual(x['total'],x['extra']+x['slot']+x['other'])
                self.assertAlmostEqual(x['total'],x['usable']+x['expense']+x['ceiling'])
                self.assertAlmostEqual(x['extra'],x['IA']-x['IS'])

    def tamper(self,change):
        row = deepcopy(self.base)
        change(row)
        with self.assertRaises((ValueError,AssertionError)):
            L.validate(row,self.steps)

    def test_missing_case_rejected(self):
        self.tamper(lambda row:row['pairs'].pop())

    def test_diagnosis_corruption_rejected(self):
        def change(row):
            x = row['pairs'][0]['branches']['A-']
            x['labels'] = 'x'+x['labels'][1:]
        self.tamper(change)

    def test_unearned_benefit_rejected(self):
        def change(row):
            row['pairs'][0]['branches']['S-']['12']['D'] += .01
        self.tamper(change)

    def test_masked_fee_tampering_rejected(self):
        def change(row):
            z = row['pairs'][0]['branches']['A-']['tok']
            z[0] += 1
        self.tamper(change)

    def test_calendar_corruption_rejected(self):
        def change(row):
            row['pairs'][0]['truth'] = 'x'
        self.tamper(change)


if __name__=='__main__':
    unittest.main()
