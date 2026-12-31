"""Behavioral and corruption checks on a separate development world."""
from copy import deepcopy
import json
import unittest

import audit224_sync as s
import audit224_sync_check as reader


class Coupled224(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = json.loads(s.jsonline(s.trial(s.DEV.start)))

    def test_no_effect_when_passthrough(self):
        baseline = json.loads(s.jsonline(s.trial(s.DEV.start, bare=True)))
        current = deepcopy(self.row)
        current["paths"].pop("paired")
        for path in current["paths"]["ordered"].values():
            path.pop("events")
        self.assertEqual(baseline, current)

    def test_draws_and_costs(self):
        data = reader.restore(self.row)
        for mode, group in self.row["paths"].items():
            self.assertEqual(data[mode], s.outcome(group))
            self.assertTrue(group["full"]["events"])

    def test_bad_records(self):
        for edit in ("state", "random", "gate", "time", "identity", "force", "order"):
            row = deepcopy(self.row)
            path = row["paths"]["ordered" if edit == "order" else "paired"]["full"]
            first = path["events"][0]
            if edit in ("random", "order"):
                first[2][0][3] = .12345
            if edit == "identity":
                first[2][0][1][1] ^= 1
            if edit == "force":
                first[2][0][4] = not first[2][0][4]
            if edit == "time":
                first[0] -= 1000
            if edit == "gate":
                first[1] = [.5, .123, True]
            if edit == "state":
                path["state"][1] = "wrong"
            with self.assertRaises(AssertionError):
                reader.restore(row)

    def test_canonical_identity_and_clock(self):
        c = [1, 0, [[[2, 5, 1]], [[4, 8, 0], [10, 0, 1]]]]
        self.assertEqual(reader.spell(reader.expression(c)), s.jsonline(c))
        stream = 4294967295
        keys = [s.draw(stream, 1800, c), s.draw(stream, 1801, c), s.draw(stream, 1800),
                s.draw(stream, 1800, [1, 1, c[2]]), s.draw(stream-1, 1800, c)]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(s.draw(stream, 1800, c), keys[0])
        with self.assertRaises(RuntimeError):
            s.SinglePass([]).random()

    def test_sample(self):
        seeds = [*s.DEV, *s.FORMAL]
        self.assertEqual(len(seeds), len({s.allocation(k) for k in seeds}))
        self.assertEqual(len(s.FORMAL)*(1024+4*1216), 282624)
        with self.assertRaises(AssertionError):
            s.allocation(42400001)


if __name__ == "__main__":
    unittest.main()
