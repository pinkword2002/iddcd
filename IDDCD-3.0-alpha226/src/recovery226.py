"""Duration inference and reversible reuse of disputed records.

All times are completed actions, all anchors are local versions. An episode
begins at a real old-to-different receipt, not at an evaluator's switch.
Interval likelihood is a single-excursion working model. A returned service
is observed at that instant only. A missed round trip is not identifiable.
"""
from math import fsum

SCALES = (5, 15, 36, 84, 220, None)
PRIOR = (.18, .27, .28, .15, .08, .04)
AGE = 144
RECENT = 16
SHORT = 48
HORIZONS = (1, 8, 24, 48, 96)


def curve(age):
    if age < 0:
        raise ValueError("negative duration")
    return tuple(1. if s is None else s*s/(s*s+age*age) for s in SCALES)


_TABLE = tuple(curve(i) for i in range(AGE+max(HORIZONS)+1))


def survival(weights, age):
    z = _TABLE[age] if age < len(_TABLE) else curve(age)
    return sum(w*x for w, x in zip(weights, z, strict=True))


def pair(old, new):
    return (old, new) if old < new else (new, old)


def lifetime(weights, lo, age, ratio, horizons=HORIZONS):
    """P(T > age+h | last observed abnormal at lo, other-site evidence).

    ratio is the relative likelihood of the signals if already recovered vs
    still active at age. For ratio=1 this is ordinary truncated survival.
    """
    if lo < 0 or age < lo or ratio <= 0:
        raise ValueError("duration conditioning")
    prior = survival(weights, lo)
    live = survival(weights, age)
    norm = live + ratio*(prior-live)
    return tuple(survival(weights, age+h)/norm for h in horizons)


class Duration226:
    """A bounded bank of site-specific excursions with shared decay rates."""
    def __init__(self):
        self.last = {}       # role, successful time, support for this run
        self.open = {}       # base, alternative, detection, last different, strong, complex
        self.returned = {}   # excursion, receipt time. One contribution per site.
        self.matched = {}    # old role rechecked, previous successful time, current time
        self.mass = [[0.]*len(PRIOR) for _ in (False, True)]
        self.t = 0
        self.change = ()
        self.wave = self.latest = -1000
        self.counter = -1000
        self.pending = {}      # version -> (time, cue type) for personal grading
        self.tests = {}        # discounted personal errors, never a simulator label
        self.tally = dict.fromkeys(("starts", "returns", "strong", "right", "silent",
                                    "reversal", "third", "updates", "same", "tested", "error"), 0)

    def weights(self, strong):
        # Partial pooling across weak and stable personal anchors.
        m, z = self.mass[int(strong)], self.mass[int(not strong)]
        total = 3. + sum(m) + .25*sum(z)
        return tuple((3*p+x+.25*y)/total for p, x, y in zip(PRIOR, m, z, strict=True))

    def _learn(self, episode, end=None):
        _, _, start, seen, strong, mixed = episode
        lo = seen - start
        if mixed or end is None and not lo:
            return
        if end is not None and end <= seen:
            raise ValueError("empty interval")
        right = (0.,)*len(PRIOR) if end is None else _TABLE[end-start]
        values = tuple(w*(a-b) for w, a, b in
                       zip(self.weights(strong), _TABLE[lo], right, strict=True))
        z = fsum(values)
        # One fractional count per informative site episode. Repeated
        # observations narrow its interval, never multiply its weight.
        self.mass[int(strong)] = [.965*x + y/z for x, y in
                                  zip(self.mass[int(strong)], values, strict=True)]
        self.tally["updates"] += 1

    def advance(self, t):
        if t <= self.t:
            raise ValueError("time must increase")
        self.t = t
        self.change = ()
        for site, (when, tag) in tuple(self.pending.items()):
            if t - when > 4:
                del self.pending[site]
        for site, record in tuple(self.open.items()):
            if t-record[2] > AGE:
                self._learn(record)
                self.tally["right" if record[3] > record[2] else "silent"] += 1
                del self.open[site]
        for site, (_, when) in tuple(self.returned.items()):
            if t-when >= RECENT:
                del self.returned[site]
        for site, (_, _, when) in tuple(self.matched.items()):
            if t-when >= RECENT:
                del self.matched[site]

    def observe(self, t, site, old, new):
        self.advance(t)
        prev, stamp, n = self.last.get(site, (None, 0, 0))
        if prev != old or type(new) is not int or not 0 <= new < 5:
            raise ValueError("unexpected personal receipt")
        grade = self.pending.pop(site, None)
        if grade:
            key = grade[1]
            m, bad = self.tests.get(key, (0., 0.))
            self.tests[key] = (.90*m+1., .90*bad+int(old != new))
            self.tally["tested"] += 1
            self.tally["error"] += int(old != new)
        self.last[site] = new, t, min(8, n+1) if old == new else 1
        if old is None:
            return
        ep = self.open.get(site)
        if ep:
            base, other, start, seen, strong, mixed = ep
            if new == base:
                self._learn(ep, t)
                del self.open[site]
                self.returned[site] = ep, t
                self.change = ("return", site, ep, t)
                self.tally["returns"] += 1
                self.tally["strong"] += int(strong and not mixed)
            else:
                self.open[site] = base, other, start, t, strong, mixed or new != other
                self.tally["third"] += int(not mixed and new != other)
                if new != old:
                    self.counter = t
        elif old != new:
            self.counter = t
            if t-self.latest > 20:
                self.wave = t
            self.latest = t
            self.tally["reversal"] += int(site in self.returned)
            self.returned.pop(site, None)
            self.matched.pop(site, None)
            ep = self.open[site] = old, new, t, t, n >= 2, False
            self.tally["starts"] += 1
            self.change = ("start", site, ep, t)
        elif site not in self.returned:
            # This is a match on a previously known record, not proof of ABA.
            self.tally["same"] += 1
            self.matched[site] = new, stamp, t

    def signal(self, ep):
        """Use only other sources more recent than this site's last confirmation."""
        base, alt, start, latest, _, _ = ep
        p = pair(base, alt)
        yes = sum(1 for other, at in self.returned.values()
                  if at > latest and not other[5] and pair(*other[:2]) == p
                  and abs(other[2]-start) <= SHORT)
        no = sum(1 for other in self.open.values()
                 if other[3] > latest and not other[5] and pair(*other[:2]) == p
                 and abs(other[2]-start) <= SHORT)
        return min(2, yes), min(2, no)

    def forecast(self, site, horizons=HORIZONS, *, learn=True, share=True):
        ep = self.open[site]
        _, _, start, latest, strong, _ = ep
        yes, no = self.signal(ep) if share else (0, 0)
        # A bounded working likelihood ratio, not an independence claim.
        ratio = (1., 4., 8.)[yes] / (1., 2., 3.)[no]
        return lifetime(self.weights(strong) if learn else PRIOR, latest-start,
                        self.t-start, ratio, horizons)

    def evidence(self, site, role, stamp, *, learn=True, cues=True):
        """Score whether to temporarily reuse this version on the next route.

        A receipt at a different site cannot directly certify this record.
        A more recent counterexample vetoes an old group cue. No update to
        the factual book is ever authorized by this method.
        """
        if site in self.open:
            return (0., "disputed", 0, 0)
        t = self.t
        candidates = []
        for other, (q, at) in self.returned.items():
            if (site == other or q[5] or stamp >= q[2] or at-q[2] > SHORT
                    or not cues or t-at >= 12):
                continue
            candidates.append((int(role in q[:2]), int(q[4]), at, q[2], pair(*q[:2])))
        same = [r for r in self.open.values() if role in r[:2] and r[2] > stamp]
        if not candidates and not same:
            return (0., "unknown", 0, 0)
        if candidates:
            linked, strong, at, start, _ = max(candidates)
            if self.counter > at or any(r[3] > at for r in same):
                return (0., "counter", 0, 0)
            distinct = min(2, sum(1 for x in candidates if x[0] >= linked and
                                   abs(x[3]-start) <= SHORT))
            # Cohort-relevance heuristic. An unrelated return counts less.
            trust = (.64 if linked else .34) + .11*strong + .12*(distinct-1)
            tag = "related" if linked else "other"
            lo = 0
            # A long or dispersed episode can involve several staggered
            # changes. Require corroboration or keep the original timer.
            onset = min(start, self.wave) if self.wave <= at else start
            if at-onset > 24:
                if distinct < 2 or not linked:
                    return (0., "stagger", distinct, 0)
                trust *= .55
        else:
            event = max(same, key=lambda z: z[3])
            strong, start = event[4], event[2]
            distinct = 0
            trust, tag = 0., "duration"
            lo = event[3] - start
        w = self.weights(strong) if learn else PRIOR
        age = t-start
        # A direct match at a different, previously untested old version
        # weakly supports limited scope. Never count repeated readings twice.
        matches = min(2, sum(1 for s, (k, u, v) in self.matched.items()
                             if s != site and k == role and u < start <= v)) if cues else 0
        live = survival(w, age+2) / survival(w, lo)
        score = 1. - live*(1.-trust)*(.82**matches)
        return (score, tag, distinct, matches)

    def release(self, book, before, high, mode):
        candidate, details = [], []
        if not before or not (self.open or self.returned):
            return (), ()
        for s in before:
            k, _, stamp, _ = book[s]
            row = self.evidence(s, k, stamp+1, learn=mode != "prior226",
                                cues=mode != "nocue226")
            value, tag, witnesses, matches = row
            details.append((s, *row))
            threshold = (.71 if high else .65) if witnesses else (.91 if high else .87)
            if value >= threshold:
                # New tests are recorded for both admitted and personally
                # vetoed proposals. A repeated offer replaces the old one.
                self.pending[s] = self.t, tag
                n, bad = self.tests.get(tag, (0., 0.))
                if mode == "ungraded226" or (bad+1.)/(n+5.) <= (.24 if high else .30):
                    candidate.append(s)
        # A same-history embargo changes only execution, not verification.
        return (() if mode == "noopen226" else tuple(candidate)), tuple(details)

    def report(self):
        return dict(tally=self.tally.copy(), weak=self.weights(False), strong=self.weights(True),
                    active=len(self.open), returned=len(self.returned),
                    censored=sum(r[3] > r[2] for r in self.open.values()),
                    unobserved=sum(r[3] == r[2] for r in self.open.values()))
