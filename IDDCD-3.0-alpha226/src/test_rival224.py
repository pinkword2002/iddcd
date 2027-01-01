"""Role exposure, evidence cut-off, and accounting for the expiry comparator."""
from copy import deepcopy
from random import Random
from unittest import TestCase, main
from network222 import FAR
from rival224 import Expiry224, Rival224, fit_duration


def record(age=7):
    return (1, 2, 1, 1, 9, age, 5, 2, 1, 1, 1)


def labeled():
    return [(record(i), int(i < 8)) for i in range(20)]


def network(sign=1, native=False):
    z = Expiry224()
    z.demonstrate(1, labeled())
    z.sever(1)
    node = z._add(1, 1-int(native), sign, (((0, 63, 1),),),
                  "generated" if native else "external")
    for i in range(2, 6):
        node.see(i, i % 2, record(), sign, False)
    return z


class DurationTests(TestCase):
    def test_unobservable_ages_and_minimum_sides(self):
        self.assertIsNone(fit_duration([]))
        self.assertIsNone(fit_duration([(record(0), 1)] * 100))
        self.assertIsNone(fit_duration([(record(0), 1)] * 4 + [(record(55), 0)] * 7))
        self.assertIsNone(fit_duration([(record(0), 0)] * 6 + [(record(FAR), 1)] * 8))
        self.assertIsNone(fit_duration([(record(3), 1), (record(3), 0)] * 6))
        with self.assertRaises(ValueError):
            fit_duration([(record(-1), 1)])

    def test_shortest_best_threshold_against_direct_enumeration(self):
        rng = Random(52400005)
        for _ in range(100):
            pairs = [(record(rng.randrange(66)), rng.randrange(2)) for j in range(100)]
            k = fit_duration(pairs)
            brute = min((sum((x[5] <= d) != y for x, y in pairs), d) for d in range(64))
            floor = min(sum(y == j for x, y in pairs) for j in (0, 1))
            self.assertEqual(k, brute[1] if brute[0] < floor else None)
        self.assertEqual(fit_duration([(record(2), 1)]*6 + [(record(40), 0)]*6), 2)

    def test_fit_once_and_rolling_budget(self):
        z = Expiry224()
        z.demonstrate(1, [(record(20), 1)]*300)
        z.demonstrate(2, labeled()*16)
        self.assertIsNone(z.duration)
        z.sever(2)
        self.assertEqual(z.duration, 7)
        self.assertFalse(z.eligible())
        self.assertFalse(z.examples or z.imitation)
        with self.assertRaises(RuntimeError):
            z.sever(3)
        with self.assertRaises(RuntimeError):
            z.demonstrate(3, labeled())

    def test_both_directions_and_read_only_queries(self):
        for sign, at, off in [(1, 7, 8), (0, 8, 7)]:
            z = network(sign)
            prior = deepcopy(z.gates)
            self.assertEqual(z.evaluate(record(at), z.eligible())[1][2+sign], 1)
            self.assertEqual(prior, z.gates)
            self.assertFalse(any(z.evaluate(record(off), z.eligible(), True)[1]))
            self.assertEqual(z.gates["admitted_external"], 0)
            self.assertEqual(z.gates["scanned_external"], 1)
            self.assertTrue(any(z.evaluate(record(at), z.eligible(), True)[1]))
            self.assertEqual(z.gates["admitted_external"], 1)
            self.assertEqual(z.stats["rule_tests"], 1)

    def test_guard_never_vetoes_a_native_vote(self):
        for native in (False, True):
            z = network(native=native)
            for key in ("urgent", "disabled", "duration"):
                attr = getattr(z, key)
                fresh = z.eligible()
                setattr(z, key, None if key == "duration" else True)
                self.assertEqual(z.evaluate(record(), fresh, True)[0], native)
                setattr(z, key, attr)

    def test_no_borrowed_support(self):
        z = network()
        weight, p = z.eligible()[0]
        p.good = p.bad = 1.
        self.assertTrue(p.live)
        self.assertFalse(z.evaluate(record(), [(weight, p)])[0])
        p.good = 10.
        p.live = False
        self.assertFalse(z.evaluate(record(), [(weight, p)])[0])

    def test_context_reset_and_safe_snapshot(self):
        a = Rival224(stream=56, teacher_steps=0)
        a.network222 = network()
        snapshot = a.meter224()
        snapshot["duration"] = -1
        self.assertEqual(a.meter224()["duration"], 7)
        a.enter()
        self.assertIsNone(a.teacher222)
        self.assertIsNone(a.meter224()["duration"])
        self.assertFalse(a.meter224()["stopped"])
        self.assertFalse(a.report222()["votes"])


if __name__ == "__main__":
    main()
