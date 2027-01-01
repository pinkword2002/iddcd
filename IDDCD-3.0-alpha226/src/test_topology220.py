import unittest
from copy import deepcopy
import topology220 as m


class Topology(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = [(2204542, s, 17) for s in m.SCENARIOS]
        cls.n = 422
        cls.rows = [m.simulate(job, cls.n) for job in cls.tasks]

    def test_physical_maps(self):
        for design in m.MAPS:
            _, ticks = m.timetable(2204542, 'patch', design, self.n)
            for i in (0, 136, 137, 274, self.n-1):
                counts = [len(set(z)) for z in ticks[i][0]]
                self.assertEqual(counts.count(2), 10 if 'shared' in design else 0)
                self.assertEqual(min(counts), 2 if 'shared' in design else 3)
                self.assertEqual(ticks[i][0] == ticks[0][0], i < 137 or 'fixed' in design)

    def test_conditions(self):
        out = m.summarize(self.rows, self.tasks, self.n, 64)
        self.assertEqual(out['family'], 35)
        self.assertEqual(out['means']['fixed'][m.ARMS[0]]['rechecks'], 0)
        self.assertEqual(out['means']['fixed_shared'][m.ARMS[0]]['changed'], 0)
        self.assertGreater(out['means']['fixed_shared'][m.ARMS[0]]['rechecks'], 0)
        for item in out['contrasts']['fixed'].values():
            self.assertEqual(item['interval'], [0., 0.])

    def test_one_ulp_change_is_rejected(self):
        from math import nextafter, inf
        bad = deepcopy(self.rows[0])
        x = bad['maps']['swap'][m.ARMS[0]]['metrics']
        x[0] = nextafter(x[0], inf)
        with self.assertRaises(AssertionError):
            m.inspect(bad, self.tasks[0], self.n)

    def test_bad_switch_and_outcome_rejected(self):
        for mark in ('metrics', 'changes'):
            bad = deepcopy(self.rows[0])
            a = bad['maps']['swap_shared'][m.ARMS[0]]
            if mark == 'metrics':
                a[mark][3] += 1
            else:
                a[mark].append([0, 3])
            with self.assertRaises(AssertionError):
                m.inspect(bad, self.tasks[0], self.n)


if __name__ == '__main__':
    unittest.main()
