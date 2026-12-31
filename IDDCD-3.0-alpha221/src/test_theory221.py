"""Independent probability, decision and repeated-opportunity checks for theory221.py."""
from fractions import Fraction as Q
from pathlib import Path
from unittest import TestCase

import theory221 as t


def solve(u, n, w=Q(3, 4), d=Q(3, 4), probe=True, wait=True):
    """Bellman recursion in beliefs, without generating any trees or latent samples."""
    risk = {"keep": u*w*d, "suspend": 1-w*d}
    if n and probe:
        # Learning 'local' yields zero future decision loss by keeping immediately.
        after = solve(u, n-1, Q(1), d, False, wait)
        risk["probe"] = u/8 + w*min(after.values())
    if n and wait:
        # A report of short duration implies a valid target. Missing is uninformative.
        lasts = solve(u, n-1, w, Q(1), probe, False)
        missed = solve(u, n-1, w, d, probe, False)
        risk["wait"] = u/32 + (d*min(lasts.values()) + min(missed.values()))/2
    return risk


class Identification221(TestCase):
    def test_copying_threshold(self):
        for k in range(21):
            q = Q(k, 20)
            obs = t.reports(q, q)
            self.assertEqual(sum(obs["observed"].values()), 1)
            p = obs["changed_given_both"]
            self.assertEqual(p, (9+3*q)/(16+16*q))
            self.assertEqual(p > Q(1, 2), k < 4)
            self.assertEqual(p == Q(1, 2), k == 4)

    def test_same_observed_law_continuum(self):
        wanted = dict(zip(("++","+-","-+","--"), map(lambda z: Q(z,64), (15,9,9,31))))
        for k in range(21):
            q = Q(k, 20)
            result = t.reports(q, (1-q)/3)
            self.assertEqual(result["observed"], wanted)
            self.assertEqual(result["changed_given_both"], (9+3*q)/20)

    def test_conditional_duration(self):
        w, d = Q(3,5), Q(3,4)
        joint = t.joint_interval(w, d)
        self.assertEqual(joint, (Q(7,20), Q(3,5)))
        for p in joint:
            # Four compatible cell masses. Both extremes are attained.
            both, only_wide, only_long, neither = p, w-p, d-p, 1-w-d+p
            self.assertEqual(min(both, only_wide, only_long, neither), 0)
            self.assertEqual(both+only_wide, w)
            self.assertEqual(both+only_long, d)
            self.assertEqual(both+only_wide+only_long+neither, 1)

    def test_equal_regret(self):
        interval = Q(9,20), Q(3,5)
        r = t.minimax(*interval, Q(1))
        self.assertEqual(r["suspend_probability"], Q(2,3))
        self.assertEqual(r["regret"], Q(1,15))
        for i in range(31):
            x = Q(i,30)
            residual = [x*(1-p) + (1-x)*p - min(p,1-p) for p in interval]
            self.assertGreaterEqual(max(residual), r["regret"])
            self.assertEqual(max(residual)==r["regret"], i==20)
        self.assertEqual(t.minimax(*interval, Q(2))["regret"], 0)
        self.assertEqual(t.minimax(*interval, Q(1,2))["suspend_probability"], 0)
        self.assertEqual(t.minimax(Q(1,2),Q(1,2),Q(1))["regret"], 0)

    def test_urgency_amplifies_only_until_switch(self):
        u = (Q(1), Q(6,5), Q(2), Q(4))
        loss = lambda a: [t.wrong_target(v, a, Q(3,5))["regret"] for v in u]
        self.assertEqual(loss(Q(9,20)), [Q(1,5), Q(8,25), 0, 0])
        self.assertEqual(loss(Q(0)), [Q(1,5), Q(8,25), Q(4,5), 2])


class Timing221(TestCase):
    def test_every_region_and_boundary(self):
        for n, count, knots in [
                (1, 14, [Q(0),Q(3,8),Q(1,2),Q(4,3),Q(4)]),
                (2, 318, [Q(0),Q(3,7),Q(2),Q(4)])]:
            lines = t.risks(n)
            self.assertEqual(sum(len(v) for v in lines.values()), count)
            regions = t.envelope(lines)
            self.assertEqual([i["start"] for i in regions], knots)
            self.assertEqual([i["end"] for i in regions], knots[1:]+[None])
            for i in regions:
                start, end = i["start"], i["end"] or Q(100)
                for u in (start, (start+end)/2, end):
                    risks = solve(u, n)
                    self.assertEqual(t.best_first(lines,u)["by_first"], risks)
                    self.assertEqual(i["intercept"]+i["slope"]*u, min(risks.values()))
                    if start < u < end:
                        self.assertEqual(i["first"], sorted(k for k in risks if risks[k]==min(risks.values())))

    def test_two_nonbeneficial_probes_jointly_help(self):
        one, two = solve(Q(1,4), 1), solve(Q(1,4), 2)
        self.assertEqual(one["keep"], Q(9,64))
        self.assertLess(one["keep"], min(one["probe"], one["wait"]))
        self.assertEqual(min(two.values()), two["wait"])
        self.assertEqual(one["keep"]-two["wait"], Q(13,256))

    def test_future_actions_change_preferred_first_action(self):
        self.assertEqual(t.best_first(t.risks(1), Q(1))["optima"], ["probe"])
        self.assertEqual(t.best_first(t.risks(2), Q(1))["optima"], ["wait"])

    def test_stability(self):
        for n in (0,1,12,32,100,1000):
            x = t.no_correction(n)
            self.assertEqual(x["constant"], Q(3,4)**n)
            self.assertEqual(x["harmonic"], Q(1,n+1))
            self.assertEqual(x["summable"], Q(n+2,2*(n+1)))

    def test_saved_exact_output(self):
        self.assertEqual(t.serialized(), Path(t.__file__).with_suffix(".json").read_text(encoding="utf-8"))
