"""Independent checks on the support design and retained ident222 counts."""
from hashlib import sha256
import json
from random import Random
import unittest

import ident222 as study


class IdentificationChecks(unittest.TestCase):
    def test_four_disjoint_age_ranges_and_twins(self):
        seen = set()
        for stage in study.AGES:
            rows = study.block(stage, False, Random(8))
            self.assertEqual(len(rows), 16)
            ages = {x[4] for _, x in rows}
            self.assertFalse(ages & seen)
            seen.update(ages)
            for age in ages:
                self.assertEqual({x[10] for _, x in rows if x[4] == age}, {0, 1})
            self.assertEqual(sum(30 < x[4] <= 32 for _, x in rows), 4 if stage == "probe" else 0)

    def test_diagonal_and_xor(self):
        rows = study.block("demo", True, Random(8))
        self.assertTrue(all((x[4] > 32) == x[10] for _, x in rows))
        rows = study.block("demo", False, Random(9))
        for field in range(len(rows[0][1])):
            for value in {x[field] for _, x in rows}:
                ys = [study.hidden("xor", x) for _, x in rows if x[field] == value]
                self.assertEqual(sum(ys)*2, len(ys))

    def test_sealed_material(self):
        lock = json.loads((study.ROOT / "ident222_lock.json").read_text())
        self.assertEqual(set(lock), set(study.LOCK))
        for name, digest in lock.items():
            self.assertEqual(sha256((study.ROOT/name).read_bytes()).hexdigest(), digest)

    def test_paired_counts_and_authority(self):
        data = json.loads((study.ROOT / "ident222.json").read_text())
        self.assertEqual(data["trajectories"], 1440)
        self.assertEqual(len(data["totals"]), 60)
        for name, values in data["totals"].items():
            support, target, source, shift = name.split("/")
            other_shift = "flip" if shift == "stay" else "stay"
            pair = data["totals"][f"{support}/{target}/{source}/{other_shift}"]
            for key in ("warm_correct", "warm_pivotal", "original_live", "resolved_correct"):
                self.assertEqual(values[key], pair[key])
            self.assertLessEqual(values["revoked_by80"], values["revoked_by128"])
            self.assertLessEqual(values["revoked_by128"], values["original_live"])
            self.assertLessEqual(values["original_live"], values["rules"])
            if source == "none":
                self.assertEqual(values["rules"], 0)
                self.assertEqual(values["warm_correct"], 192)
                self.assertEqual(values["final_pivotal"], 0)
            if support == "diagonal" and source == "age":
                self.assertEqual(values, data["totals"][f"{support}/{target}/repeat/{shift}"])


if __name__ == "__main__":
    unittest.main()
