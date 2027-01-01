"""Cross-check two scoring primitives. No agent outcomes are assumed from this game."""
from types import SimpleNamespace
from unittest import TestCase, main

from rights223 import Rights223, ht
import theory223 as exact


def rule(uid, source, hold, sites):
    return SimpleNamespace(uid=uid, source=source, sign=hold, live=True,
                           eligible=lambda station: station in sites)


class EngineBridge(TestCase):
    def test_conditional_ht_is_not_an_additive_decomposition(self):
        a = exact.World()
        scores = [0., 0., 0.]
        for row, mass in exact.atoms(a):
            p = .75 if row[0] == 0 else .25
            for d, g in exact.ARMS:
                y = float(exact.outcome(a, row, d, g)[-1])-1
                delta, interaction = ht(y, (bool(d), bool(g)), (p, .5))
                weight = .5 * float(mass) * (p if d else 1-p)
                for i, value in enumerate((*delta, interaction)):
                    scores[i] += weight * value
        for score, expected in zip(scores, (1/32, 17/64, -3/16), strict=True):
            self.assertAlmostEqual(score, expected)
        self.assertNotAlmostEqual(sum(scores[:2]), float(exact.table(a)["11"]))

    def test_all_station_masks(self):
        net = Rights223("adaptive223", 0)
        native = (.08, rule(1, 0, 1, {1}))
        controls = dict(W=(.10, rule(2, 1, 1, {0})), S=(.20, rule(3, 1, 1, {0})),
                        K=(.09, rule(4, 1, 0, {0, 1})))
        for group, expected in exact.station_masks().items():
            members = [native]
            if group != "none":
                members += [controls[k] for k in group]
            actual = "".join(str(int(net.evaluate(i, members)[0])) for i in (0, 1))
            self.assertEqual(actual, expected, group)


if __name__ == "__main__":
    main()
