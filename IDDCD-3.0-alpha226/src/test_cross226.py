"""Development-only tests. Never open the main archive or run a controller."""
from base64 import b64decode, b64encode
from copy import deepcopy
from fractions import Fraction
import json
from random import Random
from statistics import fmean, quantiles
import unittest

import cross226 as c


# S/C counts, D, L, Y from the development traces. Included so that the
# arithmetic tests also run in research packages without the .runtime folder.
SAMPLE = {
    "main": [(192,83,.179250213903149,37,37), (182,50,.1721899938745606,31,28),
             (171,70,.1741170454220299,37,37), (152,44,.17159411933579846,37,37),
             (171,70,.1741170454220299,37,37)],
    "guard": [(187,75,.13243249069113575,32,32), (145,43,.1318790481547132,23,23),
              (152,49,.1305293868393742,26,26), (124,39,.12698127358738268,16,16),
              (174,62,.12876704093364014,27,27)]}
DRAW = dict(main=98251, guard=98252, long=98253)


def matrix():
    """Rotate development records to exercise grouping. No inference on these rows."""
    data = {g:{} for g in c.GROUPS}
    for group, (_, _, _, cases, policies, _) in c.GROUPS.items():
        source = SAMPLE["guard" if group == "guard" else "main"]
        for i in range(7):
            block = data[group][i+1] = {}
            for j, name in enumerate(cases):
                if group == "long" and j != i%4:
                    continue
                arms = block[name] = {}
                for k, arm in enumerate(policies):
                    index = 0 if name == "stable" else (i + j + k*(i%3+1)) % len(source)
                    arms[arm] = dict(zip("SCDLY", source[index], strict=True))
    return data


def dev_input(name):
    path = c.HOME/".runtime"/f"dev_{name}.json"
    if not path.is_file():
        raise unittest.SkipTest(f"optional raw development case {name} missing")
    spec, raw = json.loads(path.read_bytes())
    if spec[0] != {"main":32600121, "guard":32600122}[name]:
        raise unittest.SkipTest("different development sample")
    return spec, raw


class Arithmetic(unittest.TestCase):
    def test_index_stream_and_no_carry(self):
        for n in (1, 3, 4, 48, 64, 192):
            columns = [[-7]*n, [i%3 for i in range(n)], [0]*n,
                       [(-1)**i * ((1<<87)+i) for i in range(n)], list(range(n))]
            rng = Random(98252)
            naive = [[rng.randrange(n) for _ in range(n)] for _ in range(73)]
            actual = c.sample_totals(columns, 98252, len(naive))
            for col, samples in zip(columns, actual, strict=True):
                self.assertEqual(samples, [sum(col[j] for j in draw) for draw in naive])

    def test_independent_naive_checks_all_79(self):
        data = matrix()
        n, reps = 7, 3011
        result = c.analyze(data, reps, DRAW)
        self.assertEqual([len(d) for d in result["comparisons"].values()], [7,8,6,58])
        indices = {}
        for key, number in DRAW.items():
            rng = Random(number)
            indices[key] = [[rng.randrange(n) for _ in range(n)] for _ in range(reps)]
        for family, tests in result["comparisons"].items():
            for label, row in tests.items():
                group = row["group"]
                metric = row["metric"]
                peer = row["comparator"]
                if family == "protection":
                    self.assertEqual(label.split(".")[::2], [peer, metric])
                    scene = label.split(".")[1] if group == "guard" else None
                else:
                    self.assertEqual((peer, metric), (label, "S"))
                    scene = None
                unit = {"main":1216, "guard":2576, "long":10176}[group] if metric in "SC" else 1
                changes = []
                for block in data[group].values():
                    rows = block.values() if scene is None else [block[scene]]
                    changes.append(fmean(r["adaptive226"][metric]-r[peer][metric] for r in rows)/unit)
                world = result["paired"][family][label]
                self.assertEqual(world["seed"], list(range(1,n+1)))
                self.assertEqual(changes, world["delta"])
                means = [fmean(changes[j] for j in draw) for draw in indices[group]]
                edges = quantiles(means, n=40*len(tests), method="inclusive")
                self.assertAlmostEqual(row["mean"], fmean(changes), delta=1e-13)
                for z, w in zip(row["interval"], (edges[0], edges[-1]), strict=True):
                    self.assertAlmostEqual(z, w, delta=1e-13)
                self.assertEqual(row["best_seed"], changes.index(min(changes))+1)
                self.assertEqual(row["worst_seed"], changes.index(max(changes))+1)
                self.assertEqual(row["lower"], sum(x < 0 for x in changes))
                self.assertEqual(row["equal"], changes.count(0))
                tol = dict(S=.01, C=.005, D=.005, L=25, Y=12)[metric]
                self.assertEqual(row["passed"], edges[-1] <= tol if family=="protection"
                                 else edges[-1] < 0)

    def test_exact_margin_and_gate(self):
        for family, value, expected in (("primary",0,False), ("protection",1,True),
                                         ("protection",2,False), ("primary",-1,True)):
            spec = family, "timer", "main", None, "timer", "S"
            pair = ([value]*3, 100, {"seed":[10,20,30]})
            row = c.evaluate(spec, pair, [3*value]*25)
            self.assertEqual(row["passed"], expected)
            self.assertEqual(row["over_point"], 3 if value>1 else 0)
        self.assertEqual(c.percentile_bounds([1,2,3],100,8),
                         (Fraction(161,16000),Fraction(479,16000)))
        tests = c.analyze(matrix(), 40, DRAW)["comparisons"]
        for family, rows in tests.items():
            for key, record in rows.items():
                record["passed"] = family == "protection" or key in ("adaptive225","timer","anchor")
        self.assertFalse(c.decisions(tests)["all_main"])
        self.assertTrue(c.decisions(tests)["promotion_discussion"])
        tests["longterm"]["anchor"]["passed"] = False
        self.assertFalse(c.decisions(tests)["promotion_discussion"])
        tests["longterm"]["anchor"]["passed"] = True
        tests["protection"]["timer.pulses.Y"]["passed"] = False
        self.assertFalse(c.decisions(tests)["promotion_discussion"])

    def test_detect_modified_statistics(self):
        report = dict(c.analyze(matrix(), 45, DRAW), lock="dev", archive="dev", size=c.counts())
        ex = json.loads(json.dumps(report))
        c.verify(report, ex)
        for field, value in (("mean", 1.5), ("interval", [-1.,1.]), ("passed", 1)):
            other = deepcopy(ex)
            other["comparisons"]["mechanism"]["prior226"][field] = value
            self.assertRaises(ValueError, c.verify, report, other)
        del ex["comparisons"]["protection"]["timer.stable.Y"]
        self.assertRaises(ValueError, c.verify, report, ex)


class Physical(unittest.TestCase):
    def test_dev_paths_and_tamper(self):
        for group in SAMPLE:
            spec, row = dev_input(group)
            scores = c.measure(spec, row)
            names = (c.FULL, c.OLD, "timer", "anchor", "noopen226")
            self.assertEqual([tuple(scores[m][k] for k in "SCDLY") for m in names], SAMPLE[group])
            raw = bytearray(b64decode(row["arms"][c.FULL]["actions"]))
            raw[2] ^= 16
            row["arms"][c.FULL]["actions"] = b64encode(raw).decode()
            self.assertRaises(ValueError, c.measure, spec, row)

    def test_guard_and_continuous_schedule_on_dev_ids(self):
        main, _ = dev_input("main")
        guard, _ = dev_input("guard")
        k = c.CASES.index(main[1])
        seq = c.environment(main[0], main[1], 11200)[-1]
        for j in range(5):
            block = c.environment(main[0], c.CASES[(k+j)%4], 2240)[-1]
            held = seq[j*2240:(j+1)*2240]
            self.assertEqual([r[0] for r in block], [r[0] for r in held])
            if j:
                self.assertNotEqual([r[2:] for r in block], [r[2:] for r in held])
        for name, count, span in zip(c.GUARDS, (0,2,8,8), (0,12,48,48), strict=True):
            clock = c.environment(guard[0], name, 3600)[-1]
            kinds = [q[0] for q in clock]
            self.assertEqual(sum(-1 in s for s in kinds), 20*24)
            changed = [s for s in kinds if s!=kinds[0] and -1 not in s]
            self.assertEqual(len(changed), 20*span)
            for row in changed:
                self.assertEqual(sum(x!=y for x,y in zip(row,kinds[0],strict=True)), count)


if __name__ == "__main__":
    unittest.main()
