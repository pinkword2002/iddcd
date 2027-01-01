"""Independent checks of the finite model. All arithmetic is rational."""
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from unittest import TestCase, main

import theory223 as t


def recount(p_ticks, u, v, fee_ticks):
    """Two independent eight-sided dice and two balanced cues; r=7/8, gamma=1."""
    gains = {}
    for vote, grow in product(range(2), repeat=2):
        total = 0
        for x, z, first_die, second_die in product(range(2), range(2), range(8), range(8)):
            target0 = x if first_die < p_ticks else 1-x
            target1 = z if first_die < p_ticks else 1-z
            if second_die == 7:
                target1 = 1-target1
            first = vote*x
            verified = (x == 0) or (v if first else u)
            second = 0
            if grow and verified:
                second = z if target0 == x else 1-z
            total += 32*((target0 == first)+(target1 == second))-fee_ticks*grow
        gains[f"{vote}{grow}"] = F(total, 32*256)-1
    return gains


class ExactCredit(TestCase):
    def test_minimal_masks(self):
        all_masks = list(product((0, 1), repeat=5))
        self.assertEqual(sum(map(t.legal, all_masks)), 9)
        self.assertFalse(t.legal((1, 1, 0, 1, 1)))
        self.assertFalse(t.legal((0, 0, 0, 0, 1)))
        self.assertTrue(t.legal((1, 0, 0, 0, 1)))
        for d,g in t.ARMS:
            self.assertTrue(t.legal((1, 1, 1, d, g)))

    def test_independent_dice(self):
        for p,u,v,c in ((5, 1, 0, 2), (5, 0, 0, 2), (3, 0, 1, 7)):
            w = t.World(p=F(p,8), u=u, v=v, cost=F(c,32))
            self.assertEqual(t.table(w), recount(p,u,v,c))
        self.assertEqual(recount(3,0,1,7), {
            "00": 0, "10": -F(1,8), "01": -F(1,32), "11": F(1,32)})

    def test_exact_grid_and_strict_optimum(self):
        grid = (0, F(1,2), 1)
        count = 0
        for p,r,u,v in product(grid, repeat=4):
            for discount,cost in product((0, F(7,9)), (0, F(1,7))):
                w = t.World(p=p, r=r, u=u, v=v, discount=discount, cost=cost)
                self.assertEqual(sum(weight for _,weight in t.atoms(w)), 1)
                vals = t.table(w)
                self.assertEqual(vals, t.formula(w), w)
                b = p-F(1,2)
                z = discount*(r-F(1,2))
                unique = vals["01"] > max(vals[k] for k in ("00","10","11"))
                self.assertEqual(unique, (1+u)*z/2-cost > max(0,b) and b+(v-u)*z/2 < 0)
                count += 1
        self.assertEqual(count, 324)
        self.assertEqual(t.describe(t.World(u=F(2,3)))["best"], ["01", "11"])

    def test_no_future_information_for_action(self):
        w = t.World()
        choices = {}
        for details in product(t.BITS, repeat=6):
            for d,g in t.ARMS:
                x,a,obs,z,b,*_ = t.outcome(w,details,d,g)
                self.assertEqual(a,x*d)
                key = x,z,obs,g
                self.assertEqual(b,choices.setdefault(key,b))

    def test_family_ban_blocks_development_channel(self):
        w = t.World()
        for row in product(t.BITS, repeat=6):
            base = t.outcome(w, row, 0, 0)
            family = t.outcome(w, row, 0, 1, family=True)
            self.assertEqual(base[:-1], family[:-1])
            self.assertEqual(base[-1]-family[-1], w.cost)
        self.assertEqual(t.value(w,0,1) - t.value(w,0,1,family=True), F(3,8))
        self.assertEqual(t.value(w,1,1), t.value(w,1,1,family=True))

    def test_full_log_alias_and_false_replay(self):
        a,b = t.World(), t.World(u=0)
        baseline = t.distribution(a,1,1)
        self.assertEqual(len(baseline), 16)
        self.assertEqual(sum(baseline.values()), 1)
        for i in range(17):
            w = replace(a, u=F(i,16))
            self.assertEqual(t.distribution(w,1,1), baseline)
            self.assertEqual(t.value(w,1,1)-t.value(w,0,1), F(1,8)-F(3,16)*w.u)
        self.assertNotEqual(t.distribution(a,0,1), t.distribution(b,0,1))
        self.assertEqual(t.value(a,1,1)-t.value(a,0,1,reuse=True), F(1,8))
        self.assertEqual(t.value(a,1,1)-t.value(a,0,1), -F(1,16))

    def test_population_inverse_propensity(self):
        for w in (t.World(), t.World(u=0), t.World(u=F(1,5), v=F(4,5), r=F(1,3))):
            for interaction in (0, F(1,16), -F(1,16)):
                results = t.randomized(w,interaction)
                adjusted = results["means"]["ipw"]
                self.assertEqual(adjusted, {f"{d}{g}": t.value(w,d,g) for d,g in t.ARMS})
                for score in results["score"].values():
                    self.assertEqual(score["mean"], adjusted["11"]-adjusted["01"])
                    self.assertGreaterEqual(score["variance"],0)
        result = t.randomized(t.World())
        self.assertEqual(result["means"]["ipw"],result["means"]["product_ipw"])
        self.assertLess(result["score"][1]["variance"],result["score"][0]["variance"])
        self.assertEqual(result["marginal_assuming_independence"], {"D": F(1,32), "G": F(17,64)})
        raw = result["means"]["raw"]
        self.assertEqual(raw["11"]-raw["01"], F(3,32))

    def test_joint_weight_and_sign_inversions(self):
        results = t.randomized(t.World(), F(1,16))
        self.assertEqual(results["decision_given_growth"]["product_ipw"], F(25,32))
        self.assertEqual(results["decision_given_growth"]["ipw"], F(-1,16))
        self.assertEqual(results["interaction"]["product_ipw"], F(133,96))
        self.assertEqual(results["interaction"]["ipw"], F(-3,16))
        with self.assertRaises(ValueError):
            t.randomized(t.World(), F(1,8))

    def test_substitution_depends_on_coalition(self):
        profiles = t.station_masks()
        self.assertEqual(profiles["none"],"01")
        self.assertEqual(profiles["W"],profiles["S"])
        self.assertEqual(profiles["S"],"11")
        self.assertEqual(profiles["K"],"00")
        self.assertEqual(profiles["WK"],"00")
        self.assertEqual(profiles["SK"],"10")

    def test_order_and_cloning(self):
        for w in (t.World(), t.World(u=0,v=1,p=F(3,8),cost=F(7,32))):
            v = t.table(w)
            interaction = v["11"]-v["10"]-v["01"]
            for n in range(1,6):
                for grouped in (False,True):
                    share = t.allocation(v,n,grouped)
                    expected = v["10"]+interaction/(2 if grouped else 1+n)
                    self.assertEqual(share["decision_sum"], expected)
                    self.assertEqual(share["per_copy"], [expected/n]*n)
                    self.assertEqual(share["development"]+expected, v["11"])

    def test_record_and_domains(self):
        self.assertEqual(t.serialized(), Path(t.__file__).with_suffix(".json").read_text())
        with self.assertRaises(TypeError):
            t.World(r=.6)
        with self.assertRaises(ValueError):
            t.World(u=F(11,10))
        with self.assertRaises(ValueError):
            t.World(cost=-1)


if __name__ == "__main__":
    main()
