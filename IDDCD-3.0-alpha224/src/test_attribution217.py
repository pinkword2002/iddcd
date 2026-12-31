"""Independent tests of the hidden schedules, twin protocol and scoring rules."""
from copy import deepcopy
from itertools import combinations
from unittest import TestCase
import attribution217 as study
from prev212 import SITES212


class Flat:
    def __init__(self):
        self.n = 0

    def observe(self, t, station, failed):
        if type(t) is not int or t != self.n + 1 or type(failed) is not bool or station not in SITES212:
            raise AssertionError("unexpected input")
        self.n = t

    def report(self, t, station):
        if self.n != t or station not in SITES212:
            raise AssertionError("wrong report index")
        return {"label":"unknown", "p_global":.5}


class StatefulReport(Flat):
    def __init__(self):
        super().__init__()
        self.q = 0

    def report(self, t, station):
        self.q += 1
        return {"label":"unknown", "p_global":self.q/100}


class Attribution217(TestCase):
    def test_same_prefix_and_fixed_distinctness(self):
        self.assertEqual(SITES212, study.SITES)
        for seed in study.SEEDS:
            order, other = study.layout(seed)
            self.assertCountEqual(order,range(20))
            self.assertCountEqual(other,order[1:])
            for arm,k in zip(study.ARMS, (0,1,4), strict=True):
                early = study.sequence(order,other,arm)
                self.assertEqual([v for _,v in early], [False]*8+[True]+[False]*4)
                for m in study.SIZES:
                    s = study.sequence(order,other,arm,m,"local")
                    g = study.sequence(order,other,arm,m,"global")
                    self.assertEqual(s[:9], g[:9])
                    self.assertEqual(g[:9], early[:9])
                    self.assertEqual([j for j,_ in s],[j for j,_ in g])
                    self.assertEqual(len({j for j,_ in s[9:13]}-{order[0]}),k)
                    self.assertEqual([j for j,_ in s[13:17]], order[5:9])
                    self.assertTrue(all(v for _,v in g[9:13]+s[13:17]))
                    self.assertTrue(all(not v for _,v in s[17:]+g[17:]))
                    self.assertEqual(len(s), 21)
                    if m == 1 and arm != "same":
                        self.assertTrue(all(not v for _,v in s[9:13]))
                    if arm == "same":
                        self.assertEqual(s[:13],g[:13])

    def test_all_same_and_forbidden_leak(self):
        r = study.trial(Flat, study.SEEDS[0])
        self.assertTrue(all(v==0 for v in study.interventions(r).values()))
        self.assertEqual(study.describe([r],study.SIZES,"different")["repair"]["prior_now_wrong"],0)
        d = deepcopy(r)
        d["long"]["10"]["different"]["global"][0][1] = .65
        with self.assertRaises(AssertionError):
            study.check_trial(d)
        with self.assertRaises(AssertionError):
            study.replay(StatefulReport, study.sequence(*study.layout(25),"repeat"))
        with self.assertRaises(AssertionError):
            study.summarize([r])
        with self.assertRaises(AssertionError):
            study.loss(["clear",.5],"clear")

    def test_identifiability_bound_by_enumeration(self):
        order, other = study.layout(2177199)
        row = [{"order":order,"other":other}]
        for m in study.SIZES:
            for k in (0,1,4):
                subsets = list(combinations(order[1:],k))
                n = sum(set(option)<=set(other[:m-1]) for option in subsets)
                q = n/len(subsets)
                ctl = study.alias(m,"different",k,row)
                self.assertEqual(ctl["theoretical_overlap"], q)
                p = ctl["posterior_all_failed"]
                self.assertAlmostEqual(.5*((1-p)**2+q*p*p),ctl["expected_min_mse"])
                for trial in (0,.25,.5,.75,1.):
                    self.assertGreaterEqual(.5*((1-trial)**2+q*trial*trial)+1e-14,
                                            ctl["expected_min_mse"])
        self.assertEqual(study.alias(10,"same",4,row)["posterior_all_failed"],.5)
        self.assertEqual(study.alias(1,"different",1,row)["expected_min_mse"],0.)

    def test_credit_for_correction_and_abstention(self):
        item = study.trial(Flat,2177199)
        for m in study.SIZES:
            for first in study.DIRECTIONS:
                block = item["long"][str(m)]["different"][first]
                second = study.OPPOSITE[first]
                block[1] = block[4] = [first,float(first=="global")]
                block[6] = [second,float(second=="global")]
                if first == "local":
                    block[8] = [second,float(second=="global")]
        ds = study.interventions(item)
        self.assertEqual([ds[name] for name in study.KEYS[:3]], [-.25]*3)
        self.assertAlmostEqual(ds[study.KEYS[3]],-.875)
        repair = study.describe([item],study.SIZES,"different")["repair"]
        self.assertEqual(repair["prior_now_wrong"],6)
        self.assertEqual(repair["first_correction"], {"2":6})
        self.assertEqual(repair["still_correct_at_four"],3)
        data = [(["local",.2],"global"),(["global",.8],"local"),
                (["clear",.5],"local"),(["unknown",.5],"global")]
        score = study.score(data)
        self.assertEqual([score[k] for k in ("correct","opposite","clear","unknown")], [0,2,1,1])
        self.assertEqual(score["strong_error"],2)

    def test_resample_whole_seed(self):
        target = [0., -.1, .1, -.2]
        rel = study.adjusted([dict(zip(study.KEYS,target,strict=True))]*3)
        for key,value in zip(study.KEYS,target,strict=True):
            self.assertAlmostEqual(rel[key]["interval"][0],value)
            self.assertAlmostEqual(rel[key]["interval"][1],value)
            self.assertEqual(rel[key]["support"],value<0)
