"""Off-task invariants and paired checks for bounded joint search."""
from itertools import product
import json
from pathlib import Path
import unittest

from joint222 import Joint222, boundaries, propose
from network222 import Network222, covers

ROOT = Path(__file__).resolve().parent


def artificial():
    return [((1, 17+6*b, 2, 7+4*a, 4, 6), int(a != b))
            for a, b in product((0, 1), repeat=2)]*16


class ProposalTests(unittest.TestCase):
    def test_permuted_features(self):
        self.assertLessEqual(len(boundaries(range(500))), 8)
        rows = artificial()
        self.assertEqual(propose(rows[:28]), ())
        for order in ((5, 3, 2, 0, 1, 4), (1, 4, 5, 0, 3, 2)):
            data = [(tuple(x[j] for j in order), y) for x, y in rows]
            leaves = propose(data)
            self.assertEqual(len(leaves), 4)
            for x, y in data:
                self.assertEqual([s for s, leaf in leaves if covers((leaf,), x)], [y])
            broken = data[:-16]+[(x, 1-y) for x, y in data[-16:]]
            self.assertEqual(propose(broken), ())

    def test_credit_only_to_checked_branch(self):
        rows = artificial()
        net = Joint222("adaptive222")
        net.demonstrate(1, rows)
        net.sever(1)
        self.assertEqual(len(net.nodes), 4)
        self.assertFalse(net.eligible())
        self.assertFalse(net.packet()["rules"])
        x, y = rows[1]
        for t in range(2, 6):
            self.assertFalse(net.eligible())
            net.feedback(t, t, 0, y, x, None)
        self.assertEqual(len(net.eligible()), 1)
        self.assertEqual(sum(p.samples for p in net.nodes.values()), 4)
        self.assertEqual(len(net.packet()["rules"]), 1)
        child = Network222("adaptive222")
        child.transplant(0, net.packet())
        self.assertFalse(child.eligible())
        self.assertFalse(child.evaluate(x, child.eligible())[0])

    def test_retained_pairs(self):
        d = json.loads((ROOT/"joint222.json").read_text())
        self.assertEqual(d["trajectories"], 720)
        for name, row in d["totals"].items():
            task, arm, change = name.split("/")
            other = d["totals"][f"{task}/{arm}/{'stay' if change == 'flip' else 'flip'}"]
            self.assertEqual(row["probe32"], other["probe32"])
            self.assertLessEqual(row["revoked80"], row["live32"])
            self.assertLessEqual(row["live32"], row["imported"])
            if arm in ("empty", "self"):
                self.assertEqual(row["imported"], 0)
                self.assertEqual(row["probe32"], 96)
            if arm == "joint":
                self.assertEqual(row["probe32"], d["totals"][f"{task}/both/{change}"]["probe32"])


if __name__ == "__main__":
    unittest.main()
