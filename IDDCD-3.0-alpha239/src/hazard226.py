"""Online interval-censored survival baseline. Receipts only, no project imports.

The learner's only input is the passage of one tick, with an optional
(site, role) pair from a successful intake. No calendar or policy decisions.
"""
from collections import deque
from dataclasses import dataclass

CAP = 144                         # common follow-up window for all episodes
CUTPOINTS = (0, 4, 8, 16, 32, 64, 128, CAP, CAP+1)
BINS = tuple(zip(CUTPOINTS, CUTPOINTS[1:]))
WINDOW = 64                       # last informative episodes in each personal stratum
PRIOR = 2 / len(BINS)             # equal prior mass per interval, total weight two
ITERATIONS = 6
LINK = 32                         # maximum distance between detected onsets


def chances(left, right):
    """Likelihood of left < T <= right given a uniform integer bin. 145 is >144."""
    if not 0 <= left < right <= CAP+1:
        raise ValueError("empty duration interval")
    return tuple((j, (min(hi, right)-max(lo, left))/(hi-lo))
                 for j, (lo, hi) in enumerate(BINS) if max(lo, left) < min(hi, right))


def estimate(observations):
    """Fixed iterations of regularized interval likelihood maximization."""
    weights = [PRIOR]*len(BINS)
    for _ in range(ITERATIONS):
        updated = [PRIOR]*len(BINS)
        for row in observations:
            z = sum(weights[j]*p for j, p in row)
            for j, p in row:
                updated[j] += weights[j]*p/z
        weights = updated
    total = sum(weights)
    # Tail mass at all integer ages, including mass beyond the study window.
    out = [1.]*(CAP+1)
    for w, (lo, hi) in zip(weights, BINS, strict=True):
        if lo == CAP:
            break
        for k in range(lo+1, hi+1):
            out[k] = out[k-1] - w/(total*(hi-lo))
    return tuple(out)


@dataclass
class Spell:
    site: int
    old: int
    changed: int
    start: int
    last: int
    familiar: bool
    aligned: bool                # old matches the first personal receipt here
    mixed: bool = False
    end: int | None = None


class Empirical:
    def __init__(self):
        self.t = 0
        self.book = {}            # site -> initial role, last role, run length
        self.active = {}
        self.latest = {}          # at most one peer observation per site
        self.follow = deque()     # includes returns until common maturation
        self.samples = [deque(maxlen=WINDOW), deque(maxlen=WINDOW)]
        self.curves = [None, None]
        self.closed = self.right = self.silent = 0

    def _mature(self, ep):
        if ep.end is None:
            del self.active[ep.site]
        if self.latest[ep.site] is ep:
            del self.latest[ep.site]
        lower = ep.last - ep.start
        upper = ep.end - ep.start if ep.end is not None else CAP+1
        if lower == 0 and ep.end is None:
            self.silent += 1
            return
        self.right += int(ep.end is None)
        self.closed += int(ep.end is not None)
        self.samples[ep.aligned].append(chances(lower, upper))
        self.curves[ep.aligned] = None

    def tick(self, intake=None):
        if intake is not None:
            site, role = intake
            if type(site) is not int or not 0 <= site < 20 or type(role) is not int or not 0 <= role < 5:
                raise ValueError("expected a successful site and role")
        self.t += 1
        while self.follow and self.t - self.follow[0].start > CAP:
            self._mature(self.follow.popleft())
        if intake is None:
            return
        first, previous, run = self.book.get(site, (role, None, 0))
        self.book[site] = first, role, run+1 if role == previous else 1
        ep = self.active.get(site)
        if ep is not None:
            if role == ep.old:
                ep.end = self.t
                del self.active[site]
            else:
                ep.mixed |= role != ep.changed
                ep.last = self.t
        elif previous is not None and role != previous:
            ep = Spell(site, previous, role, self.t, self.t, run >= 2, first == previous)
            self.active[site] = self.latest[site] = ep
            self.follow.append(ep)

    def predict(self, site, horizons):
        """Current site gets at least half the weight, all peers share the rest."""
        ep = self.active[site]
        age = self.t-ep.start
        if not horizons or min(horizons) <= 0 or age + max(horizons) > CAP:
            raise ValueError("horizon outside the follow-up window")
        stratum = ep.aligned
        if self.curves[stratum] is None:
            self.curves[stratum] = estimate(self.samples[stratum])
        survival = self.curves[stratum]
        local = 1/survival[ep.last-ep.start]
        peers = []
        if not ep.mixed:
            for q in self.latest.values():
                if (q is ep or q.mixed or q.aligned != stratum or abs(q.start-ep.start) > LINK or
                        {q.old, q.changed} != {ep.old, ep.changed}):
                    continue
                if q.end is not None:
                    if q.end > ep.last:
                        peers.append(0.)
                elif q.last > ep.last:
                    peers.append(1/survival[q.last-ep.start])
        norm = (local+sum(peers)/len(peers))/2 if peers else local
        return tuple(survival[age+h]*norm for h in horizons)
