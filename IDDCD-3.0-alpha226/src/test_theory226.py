"""Independent checks of Alpha 226's finite constructions and the original timer."""
from fractions import Fraction as Q
from itertools import product
import json
import unittest

import theory226 as t


class Duration(unittest.TestCase):
    def test_censored_cdf(self):
        intervals = [(4, 6), (1, 2), (3, None)]
        for h in range(12):
            feasible = [Q(sum(d <= h for d in durations), 3)
                        for durations in product(range(4, 7), (1, 2), range(3, 13))]
            self.assertEqual(t.cdf_bounds(intervals, h), (min(feasible), max(feasible)))
        with self.assertRaises(ValueError):
            t.cdf_bounds([(4, 3)], 4)

    def test_sharp_supports(self):
        result = t.supports()
        # Under one pulse, onset is 1 or 2, end is 6, 7 or 8.
        # For an unconstrained station: no change or one of 9+...+1 intervals.
        singles = 1 + sum(range(1, 10))
        for repeat, separate in product((False, True), repeat=2):
            name = ("repeat" if repeat else "single") + ("_separate" if separate else "_joint")
            row = result[name]
            expected = 2**6 if repeat else 2*3
            if separate:
                expected *= 2**9 if repeat else singles
            self.assertEqual(row["paths"], expected)
            self.assertEqual(row["width"], list(range(1 if repeat else 4, 8)))
            self.assertEqual(row["remaining"], [1, 2, 4, 5, 6] if repeat else [4, 5, 6])
            self.assertEqual(row["x_valid_9"], [0, 1] if repeat else [1])
            for key in ("y_valid_9", "both_returned_8_9"):
                self.assertEqual(row[key], [0, 1] if separate or repeat else [1])

    def test_interventions(self):
        self.assertEqual(len(set(t.POLICIES.values())), 6)
        for name, (first, trigger) in t.POLICIES.items():
            left, d = t.trace("same", name)
            right, e = t.trace("reactive", name)
            passive, f = t.trace("opposite", name)
            self.assertEqual(sum(left.values()), 2)
            self.assertEqual(left, right)
            self.assertEqual(d, Q(5, 2))
            self.assertEqual(e, Q(3, 2) + first)
            self.assertEqual(f, Q(3, 2))
            self.assertEqual(left != passive, first and bool(trigger))
        self.assertEqual(t.trace("opposite", "both")[0], {(0, 1): 1, (1, 0): 1})
        self.assertEqual(t.trace("same", "both")[0], {(0, 0): 1, (1, 1): 1})


class Release(unittest.TestCase):
    def test_complete_all_silent_cells(self):
        for old in range(9):
            for changed in range(9-old):
                row = t.release(Q(old, 8), Q(changed, 8))
                gains = []
                for hidden in product((0, 1), repeat=8-old-changed):
                    valid = old + sum(hidden)
                    gains.append(Q(2*valid-3*(8-valid), 8))
                self.assertEqual(row["gain"], [min(gains), max(gains)])
                def regret(r):
                    return max(max(g, 0)-r*g for g in gains)
                self.assertEqual(regret(row["minimax_open"]), row["regret"])
                self.assertLessEqual(row["regret"], min(regret(Q(i, 20)) for i in range(21)))
        self.assertEqual(t.release(Q(1, 2), Q(1, 4))["regret"], Q(3, 10))
        self.assertIsNone(t.release(0, 0)["complete_only"])
        with self.assertRaises(TypeError):
            t.release(0.5, 0)
        with self.assertRaises(ValueError):
            t.release(1, 1)


def oracle(rule, age, confirmation):
    """One fresh ledger per query. No private world state or simulator calls."""
    from rival222 import Teacher222
    teacher = Teacher222()
    if rule is not None:
        teacher.span, teacher.tail = rule
    book = {}
    events = [(1, "y", 0), (2, "z", 0), (3, "x", 0), (4, "x", 1)]
    if confirmation is not None and confirmation <= age:
        events.append((4+confirmation, "z", 0))
    for tick, site, role in events:
        old = book[site][0] if site in book else None
        book[site] = role, None, tick-1, None
        teacher.observe(tick, site, old, role)
    return "y" in teacher.mask(4+age, book)


class Transfer(unittest.TestCase):
    def test_all_512_black_boxes(self):
        words = set()
        for rule in product(range(16, 48), range(16)):
            learned, queries = t.identify(lambda a, c: oracle(rule, a, c))
            self.assertEqual(learned, rule)
            self.assertEqual(len(queries), 9)
            words.add(tuple(q[2] for q in queries))
        self.assertEqual(len(words), 512)

    def test_original_timing_and_unseen_confirmations(self):
        learned, queries = t.identify(lambda a, c: oracle(None, a, c))
        self.assertEqual(learned, (24, 6))
        self.assertEqual(queries, t.adaptation()["queries"][0])
        for age, c in product(range(49), (None, 1, 2, 9, 18, 23, 24, 30)):
            self.assertEqual(t.hold(learned, age, c), oracle(None, age, c))

    def test_revision_and_no_teacher_control(self):
        row = t.adaptation()
        self.assertEqual(row["hold_age24_confirm18"], [False, True])
        check = row["hold_age26_confirm20"]
        self.assertEqual(check["before"], [False, False])
        self.assertEqual(check["after"], [False, True])
        for stage, key in (("before", "decoded"), ("after", "late_revised")):
            self.assertEqual(check[stage], [oracle(r, 26, 20) for r in row[key]])
        self.assertTrue(all(q[0] not in (18, 26, 32) for query in row["queries"] for q in query))
        for name, cuts in row["deadlines"].items():
            for x, y in product(range(9, 16), range(30, 37)):
                score = 0
                for age in (18, 26):
                    for i, deadline in enumerate((x, y)):
                        if (age >= cuts[i]) != (age >= deadline):
                            score += 2 if age >= deadline else 3
                self.assertEqual(row["losses"][name], [score])
        self.assertEqual(row["losses"], dict(local_only=[0], revised=[0], teacher=[5]))
        self.assertEqual(row["revised_vs_local_late_age32"], [-3, 2])
        with self.assertRaises(ValueError):
            t.revise(24, 20, 19)
        json.loads(t.serialized(), parse_float=lambda s: self.fail("unexpected float " + s))


if __name__ == "__main__":
    unittest.main()
