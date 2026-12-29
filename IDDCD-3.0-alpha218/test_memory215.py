"""Strict first-press evidence tests. Full SDK is exercised only if installed."""
from __future__ import annotations

from importlib import util
from itertools import product
import json
from random import Random
import tempfile
import unittest

from memory215 import Mem0Index215, _PanelEmbedding, event215, recall215
from vendor.mem0.scoring import score_and_rank


SITE = (False, 0, 3)
OTHER = (True, 1, 5)
SITES = tuple(product((False, True), (0, 1), range(1, 6)))


def episode(n, site=SITE, actor="甲", epoch=0):
    return event215(actor, epoch, n, site, 4 + n % 2, n % 3 == 0)


def recall(rows, **kwargs):
    return recall215(rows, "甲", 0, 10, SITE, **kwargs)


class Episodes(unittest.TestCase):
    def test_active_same_station_latest_first(self):
        rows = [episode(i) for i in range(1, 11)]
        copy = json.loads(json.dumps(rows))
        candidates = recall(rows[::-1] + [episode(9), episode(8, actor="B"),
                                           episode(7, epoch=1), episode(6, epoch=8)])
        self.assertEqual([r["seq"] for r in candidates], [9, 8, 7, 6])
        candidates[0]["site"][2] = 5
        self.assertEqual(rows, copy)
        self.assertEqual(recall(rows, k=0), ())

    def test_id_intersection_and_same_origin_conflict(self):
        r = episode(4)
        shadow = dict(r, id="copy")
        clash = dict(r, success=not r["success"])
        revoked = dict(r, status="revoked")
        for bad in (clash, revoked, dict(r, site=list(OTHER)), dict(r, action=5),
                    dict(r, success=1), dict(r, site=[0, 0, 3])):
            for inputs in ([bad, r], [r, bad]):
                self.assertEqual(recall(inputs), ())
        self.assertEqual(recall([r, shadow, r]), (r,))
        self.assertEqual(recall([r, shadow], candidate_ids=["copy"]), ())
        self.assertEqual(recall([r, shadow], revoked=[r["id"]]), ())
        self.assertEqual(recall([r], candidate_ids=[]), ())
        self.assertEqual(recall([r], candidate_ids=[r["id"], r["id"]]), (r,))
        self.assertEqual(recall([r], candidate_ids=[r["id"]], revoked=r["id"]), ())

    def test_non_evidence_and_scope_quarantine(self):
        row = episode(1)
        noisy = [None, {}, episode(10), episode(99), episode(9, actor="乙"),
                 episode(8, epoch=1), episode(7, site=OTHER), dict(row, seq=True),
                 dict(row, epoch=False), dict(row, origin="other"),
                 dict(row, id=None), dict(row, status="unknown")]
        for kind in ("report", "trial", "prediction", "counterfactual", "summary", "meter"):
            noisy.append(dict(row, kind=kind))
        self.assertEqual(recall(noisy), ())
        self.assertEqual(recall([row] + [dict(row, kind="report", success=True)]), (row,))

    def test_corpus_frequencies_exclude_future_actors_and_revocations(self):
        rows = [episode(1, (False, 0, 1)), episode(2, (False, 1, 3))]
        latent = [episode(i, (False, 1, 3)) for i in range(10, 500)]
        latent += [episode(i, (False, 1, 3), actor="B") for i in range(1, 10)]
        latent += [episode(i, (False, 1, 3), epoch=1) for i in range(1, 10)]
        forbidden = [episode(i, (False, 1, 3)) for i in range(3, 10)]
        expected = recall(rows, exact=False)
        self.assertEqual(recall(rows + latent + forbidden, exact=False,
                                revoked=[x["id"] for x in forbidden]), expected)
        self.assertEqual(recall(rows + forbidden, exact=False,
                                candidate_ids=[x["id"] for x in rows]), expected)
        # Rare panel token reverses the more recent tied cosine candidate.
        self.assertEqual(recall(rows + forbidden, k=1, exact=False)[0]["seq"], 1)
        self.assertEqual(recall(rows, exact=False, k=1)[0]["seq"], 2)

    def test_exact_policy_identity_and_order_invariance(self):
        rng = Random(5173)
        rows = [episode(i, rng.choice(SITES)) for i in range(1, 321)]
        for site in SITES:
            expected = [row for row in rows if tuple(row["site"]) == site and row["seq"] < 271]
            order = list(rows)
            rng.shuffle(order)
            self.assertEqual(list(recall215(order, "甲", 0, 271, site)), expected[::-1][:4])
            any_site = recall215(rows, "甲", 0, 271, site, 12, exact=False)
            self.assertEqual(any_site, recall215(order, "甲", 0, 271, site, 12, exact=False))
            changed = [dict(row, success=not row["success"], action=9-row["action"]) for row in rows]
            self.assertEqual([r["id"] for r in any_site],
                             [r["id"] for r in recall215(changed, "甲", 0, 271, site, 12, exact=False)])

    def test_no_signal_abstains_and_upstream_gate(self):
        self.assertEqual(recall([episode(1, OTHER)], exact=False), ())
        self.assertEqual(score_and_rank([{"id": "x", "score": 0.0}],
                                        {"x": 1.0}, {"x": 0.5}, 0.1, 2), [])
        panel = _PanelEmbedding()
        vector = panel.embed("east0 lane1 panel4", "search")
        self.assertEqual(len(vector), 9)
        self.assertEqual(sum(vector), 3)

    def test_reject_bad_shapes(self):
        for actor, epoch, seq, site, action, success in (
                (" ", 0, 1, SITE, 4, True), ("A", False, 1, SITE, 4, True),
                ("A", 0, False, SITE, 4, True), ("A", 0, 0, SITE, 4, True),
                ("A", 0, 1, (0, 0, 1), 4, True), ("A", 0, 1, (False, True, 1), 4, True),
                ("A", 0, 1, (False, 0, 6), 4, True), ("A", 0, 1, SITE, 6, True),
                ("A", 0, 1, SITE, 4, 0), ("A", 0, 1, SITE, 4.0, True)):
            with self.assertRaises(ValueError):
                event215(actor, epoch, seq, site, action, success)
        for kw in ({"exact": 1}, {"k": True}, {"k": -1}, {"candidate_ids": [1]}):
            with self.assertRaises(ValueError):
                recall([], **kw)


@unittest.skipUnless(util.find_spec("mem0"), "optional mem0ai SDK is not installed")
class FullSDK(unittest.TestCase):
    def test_mem0_real_add_search_reopen(self):
        a, b = episode(1), episode(2)
        with tempfile.TemporaryDirectory(dir=".") as path:
            with Mem0Index215("甲", 0, path) as index:
                for row in [a, b, b]:
                    self.assertEqual(index.add(row), row["id"])
                for bad in (episode(1, actor="乙"), episode(1, epoch=2),
                            dict(a, status="revoked"), dict(a, success=True)):
                    with self.assertRaises(ValueError):
                        index.add(bad)
                self.assertEqual(set(index.search(SITE)), {a["id"], b["id"]})
                self.assertEqual(index.search(SITE, before=2), (a["id"],))
                self.assertEqual(index.search(OTHER, since=2, before=3), (b["id"],))
                self.assertEqual(index.search(SITE, since=2, before=2), ())
            with Mem0Index215("甲", 0, path) as index:
                ids = index.search(SITE)
                self.assertEqual(recall([a, b], candidate_ids=ids, revoked=[b["id"]]), (a,))
            with Mem0Index215("甲", 1, path) as index:
                self.assertEqual(index.search(SITE), ())


if __name__ == "__main__":
    unittest.main()
