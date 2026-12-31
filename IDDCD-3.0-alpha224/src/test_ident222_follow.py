"""Independent audit. Replay source grants with integers, no graph imports."""
from itertools import combinations, product
import json
from pathlib import Path
from random import Random
import unittest

ROOT = Path(__file__).resolve().parent


def allowed(outcomes, sign):
    """Exact single-branch recurrence with a fresh site per observation."""
    good = bad = n = negative = 0
    scale = 1
    active = False
    for y in outcomes:
        scale *= 25
        n += 1
        # Keep both decayed totals over the denominator 25**n (decay 23/25).
        good = 23*good + y*scale
        bad = 23*bad + (1-y)*scale
        signed = 2*(53*good-47*bad)*(2*sign-1)
        denominator = good+bad+3*scale  # signed/denominator = 200*margin
        if not active:
            active = n >= 4 and signed > 11*denominator
        else:
            negative = negative+1 if signed < -3*denominator else 0
            if negative >= 2:
                good = bad = n = negative = 0
                scale = 1
                active = False
    return active


def shuffled_exports(start, field):
    count = 0
    for seed in range(start, start+24):
        rng = Random(f"export/{seed}")
        receipts = []
        for batch in range(12):
            rows = [(a, b, rng.randrange(5)) for a, b, _ in product((0, 1), (0, 1), range(4))]
            rng.shuffle(rows)
            if batch >= 10:
                receipts.extend(rows)
        for sign in (0, 1):
            ys = [a ^ b for a, b, k in receipts if (a, b)[field] == sign]
            count += allowed(ys, sign)
    return count


class IndependentGrantTests(unittest.TestCase):
    def test_all_balanced_two_batch_orders(self):
        blocks = [tuple(int(i in ones) for i in range(8)) for ones in combinations(range(8), 4)]
        self.assertEqual(len(blocks)**2, 4900)
        for sign, expected in enumerate((2178, 4447)):
            self.assertEqual(sum(allowed(a+b, sign) for a, b in product(blocks, repeat=2)),
                             expected)
            self.assertFalse(allowed([0, 1]*8, sign))
            self.assertEqual(allowed([1, 0]*8, sign), bool(sign))

    def test_export_counts_and_child_coverage(self):
        first = json.loads((ROOT/"ident222.json").read_text())["totals"]
        follow = json.loads((ROOT/"ident222_follow.json").read_text())["totals"]
        self.assertEqual(len(follow), 28)
        for field, source in enumerate(("age", "repeat")):
            initial = first[f"full/xor/{source}/stay"]
            self.assertEqual(initial["rules"], shuffled_exports(32270000, field))
            for order, expected in [("random", shuffled_exports(32270100, field)),
                                    ("same_first", 0), ("different_first", 24)]:
                prefix = f"{order}/{source}/"
                regular, no_split, no_fusion = (follow[prefix+m] for m in
                                                ("adaptive222", "nosplit222", "nofusion222"))
                for data in (regular, no_split, no_fusion):
                    self.assertEqual(data["exported"], expected)
                    self.assertEqual(data["original_correct"], 192)
                self.assertEqual(no_split["children"], 0)
                self.assertEqual(no_fusion["fusions"], 0)
                for data in (regular, no_fusion):
                    self.assertEqual(data["children"], 2*expected)
                    self.assertEqual(data["correct_child_only"], 8*expected)
                    self.assertEqual(data["wrong_child_present"], 0)
                    self.assertEqual(data["final_correct"], 192+4*expected)
                    self.assertEqual(data["derived_pivotal"], 4*expected)


if __name__ == "__main__":
    unittest.main()
