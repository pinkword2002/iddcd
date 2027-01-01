"""Deterministic unit cases for the follow-up audit. No original trajectories needed."""
from copy import deepcopy
from unittest import TestCase, main

import factor_path225 as diag


def package():
    return dict(first=dict(credit=[.125], synergy=None, support_set=[0], action=[0]),
                input="opening", learning="projection")


class Weights(TestCase):
    def test_rejected_not_zero(self):
        lottery = dict(p=[.25], z=[False])
        first = dict(mean=.25, anchor=.625, mass=.75, credit=[-.5],
                     synergy=None, action=[0], support_set=[0])
        diag.check_credit(first,lottery,[.25]*12,True)
        pooled = dict(first,mass=1.,credit=[0.],support_set=[0,1])
        diag.check_credit(pooled,lottery,[.25]*12,False)
        with self.assertRaises(AssertionError):
            diag.check_credit(pooled,lottery,[.25]*12,True)
        for wrong in (dict(credit=[.5]),dict(mass=.5),dict(mean=.15),dict(support_set=[1])):
            with self.assertRaises(AssertionError):
                diag.check_credit(dict(first,**wrong),lottery,[.25]*12,True)

    def test_two_permissions(self):
        lottery = dict(p=[.25,.5], z=[True,False])
        first = dict(mean=.375,anchor=.625,mass=.125,credit=[1.,-.5],
                     synergy=-2.,action=[1,None],support_set=[1])
        diag.check_credit(first,lottery,[.375]*48,True)
        with self.assertRaises(AssertionError):
            diag.check_credit(dict(first,synergy=2.),lottery,[.375]*48,True)
        pooled = dict(first,mass=.25,credit=[1.,0.],synergy=0.,support_set=[1,3])
        diag.check_credit(pooled,lottery,[.375]*48,False)


class Comparison(TestCase):
    def setUp(self):
        self.x = [(0,0,0)]*192
        self.y = self.x.copy()
        self.y[12] = (1,16,0)
        self.a = package()
        self.b = deepcopy(self.a)

    def read(self):
        return diag.edge_count(self.a,self.b,self.x,self.y)

    def test_last_first_step_and_first_late_step(self):
        c = self.read()
        self.assertEqual(c["same_learning_different_later_command"],1)
        self.assertEqual(c["signed_S_steps"],-1)
        self.y[11] = (1,0,0)
        self.assertFalse(self.read()["same_package_different_later_command"])

    def test_execution_changed_without_action(self):
        self.y[11] = (8,0,0)
        c = self.read()
        self.assertTrue(c["common_mask"] and c["common_action"])
        self.assertFalse(c["same_package"])

    def test_action_and_numeric_change_distinguished(self):
        self.b["first"]["action"] = [None]
        c = self.read()
        self.assertTrue(c["same_package_different_labels"])
        self.assertFalse(c["same_package_different_numeric"])
        self.assertFalse(c["same_package_and_learning"])
        self.b["first"].update(action=[0],credit=[.0])
        c = self.read()
        self.assertTrue(c["same_package_different_numeric"])
        self.assertFalse(c["same_package_different_labels"])

    def test_projection_mismatch(self):
        self.b["learning"] = "other"
        c = self.read()
        self.assertTrue(c["same_package_different_later_command"])
        self.assertFalse(c["same_learning_different_later_command"])

    def test_target_requires_matched_execution(self):
        arms = dict(H0=self.x,H1=self.y,R0=self.y,R1=self.x)
        self.assertEqual(tuple(diag.targets(arms)),diag.VOTE)
        self.y[11] = (0,0,1)
        self.assertEqual(tuple(diag.targets(arms)),())


if __name__=="__main__":
    main()
