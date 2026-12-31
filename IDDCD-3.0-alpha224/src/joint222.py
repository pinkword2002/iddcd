"""Optional, bounded interaction proposals for Network222. No task metadata.

Only induction is extended. Each leaf is a separate dormant node. The base
network alone manages subsequent evidence, decision rights and transfer.
"""
from itertools import combinations

from network222 import Network222


def boundaries(values):
    """At most eight candidate thresholds per column, from observed gaps."""
    ordered = sorted(set(values))
    cuts = [(a+b)//2 for a, b in zip(ordered, ordered[1:])]
    if len(cuts) > 8:
        cuts = [cuts[(2*i+1)*len(cuts)//16] for i in range(8)]
    return cuts


def propose(rows):
    """Return zero or four tentative leaves. Labels never initialize credit."""
    rows = rows[-320:]
    n = len(rows)
    if n < 48 or not 1 <= len(rows[0][0]) <= 16:
        return ()
    m = n-max(16, n//5)
    fit = rows[:m]
    minimum = max(4, m//16)
    all_fit = (1 << m)-1
    positive = sum(y << i for i, (_, y) in enumerate(fit))

    def score(mask):
        ones = (positive & mask).bit_count()
        zeros = mask.bit_count()-ones
        return min(ones, zeros), int(ones > zeros)

    cuts = {}
    unary = score(all_fit)[0]
    for j, col in enumerate(zip(*(x for x, _ in fit))):
        for k in boundaries(col):
            mask = sum((v <= k) << i for i, v in enumerate(col))
            if mask in cuts or min(mask.bit_count(), m-mask.bit_count()) < 2*minimum:
                continue
            cuts[mask] = (j, k)
            unary = min(unary, score(mask)[0]+score(all_fit ^ mask)[0])
    best = None
    for (a, left), (b, right) in combinations(cuts.items(), 2):
        if left[0] == right[0]:
            continue
        cells = (a & b, a & ~b, b & ~a, all_fit ^ (a | b))
        if any(mask.bit_count() < minimum for mask in cells):
            continue
        scored = tuple(score(mask) for mask in cells)
        errors = sum(err for err, _ in scored)
        if 4*errors > m or 10*(unary-errors) < m:
            continue
        entry = (errors, left, right, tuple(s for _, s in scored))
        if best is None or entry < best:
            best = entry
    if best is None:
        return ()

    _, (j, k), (h, v), signs = best
    hits = [0]*4
    mistakes = 0
    for x, y in rows[m:]:
        i = 2*(x[j] > k) + (x[h] > v)
        hits[i] += 1
        mistakes += signs[i] != y
    if min(hits) < 2 or 4*mistakes > n-m:
        return ()
    return tuple((s, ((j, k, int(i < 2)), (h, v, int(i % 2 == 0))))
                 for i, s in enumerate(signs))


class Joint222(Network222):
    def _learn(self, t, rows, src):
        proposal = propose(tuple(rows))
        if not proposal:
            return super()._learn(t, rows, src)
        self.stats["fits"] += 1
        for sign, leaf in proposal:
            self._add(t, src, sign, (leaf,), "external" if src else "generated")
