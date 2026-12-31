"""No simulator or official sample. Tiny generated ledgers and naive percentile checks."""
from copy import deepcopy
from dataclasses import replace
from math import fsum
from random import Random
from unittest import TestCase
import json

import independent_stats221 as check


def mock_line(d, pos, case, stream):
    arms = {}
    for m, arm in enumerate(d.arms):
        h = (10+2*pos+m+case) % 21
        k = d.steps//10
        levels = [h+j for j in range(10)]
        x = (.16 + ((pos+m+2*case) % 7)/100)
        blocks = [[x,p/k,int(p>9)/k] for p in levels]
        high, cap = sum(levels), sum(t>9 for t in levels)
        fresh = arm not in check.EIGHT
        evidence = progress = None
        if fresh:
            evidence = dict(revoked=pos+2, false_revoked=1, correct=pos, wrong=1,
                            missed=2, preserved=1, sources="e"*64)
            progress = dict.fromkeys(check.EVENTS,0)
            progress.update(attentive=3, mask_steps=2, revised=pos+2, unknown=1, association=.2)
        arms[arm] = dict(D=x, S=high/d.steps, C=cap/d.steps, L=8, Y=8, D0=x, D9=x,
            blocks=blocks, S0=levels[0]/k, S9=levels[9]/k, trend=levels[9]/k-levels[0]/k,
            high=high, cap=cap, need=[x]*5, need_high=[high,0,0,0,0], windows=d.windows,
            T=2 if d.windows else None, U=x if d.windows else None, N=x if d.windows else None,
            first=3, excess=.001, moves=4, hits=2, fees=1., reads=0, paid=0, tokens=0,
            cross=0, role_offers=0, role_checks=0, peak=[0,0,0], progress=progress, evidence=evidence,
            physical="a"*64, action_digest="b"*64)
    return dict(seed=d.first+pos, case=d.scenes[case], steps=d.steps, stream=stream,
                calendar="c"*64 if d.windows else None,build=check.FROZEN,arms=arms)


def series(d):
    rng = Random("IDDCD/221/allocations/"+d.name)
    for i in range(d.count):
        stream = rng.getrandbits(64)
        for s in range(len(d.scenes)):
            yield json.dumps(mock_line(d,i,s,stream))


def simple_interval(x, scale, draws, size):
    ordered = sorted(fsum(x[i] for i in draw)/len(x) for draw in draws)
    def percentile(p):
        k = (len(ordered)-1)*p
        lo = int(k)
        return (ordered[lo]+(k-lo)*(ordered[lo+1]-ordered[lo]))/scale
    return [percentile(.025/size),percentile(1-.025/size)]


class ExactPairedStats(TestCase):
    def test_sampling_without_policy_imports(self):
        for n in (4,32,128):
            r = Random(1689)
            ref = [bytes(r.randrange(n) for _ in range(n)) for _ in range(29)]
            self.assertEqual(check.indices(n,29,1689),ref)

    def test_exact_versus_scalar_order_statistics(self):
        # Non-power-of-two denominators, ties, cancellation and neighboring byte carries.
        cols = [([0,-1,1,1], 3), ([-20,20,-2,2], 1), ([500]*4, 600),
                ([.23,-1.32,1e-18,.145], 8), ([0,0,0,0],10000),
                ([-2**44,2**44,1e-12,1.0], 2), ([0,64,255,256], 1)]
        for reps in (23,281,1201):
            ix = check.indices(4,reps,958)
            for (col,s), (actual,_) in zip(cols,check.exact_tails(cols,ix),strict=True):
                self.assertEqual(actual,simple_interval(col,s,ix,len(cols)))

    def test_all_455_comparisons_and_widths(self):
        check.check_plan()
        total = tests = families = 0
        for original in check.PLANS.values():
            d = replace(original, count=4)
            data = check.read_cohort(series(d),d)
            stats, warnings = check.analyze(d,data,"e"*64,47)
            self.assertEqual(stats["subject_actions"], d.count*len(d.arms)*len(d.scenes)*d.steps)
            self.assertFalse(warnings)
            idx = check.indices(d.count,47,d.allocation)
            for tag, result in stats["families"].items():
                families += 1
                total += result["size"]
                tests += result["tested"]
                self.assertEqual(result["tested"],0 if tag=="contrasts" else result["size"])
                for cell in result["cells"]:
                    key = tuple(cell[k] for k in ("label","model","metric"))
                    values,scale = check.vector(data,d,key)
                    self.assertEqual(cell["mean"],fsum(values)/len(values)/scale)
                    self.assertEqual(cell["interval"],simple_interval(values,scale,idx,result["size"]))
                    self.assertEqual(sum(cell[k] for k in ("lower","equal","higher")),4)
        self.assertEqual((families,total,tests),(15,455,431))

    def test_direction_and_equal_weights(self):
        d = check.PLANS["matrix"]
        # Eight arbitrary contrasts with total zero. Supplemental scenes cannot contribute.
        difference = (1,3,-1,-3,2,0,0,-2,99,99,99)
        group = {s:{"adaptive221":{"high":100+v},"local":{"high":100}}
                 for s,v in zip(d.scenes,difference,strict=True)}
        for label,wanted in [("factor",([0],80000)),("duration",([-4],40000)),
                             ("spread",([-6],20000)),("geography",([6],20000))]:
            self.assertEqual(check.vector([group],d,(label,"local","S")),wanted)

    def test_margin_equality(self):
        self.assertEqual(check.boundary("outside","confirm","S"),(0.,True))
        self.assertEqual(check.boundary("inside","passive221","D"),(0.,True))
        self.assertEqual(check.boundary("inside","fixedtime221","D"),(.005,False))
        self.assertEqual(check.boundary("long_S9","passive221","S9"),(.01,False))
        self.assertIsNone(check.flags([1,1],None,None)["passed"])
        self.assertFalse(check.flags([-1,0],0.,True)["passed"])
        self.assertTrue(check.flags([-1,.01],.01,False)["passed"])

    def test_event_denominators_and_zero_denominators(self):
        d = replace(check.PLANS["retention"],count=4)
        data = check.read_cohort(series(d),d)
        def counts():
            return check.observation_summary(data,d,["clean"],check.PRIMARY)["site_ticks"]
        self.assertEqual(counts(),dict(revoked=14,false_revoked=4,correct=6,wrong=4,
            missed=8,preserved=4,total=26,stale=18,transposed=10,false_fraction=4/14,
            transposed_error=.4,miss_fraction=8/18))
        for item in data:
            item["clean"][check.PRIMARY]["evidence"].update(dict.fromkeys(check.EVIDENCE,0))
        for field in ("false_fraction","transposed_error","miss_fraction"):
            self.assertIsNone(counts()[field])


class TamperResistance(TestCase):
    def test_duplicates_and_missing_subject(self):
        with self.assertRaisesRegex(ValueError,"duplicate key"):
            check.parse('{"x":1,"x":2}')
        d = replace(check.PLANS["retention"],count=2)
        valid = list(series(d))
        for bad in (valid[1:], valid[:-1], valid[::-1], valid+[valid[0]]):
            with self.assertRaises(ValueError):
                check.read_cohort(iter(bad),d)

    def test_seed_pairing_dimensions_and_event_partition(self):
        d = replace(check.PLANS["sustained"],count=2)
        lines = list(series(d))
        for field in ("stream","seed","build","steps","case","calendar","D","S","high",
                      "cap","S0","D9","trend","windows","need_high","evidence","progress","role_checks"):
            with self.subTest(field=field):
                line = json.loads(lines[0])
                row = line["arms"][check.PRIMARY]
                target = line if field in line else row
                if field=="evidence":
                    target[field]["false_revoked"]=9999
                elif field=="progress":
                    target[field]["unknown"]=0
                elif field=="need_high":
                    target[field].pop()
                else:
                    target[field] = "wrong" if isinstance(target[field],str) else target[field]+1
                with self.assertRaises((ValueError,TypeError)):
                    check.read_cohort(iter([json.dumps(line)]+lines[1:]),d)

    def test_altered_published_claims(self):
        d = replace(check.PLANS["sustained"],count=2)
        data = check.read_cohort(series(d),d)
        expected,_ = check.analyze(d,data,"z",11)
        check.compare(json.loads(json.dumps(expected)),expected,"intact")
        for path in (("all_gates_met",), ("description","all",check.PRIMARY,"deciles",9,0),
                     ("description","all",check.PRIMARY,"site_ticks","miss_fraction"),
                     ("families","long_D","tested"),("families","long_L","cells",1,"margin"),
                     ("families","long_S9","cells",1,"passed"),
                     ("families","long_trend","cells",1,"interval",1)):
            raw = deepcopy(expected)
            ptr = raw
            for field in path[:-1]:
                ptr = ptr[field]
            ptr[path[-1]] += 1
            with self.assertRaises(ValueError):
                check.compare(raw,expected,"tamper")
