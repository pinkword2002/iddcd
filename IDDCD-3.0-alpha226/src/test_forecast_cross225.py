"""Fabricated public traces with hand-computable contrasts, independent of the simulator."""
from base64 import b64encode
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from math import exp
from struct import pack
import unittest

import forecast_cross225 as audit


def wire(n, severe=0):
    return b64encode(pack("<HBI",0,16,0)*severe+pack("<HBI",0,0,0)*(n-severe)).decode()


def opening(t,p,pre):
    n = len(p)
    original = "1"*n
    tape = [.125]*n
    ids = [24,13][:n]
    anchor = 8./232
    counts = ({"0":96,"1":0} if n==1 else {"00":96,"10":48,"01":72,"11":0})
    trials = {}
    for z,v in counts.items():
        draws = [u if c=="1" else q+u*(1-q)/q for u,q,c in zip(tape,p,z,strict=True)]
        codes = [int(z[::-1],2)]
        credits = [(anchor-v/192)/(q if c=="1" else q-1) for c,q in zip(z,p,strict=True)]
        outcome = dict(start=t+1,stop=t+192,ids=ids,base=anchor,means=v/192,
                       credit=credits,raw=list(credits),pre=deepcopy(pre),match=codes)
        trials[z] = dict(current=[t,ids,p,z,draws],short=[None]*n,final=outcome,actions=wire(192,v))
    return dict(event=[t,ids,p,original,tape],trials=trials,
                forecast=dict(origin=0,base=anchor,estimates=pre))


def toy():
    two = opening(1344,[.25,.75],[[0.,.71,-1.2,.01,.0],[0.,-.57,.82,-.05,.02]])
    one = opening(1536,[.5],[[0.,.4,-.42,.1,.01]])
    tests = [dict(at=x["event"][0],by=dict(learn=x,base=deepcopy(x))) for x in (two,one)]
    return dict(factual=wire(2240),tests=tests,routes=dict(normal=2240+1537+2+192*12))


class ForecastCross(unittest.TestCase):
    def test_targets_and_slot_order(self):
        burden = {"00":F(1,2),"10":F(1,4),"01":F(3,8),"11":F(0)}
        mass = audit.lottery([F(1,4),F(3,4)])
        self.assertEqual(mass["10"], F(1,16))
        self.assertEqual(mass["01"], F(9,16))
        self.assertEqual(audit.effect(mass,burden,0), F(11,32))
        self.assertEqual(audit.effect(mass,burden,1), F(5,32))
        self.assertEqual(audit.select([.01,.01],burden),F(5,16))

    def test_three_levels_of_weighting(self):
        tally = Counter()
        world,pair = audit.read_subject(toy(),tally)
        self.assertEqual(tally["slots"],3)
        self.assertEqual(world["mean_target"],F(3,8))
        self.assertEqual(world["mse192"],(F(11,32)**2+F(5,32)**2+2*F(1,2)**2)/4)
        self.assertEqual(pair,dict(long=F(5,16),equal=F(5,16),medium=F(3,8)))
        self.assertEqual(world["mse192"],world["mse0"])
        mse12 = ((.01-11/32)**2+(-.05-5/32)**2+2*(.1-.5)**2)/4
        self.assertAlmostEqual(float(world["mse12"]),mse12)
        self.assertEqual(world["learn"],world["base"])
        result = audit.equal_weight([world,dict(world,mean_target=F(0))])
        self.assertEqual(result["mean_target"],F(3,16))

    def test_learning_expected_cost_sign(self):
        pre = [[.01,4.,-3.,.1,.12]]
        shifted = .15+.65/(1+exp(-.72))
        case = dict(at=1400,by=dict(learn=opening(1400,[shifted],pre),
                                    base=opening(1400,[.475],pre)))
        full,pair = audit.window(case,audit.path(wire(2240),2240),Counter())
        self.assertIsNone(pair)
        self.assertAlmostEqual(float(full["learn"]-full["base"]),(.475-shifted)/2)
        self.assertLess(full["learn"],full["base"])
        self.assertEqual(full["learning"],0)

    def test_coarsening_within_identical_actions(self):
        masses = dict(zip(("0","1"),[F(1,4),F(3,4)],strict=True))
        cost = {"0":F(1,4),"1":F(1,4)}
        groups = dict.fromkeys(masses,("0","1"))
        error,raw,merged = audit.risk(masses,cost,F(3,4),0,F(1,2),groups)
        self.assertEqual(raw,{"0":-1,"1":F(1,3)})
        self.assertEqual(merged,{"0":0,"1":0})
        self.assertEqual(error,dict(mseRaw=F(1,3),mseMerged=0))

    def test_corrupt_draw_credit_and_equivalence(self):
        for change in ("wrong_bit","discount","pool","forecast","clock","denominator"):
            subject = toy()
            line = subject["tests"][0]["by"]["learn"]
            branch = line["trials"]["10"]
            end = branch["final"]
            if change=="wrong_bit":
                branch["current"][4][0] = .9
            elif change=="discount":
                end["credit"][0] *= -1
            elif change=="pool":
                end["match"] = [0,1]
            elif change=="forecast":
                end["pre"][0][0] = .1
            elif change=="clock":
                end["stop"] -= 1
            else:
                end["means"] = 48/191
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.read_subject(subject,Counter())

    def test_paired_bootstrap_and_ties(self):
        world,pair = audit.read_subject(toy(),Counter())
        result = audit.calculate({1:world},{1:pair},{},reps=60)
        self.assertEqual(len(result["forecast_family"]),4)
        self.assertEqual(len(result["behavior_family"]),3)
        self.assertEqual(result["behavior_family"]["long-medium"]["interval"],[-1/16,-1/16])
        self.assertFalse(result["behavior_family"]["long-equal"]["passed"])
        self.assertAlmostEqual(audit.quantile([-.2,0,.1],.625),.025)
        # Sorted identifiers map to values 0, 1. First four world means are
        # [1,.5,1,0] for seed 32530713 and [0,.5,0,0] for seed 32530714.
        groups = {42:dict(mse192=1,mse0=0,long=1,equal=0),
                  7:dict(mse192=0,mse0=0,long=0,equal=0)}
        a = audit.bootstrap(groups,["mse192-mse0"],32530713,4)["mse192-mse0"]
        b = audit.bootstrap(groups,["long-equal"],32530714,4)["long-equal"]
        self.assertAlmostEqual(a["interval"][0],.009375)
        self.assertAlmostEqual(b["interval"][1],.4875)
        claimed = deepcopy(result)
        for section in ("forecast_family","behavior_family"):
            for metric in claimed[section].values():
                metric.update(strict=True,margin=0.,improved=metric["passed"])
        self.assertFalse(audit.compare(result,claimed))
        claimed["behavior_family"]["long-medium"]["n"] = 2
        with self.assertRaises(ValueError):
            audit.compare(result,claimed)


if __name__=="__main__":
    unittest.main()
