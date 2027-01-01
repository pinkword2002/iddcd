"""Boundary tests for the independent teacher, including adverse cases."""
from copy import deepcopy
from types import MappingProxyType
from unittest import TestCase, main
from unittest.mock import patch

from mind220 import Individual220
from prev212 import SITES212
from rival222 import Rival222, Teacher222


class RivalTests(TestCase):
    def setUp(self):
        self.teacher = Teacher222()
        self.book = {}
        for step, role in enumerate((0, 0, 0, 1, 2, 2, 3, 4), 1):
            self.hit(step, step - 1, role)

    def hit(self, t, i, role):
        site = SITES212[i]
        old = self.book.get(site)
        self.book[site] = (role, 1., t - 1, 1)
        self.teacher.observe(t, site, old[0] if old else None, role)

    def hidden(self, t):
        result = self.teacher.mask(t, MappingProxyType(self.book))
        self.assertIs(type(result), frozenset)
        return {SITES212.index(s) for s in result}

    def test_mask_pure_and_fresh(self):
        self.assertEqual(self.hidden(9), set())
        self.hit(10, 0, 1)
        before = deepcopy(vars(self.teacher))
        for _ in range(3):
            self.assertEqual(self.hidden(10), {1, 2, 3})
        self.assertEqual(vars(self.teacher), before)

    def test_parallel_and_expiry(self):
        self.hit(10, 0, 1)
        self.hit(12, 4, 3)
        self.assertEqual(self.hidden(12), {1, 2, 3, 5, 6})
        self.assertEqual(self.hidden(10 + self.teacher.span), {5, 6})
        self.assertEqual(self.hidden(12 + self.teacher.span), set())

    def test_falsification_local_to_one_role(self):
        self.hit(10, 0, 1)
        self.hit(11, 1, 0)
        self.assertNotIn(1, self.hidden(11))
        self.assertEqual(self.hidden(11 + self.teacher.tail), {3})

    def test_recent_confirmation_and_second_change(self):
        self.hit(10, 0, 1)
        self.hit(11, 0, 1)
        self.hit(12, 1, 1)
        self.assertEqual(self.hidden(12), {2, 3})
        self.hit(13, 0, 0)
        self.assertEqual(self.hidden(13), {1, 2, 3})

    def test_planner_failure_restores_ledger(self):
        self.hit(10, 0, 1)
        a = Rival222(714, stream=123)
        a.teacher, a.t, a.wm.service = self.teacher, 10, self.book
        saved = deepcopy(self.book)

        def fail(actor, _o, _d):
            self.assertIsNot(actor.wm.service, self.book)
            self.assertIsNone(actor.wm.service[SITES212[1]][0])
            self.assertEqual(actor.wm.service[SITES212[0]], saved[SITES212[0]])
            raise RuntimeError("injected failure")

        with patch.object(Individual220, "_navigate", fail):
            with self.assertRaisesRegex(RuntimeError, "injected failure"):
                a._navigate(None, None)
        self.assertIs(a.wm.service, self.book)
        self.assertEqual(saved, self.book)


if __name__ == "__main__":
    main()
