"""Public examples, synthetic counterexamples and optional development paths only."""
import ast
import base64
import gzip
import io
import json
from math import fsum
from random import Random
from statistics import quantiles
from unittest import TestCase, main, skipUnless
from unittest.mock import patch

import hazard226 as learner
import hazard226_study as study


class Receipts(TestCase):
    def test_no_project_imports_and_prior(self):
        tree = ast.parse((study.HERE/"hazard226.py").read_text())
        self.assertFalse(any(isinstance(n, ast.Import) for n in ast.walk(tree)))
        self.assertEqual({"dataclasses", "collections"},
                         {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)})
        curve = learner.estimate([])
        for j, boundary in enumerate(learner.CUTPOINTS[:-1]):
            self.assertAlmostEqual(curve[boundary], 1-j/8)
        self.assertEqual(learner.chances(3, 6), ((0, .25), (1, .5)))
        self.assertAlmostEqual(learner.estimate([learner.chances(4, 8)])[8], .5)
        self.assertAlmostEqual(learner.estimate([learner.chances(144, 145)])[144], 1.25/3)
        with self.assertRaises(ValueError):
            learner.chances(1, 1)

    def test_pooled_followup_and_incomplete_observations(self):
        a = learner.Empirical()
        for row in ((0, 1), (0, 2), (0, 1), (0, 2), (0, 3), (1, 2), (1, 4)):
            a.tick(row)
        self.assertTrue(a.active[0].mixed)
        while a.t < 146:
            a.tick()
        self.assertEqual(a.closed, 0)
        a.tick()
        self.assertEqual(list(a.samples[True]), [learner.chances(0, 1)])
        self.assertEqual(a.active[0].start, 4)    # latest episode survives older maturation
        while a.t < 152:
            a.tick()
        self.assertEqual((a.closed, a.right, a.silent), (1, 1, 1))
        self.assertEqual(list(a.samples[True])[-1], learner.chances(1, 145))
        self.assertFalse(a.active)
        a.tick((0, 1))
        self.assertEqual(a.active[0].old, 3)
        self.assertFalse(a.active[0].aligned)

    def test_last_day_and_peer_weight(self):
        a = learner.Empirical()
        a.tick((2, 1))
        a.tick((2, 0))
        for _ in range(143):
            a.tick()
        a.tick((2, 1))
        a.tick()
        self.assertEqual(list(a.samples[True]), [learner.chances(0, 144)])
        b = learner.Empirical()
        for e in ((0, 1), (1, 2), (2, 1), (0, 2), (1, 1), (2, 2), (1, 2), (2, 1)):
            b.tick(e)
        self.assertAlmostEqual(b.predict(0, (1,))[0], learner.estimate([])[5]/2)
        b.tick((0, 2))  # later local evidence supersedes all earlier peer evidence
        curve = learner.estimate([])
        self.assertAlmostEqual(b.predict(0, (1,))[0], curve[6]/curve[5])

    def test_prefix_and_alignment(self):
        prefix = [None]*(study.CUT-1)+[(3, 4), (3, 2)]+[None]*8
        frozen, _, _ = study.forecast(iter(prefix))
        future, _, _ = study.forecast(iter(prefix+[(3, 4), (3, 2)]+[None]*200))
        self.assertEqual(len(frozen), 2)
        for k, f in frozen.items():
            self.assertEqual(future[k], f)
        alarm = b"".join(study.ALARM.pack(f.at, f.start, f.last, f.site, f.old, f.changed,
                                          int(f.familiar), int(f.mixed), 0, 0, f.age,
                                          *([.4]*15)) for f in frozen.values())
        self.assertEqual(set(study.align(frozen, base64.b64encode(alarm))), set(frozen))
        for bad in (alarm+alarm, alarm[:study.ALARM.size], bytes([0, 0])+alarm[2:]):
            with self.assertRaises(ValueError):
                study.align(frozen, base64.b64encode(bad))


class Endpoints(TestCase):
    def test_common_first_return_not_independent_per_horizon(self):
        pts = [(2, .1, .7), (4, .9, .1), (6, .3, .5), (4, .2, .8)]
        seen, excluded = study.observed([(1, 2), (4, 2), (6, 3), (9, 0), (13, 2)], 1, 0)
        self.assertEqual((seen, excluded), (8, {3, 5}))
        def loss(t):
            return fsum((p-(v<t))**2-(q-(v<t))**2 for v, p, q in pts)
        vals = [loss(t) for t in range(1, 9) if t not in {3, 5}]
        lo, hi = study.limits(pts, seen, excluded)
        self.assertAlmostEqual(lo, min(vals))
        self.assertAlmostEqual(hi, max(vals))
        self.assertEqual(study.observed([(5, 2), (146, 0)], 1, 0), (145, {4}))
        self.assertEqual(study.limits([(144, 1., 0.)], 145, {144}), (-1., 1.))

    def test_recurrence_at_wrong_anchor(self):
        b = study.CUT+1
        timeline = [None]*study.CUT+[(0, 1)]+[None]*5+[(0, 1)]+[None]*13+[(0, 0)]
        timeline[study.CUT-1] = (0, 0)
        frozen, visits, _ = study.forecast(timeline)
        other = {k:(.4,)*5 for k in frozen}
        def score(hidden):
            path = [int(i < 20 and not (hidden and 3 <= i <= 4)) for i in range(145)]
            ticks = [None]*(b-1)+[(None, None, (x,)) for x in path]
            return study.evaluate(frozen, other, visits, ticks, (1,), [("relapse",)])
        counts, groups, detail = score(True)
        self.assertEqual((counts["at_home"], counts["off_anchor"], counts["violations"]), (1, 1, 1))
        self.assertEqual(detail["later"]["hidden_then_changed"], 1)
        self.assertEqual(detail["later"]["lower_broken"], 1)
        self.assertGreater(detail["start"]["anchor_flips"], 0)
        self.assertGreater(detail["start"]["state_flips"], 0)
        plain, pair, _ = score(False)
        self.assertEqual(plain["violations"], 0)
        self.assertEqual(groups["later"]["bounds"], pair["later"]["bounds"])
        self.assertNotEqual(groups["later"]["delta"], pair["later"]["delta"])

    def test_world_pairing_exclusion_and_two_comparisons(self):
        values = [.3, .1, .2]
        rows = [dict(seed=i, groups={"start":dict(n=1+i*90, delta=d, learned=d, empirical=0.,
                                                    bounds=[-1., 1.])}) for i, d in enumerate(values)]
        rows.append(dict(seed=3, groups={}))
        x = study.infer(rows, "start", 512)
        self.assertAlmostEqual(x["mean"], .2)
        self.assertEqual((x["worlds"], x["excluded"], x["family"], x["favored"]),
                         (3, [3], 2, "empirical"))
        rng = Random(32639992)
        sample = [fsum(rng.choice(values) for _ in values)/3 for _ in range(512)]
        cuts = quantiles(sample, n=80, method="inclusive")
        self.assertAlmostEqual(x["interval"][0], cuts[0])
        self.assertAlmostEqual(x["interval"][1], cuts[-1])

    def test_contract_and_missing_rows(self):
        spec = [32600200, "SS", 32600207]
        record = dict(spec=spec, seal=study.PRIOR_LOCK, result={"value": 1})
        raw = gzip.compress((json.dumps(record)+"\n").encode())
        self.assertEqual(list(study.formal(io.BytesIO(raw), [spec])), [(spec, {"value": 1})])
        with self.assertRaises(ValueError):
            list(study.formal(io.BytesIO(raw), [spec, spec]))
        with self.assertRaises(ValueError):
            list(study.formal(io.BytesIO(raw), [[1, "SS", 99]]))
        keys = ("starts", "queries", "physical", "confirmed", "missed", "unobserved", "late", "violations")
        result = dict(archive="mock", worlds=1, counts=dict.fromkeys(keys, 1),
                      forecast={g:dict(worlds=1, learned=.2) for g in study.GROUPS})
        primary = dict(result, lock=study.PRIOR_LOCK,
                       forecast={g:dict(n=1, mean={"learned": .2}) for g in study.GROUPS})
        study.compare(result, primary)
        primary["forecast"]["later"]["mean"]["learned"] += .01
        with self.assertRaises(ValueError):
            study.compare(result, primary)

    @skipUnless(all((study.HERE/".runtime"/f"life{s}.json").is_file()
                    for s in range(32600200, 32600204)), "development files absent")
    def test_development_only(self):
        sweep = study.limits
        def brute(points, seen, forbidden):
            values = [fsum((p-(v<t))**2-(q-(v<t))**2 for v, p, q in points)
                      for t in range(1, seen+1) if t not in forbidden]
            lo, hi = sweep(points, seen, forbidden)
            self.assertAlmostEqual(lo, min(values), places=12)
            self.assertAlmostEqual(hi, max(values), places=12)
            return lo, hi
        with patch.object(study, "limits", brute):
            r = study.summarize(study.development(), dev=True)
        self.assertEqual(r["counts"]["queries"], 2150)
        self.assertEqual(r["counts"]["violations"], 30)
        self.assertEqual(r["counts"]["starts"], 571)
        for g, v in zip(study.GROUPS, (.04098929868808088, .031654102919501166), strict=True):
            self.assertNotIn("interval", r["forecast"][g])
            self.assertAlmostEqual(r["forecast"][g]["mean"], v)
        self.assertEqual(r["rows"][0]["issued"],
                         "506f4540d0098b54df8cef08babc9c2fc942e9c8d0c3d893b2efa03071360e9a")


if __name__ == "__main__":
    main()
