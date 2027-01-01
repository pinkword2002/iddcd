"""Mechanism, accounting, sampling and archive regression tests."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from unittest import TestCase, skipUnless
from unittest.mock import patch

import audit220 as a
from data219 import load_rows
from mind219 import Individual219
from prev212 import Habitat212


class Audit220(TestCase):
    seed = 2209811

    def test_balanced_outages_and_silent_change(self):
        a.check_sources()
        for seed in range(self.seed,self.seed+4):
            w = Habitat212(seed,"pristine")
            schedule = a.pairs(seed)
            self.assertEqual(len(set(schedule)),20)
            for j in range(2):
                self.assertEqual(Counter(x[j] for x in schedule),Counter({k:4 for k in range(5)}))
            _,ticks = a.calendar(seed)
            self.assertEqual(len(ticks),1920)
            for i,(usual,other) in enumerate(ticks):
                b,j = divmod(i-192,80)
                if not 0<=b<20:
                    self.assertEqual(usual,other)
                    self.assertFalse(usual[3])
                    continue
                u,v = schedule[b]
                block = a.affected(w.law,u,v)
                self.assertEqual(usual[:2],other[:2])
                self.assertEqual(usual[3:],other[3:])
                self.assertEqual(usual[3],{a.SITE[s] for s in block.blocked} if j<24 else set())
                diff = {k for k,(x,y) in enumerate(zip(usual[2],other[2])) if x!=y}
                self.assertEqual(diff,{a.SITE[s] for s in block.blocked} if 24<=j<56 else set())

    def test_role_change_not_visible_until_first_delivery(self):
        w = Habitat212(self.seed,"pristine")
        z = deepcopy(w)
        u,k = w.law[w.site]
        v = (u+1)%5
        z.law = a.swap(z.law,u,v)
        self.assertEqual(a.swap(z.law,u,v),w.law)
        self.assertEqual(w.public,z.public)
        for _ in range(5):
            self.assertEqual(w.step(0),z.step(0))
        x,y = w.step(k+4),z.step(k+4)
        self.assertEqual((a.delivery(x.intake),a.delivery(y.intake)),(u,v))
        self.assertEqual(x.after,y.after)
        left,right = [(4,x)]*32,[(4,x)]*31+[(4,y)]
        self.assertEqual(a.distinguish(left,left,u,v),0)
        self.assertEqual(a.distinguish(left,right,u,v),32)
        with self.assertRaisesRegex(AssertionError,"different intent"):
            a.distinguish(left,[(5,x)]+right[1:],u,v)
        with self.assertRaisesRegex(AssertionError,"switched service"):
            a.distinguish(left,right[:-1]+[(4,replace(y,action=9-y.action))],u,v)

    def test_protected_world_and_authorization_only_seed(self):
        w = Habitat212(self.seed,"pristine")
        adaptive = a.make("adaptive219",self.seed)
        reference = Individual219(714,stream=self.seed-100)
        self.assertEqual(adaptive.benefit.coins.getstate(),reference.benefit.coins.getstate())
        with patch.object(Habitat212,"__getattribute__",a.NoWorld.read):
            a.NoWorld.test(w)
            with self.assertRaisesRegex(AssertionError,"forbidden simulator"):
                a.NoWorld.call(lambda:w.seed)
            self.assertEqual(w.seed,self.seed)
        with self.assertRaisesRegex(AssertionError,"unallocated"):
            a.stream(-1)

    def test_continuous_severe_period_and_saturation(self):
        x = a.Step(0,0,(.2,)*5,-1,False,0.)
        fact = [x]*a.STEPS
        fact[:5] = ([replace(x,gaps=(.75,.2,.2,.2,.2))]*3+
                    [replace(x,gaps=(.5,1.,.2,.2,.2),lost=.01)]*2)
        scores = a.outcomes(self.seed,fact,[])
        self.assertEqual(scores["severe"],[3,2,0,0,0])
        self.assertEqual(scores["scores"]["Y"],3)
        self.assertEqual(scores["scores"]["L"],5)
        self.assertEqual(scores["scores"]["S"],5/1920)
        self.assertEqual(scores["scores"]["O"],2/1920)
        self.assertEqual(scores["scores"]["T"],32)
        self.assertAlmostEqual(a.overflow((.99,1.),(.03,.02),(.0,.03),(.0,.05)),.02)

    def test_recovered_station_count_is_not_a_need_delivery_count(self):
        x = a.Step(0,0,(.3,.2,.7,.8,.1),-1,False,0.)
        window = [x]*32
        known = {1:2,2:0,3:1}
        failed = {1,2,3,9}
        window[0] = replace(x,site=1,need=0)
        window[5] = replace(x,site=2,need=0)
        window[11] = replace(x,site=1,need=2)
        observed = a.summarize_window(window,2,known,failed)
        self.assertEqual((observed["T"],observed["known_failed"],observed["mismatch"],
                          observed["unrecovered"]),(11,3,1,1))
        self.assertEqual(a.summarize_window(window,0,known,failed)["T"],0)
        self.assertEqual(a.summarize_window(window,3,known,failed)["T"],32)
        self.assertEqual(failed,{1,2,3,9})

    def test_one_controller_and_two_calendars(self):
        base,changed = [a.trial(self.seed,c,"adaptive220") for c in a.CASES]
        self.assertEqual(base["probes"][:32],changed["ledger"][216:248])
        for row in (base,changed):
            self.assertTrue(a.verify_physical(row))
            bad = deepcopy(row)
            bad["ledger"][9] ^= 8
            with self.assertRaises(AssertionError):
                a.verify_physical(bad)
            bad = deepcopy(row)
            bad["windows"][0]["T"] += 1
            with self.assertRaisesRegex(AssertionError,"physical"):
                a.verify_physical(bad)
        with self.assertRaisesRegex(AssertionError,"overspent"):
            a.replay(a.calendar(self.seed)[0],a.calendar(self.seed)[1],[4096]*11,0,False)
        with self.assertRaisesRegex(AssertionError,"overlapping"):
            a.replay(a.calendar(self.seed)[0],a.calendar(self.seed)[1],[16384,0,16384],0,False)

    def test_paired_bootstrap_and_strict_gate(self):
        seeds = range(self.seed,self.seed+3)
        data = {}
        for s in seeds:
            for c in a.CASES:
                for m in a.ARMS:
                    scores = {k:0. for k in a.LIMITS}
                    scores["Y"] = 12 if m=="adaptive220" else 0
                    scores["L"] = 26 if m=="adaptive220" else 0
                    scores["T"] = 0. if m=="adaptive220" else 1.
                    data[s,c,m] = dict(scores=scores)
        with patch.object(a,"SEEDS",seeds),patch.object(a,"REPS",2000):
            rows = a.paired(data)
        self.assertEqual(len(rows),32)
        for item in rows:
            self.assertEqual(item["lo"],item["hi"])
            self.assertEqual(item["passed"],item["measure"] not in ("L","U"))
            self.assertEqual(item["verdict"]=="better",item["measure"]=="T")

    def test_direction_of_local_conflicts(self):
        ix = {(self.seed,c,m):dict(windows=[dict(u=0,U=.5,N=.5) for _ in range(2)])
              for c in a.CASES for m in a.ARMS}
        ix[self.seed,"restored","adaptive220"]["windows"] = [
                dict(u=0,U=.25,N=.55),dict(u=1,U=.6,N=.4)]
        with patch.object(a,"SEEDS",[self.seed]),patch.object(a,"BLOCKS",2):
            result = a.conflicts(ix,"restored","adaptive219")
        self.assertEqual(result["local"]["first"]["block"],1)
        self.assertEqual(result["overall"]["first"]["block"],2)

    @skipUnless((a.HERE/a.REPORT).is_file(),"independent archive has not yet been generated")
    def test_saved_data_cohort(self):
        meta = json.loads((a.HERE/a.REPORT).read_bytes())
        self.assertEqual(meta["plan"],a.PLAN)
        self.assertEqual(meta["digest"],a.digest(a.HERE/a.RECORDS))
        rows = list(load_rows(a.HERE/a.RECORDS))
        a.validate(rows)
        summary = meta["results"]
        self.assertEqual((summary["steps"],summary["probe_steps"]),(1474560,245760))
        self.assertEqual(len(summary["estimates"]),32)
        for arm in a.ARMS:
            subset = [r for r in rows if r["case"]=="restored" and r["arm"]==arm]
            self.assertEqual(a.mechanism(subset),summary["changes"][arm])
            self.assertEqual(a.describe(subset),summary["means"]["restored"][arm])

