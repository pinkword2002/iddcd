"""Regression checks for the independent four-arm study."""
from copy import deepcopy
from dataclasses import replace
import json
from random import Random
from unittest import TestCase, skipUnless
from unittest.mock import patch

import attribution220 as x


class Attribution220(TestCase):
    dev = 2207803

    def test_freeze_and_disjoint_seeds(self):
        meta = x.check_lock()
        self.assertEqual(meta["seeds"],list(range(2207000,2207064)))
        self.assertEqual((meta["bootstrap"],meta["draw"],meta["steps"]),(50_000,2207999,1920))
        self.assertFalse(set(x.SEEDS).intersection(x.audit.SEEDS))
        self.assertEqual(x.coin_stream(x.SEEDS[0]).getstate(),
                         Random("IDDCD217/benefit/2207300").getstate())
        self.assertEqual(x.coin_stream(self.dev).getstate(),x.Watch("oldmap220",self.dev).draw.getstate())
        with self.assertRaisesRegex(AssertionError,"outside"):
            x.coin_stream(x.audit.SEEDS[0])
        with patch.object(x,"PLAN","0"*64):
            with self.assertRaisesRegex(AssertionError,"plan or build"):
                x.check_lock()

    def test_boundary_deliveries_and_failure_censoring(self):
        frames = [x.audit.Step(0,0,(.25,)*5,-1,False,0.)]*1920
        first,second,third = [u for u,v in x.audit.pairs(self.dev)[:3]]
        # Count positions 0 and 31, exclude the two adjacent ticks for block 3.
        for i,u in ((216,first),(327,second),(375,third),(408,third)):
            frames[i] = replace(frames[i],need=u)
        q = [.25]*5
        q[first] = .75
        frames[216] = replace(frames[216],gaps=tuple(q))
        result = x.direct_scores(frames,self.dev)
        self.assertEqual(result["T"],(0+31+18*32)/20)
        self.assertEqual(result["S"],1/1920)
        self.assertEqual(result["U"],.25+.5/640)
        self.assertEqual(result["N"],.25)
        self.assertEqual(result["D"],.25+.5/9600)
        other = x.audit.outcomes(self.dev,frames,[])["scores"]
        for k in x.KEYS:
            self.assertAlmostEqual(result[k],other[k],places=12)

    def test_two_families_use_distinct_order_statistics(self):
        draws = [bytes([0])*3]*3 + [bytes([1])*3]*1994 + [bytes([2])*3]*3
        for tests,span in ((15,0.),(30,1.)):
            result = x.distribution([-1.,0.,1.],draws,tests)
            self.assertEqual((result["lo"],result["hi"]),(-span,span))
            self.assertEqual((result["lower"],result["higher"],result["equal"]),(1,1,1))
        with self.assertRaisesRegex(AssertionError,"too few"):
            x.distribution([0.,0.,0.],draws[:100],30)

    def test_margin_is_not_significance(self):
        draws = [b"\0"]*2000
        for k,value in x.MARGINS.items():
            q = x.distribution([value],draws,30,value)
            self.assertEqual(q["passed"],k in ("D","S","N"))
            self.assertEqual(q["sign"],"loss" if value>0 else "open")
            self.assertFalse(x.distribution([value+.0001],draws,30,value)["passed"])
            self.assertTrue(x.distribution([value-.0001],draws,30,value)["passed"])

    def test_loss_of_an_advantage_differs_from_absolute_harm(self):
        seeds = range(self.dev,self.dev+6)
        raw = {}
        for i,s in enumerate(seeds):
            for c in x.CASES:
                for m in x.ARMS:
                    change = 0
                    if m=="unprotected220":
                        change = (i+2) if c=="restored" else 1
                    if m=="oldreturn220":
                        change = 0 if c=="restored" else i+1
                    raw[s,c,m] = {k:16.+change if k=="T" else .5+change/32. for k in x.KEYS}
        lookup = {k:dict(scores=v) for k,v in raw.items()}
        with (patch.object(x,"SEEDS",seeds),patch.object(x,"REPS",2000),
              patch.object(x,"validate",return_value=lookup),
              patch.object(x.audit,"describe",return_value={})):
            out = x.summarize(list(lookup.values()))
            self.assertEqual(out["signs"],dict(loss=5,gain=5,open=5))
            self.assertEqual(out["interaction"]["unprotected220"]["T"]["mean"],3.5)
            self.assertEqual(out["interaction"]["oldreturn220"]["T"]["mean"],-3.5)
            self.assertEqual(out["contrasts"]["swapped"]["unprotected220"]["T"]["mean"],-1.)
            self.assertEqual(x.reweight(out,raw),0.)
            out["interaction"]["oldreturn220"]["N"]["lo"] -= .01
            with self.assertRaisesRegex(AssertionError,"intervals disagree"):
                x.reweight(out,raw)

    def test_development_world_and_negative_control(self):
        with patch.object(x,"SEEDS",range(self.dev,self.dev+1)),patch.object(x,"REPS",2000):
            rows = list(x.run())
            summary = x.summarize(rows)
            self.assertLess(x.verify_ledger(rows,summary),1.e-11)
            self.assertEqual((summary["worlds"],summary["actions"]),(8,15360))
            with self.assertRaisesRegex(AssertionError,"missing"):
                x.validate(rows[:-1])
            wrong = deepcopy(rows)
            wrong[3]["ledger"][510] ^= 8
            with self.assertRaisesRegex(AssertionError,"negative control"):
                x.validate(wrong)
            wrong = deepcopy(rows)
            wrong[1]["ledger"][13] ^= 8
            with self.assertRaisesRegex(AssertionError,"pre-intervention"):
                x.validate(wrong)
            with self.assertRaises(AssertionError):
                x.reconstruct(wrong[1],x.audit.calendar(self.dev))

    @skipUnless((x.HERE/x.REPORT).is_file() and (x.HERE/x.RAW).is_file(),
                "full supplemental archive required")
    def test_archive_shape_and_pairing(self):
        record = json.loads((x.HERE/x.REPORT).read_bytes())
        self.assertEqual(record["config"],x.check_lock())
        self.assertEqual(record["digest"],x.digest(x.HERE/x.RAW))
        rows = list(x.load_rows(x.HERE/x.RAW))
        x.validate(rows)
        result = record["results"]
        self.assertEqual((result["worlds"],result["actions"],result["negative_control"]),
                         (512,983040,128))
        self.assertEqual(sum(result["signs"].values()),15)
        self.assertEqual(sum(len(g) for z in result["contrasts"].values() for g in z.values()),30)
        for stat in result["interaction"]["oldmap220"].values():
            self.assertEqual((stat["lo"],stat["mean"],stat["hi"],stat["equal"]),(0.,0.,0.,64))

