"""Temporal program induction from a sparse public yes/no channel.

A program is a four-integer expression in an explicit, deliberately small
hypothesis class. Training uses the same suggestions as the 222 predicates.
The second chronological block validates that expression. Only subsequent
personal outcomes can give a program continuing influence over decisions.
No external module, future, station identity or raw example is in the result.
"""
from rights223 import E, A, P, D, G, ALL

SPANS = (8, 12, 16, 24, 32, 48)
TAILS = (-1, 0, 3, 6, 12)     # -1 means no shortening
SCOPES = ("out", "in", "both", "all")
GRAMMAR = tuple((scope, renew, span, tail)
                for scope in range(len(SCOPES)) for renew in (0, 1)
                for span in SPANS for tail in TAILS if tail < span)
LIMIT = max(SPANS)


def f1(n, proposed, matched):
    return 2 * matched / (n + proposed) if n + proposed else 0.


class Clause226:
    """Hold a version predating a role-specific episode, never a new receipt."""
    __slots__ = ("expr", "start", "due", "offered", "matched")

    def __init__(self, expr):
        self.expr = expr
        self.start = [0]*5
        self.due = [0]*5
        self.offered = self.matched = 0

    def mark(self, t, prev, old, new):
        scope, renew, span, tail = self.expr
        if old == new:
            if tail >= 0 and self.start[old] > prev:
                self.due[old] = min(self.due[old], t + tail)
            return
        roles = ((old,), (new,), (old, new), range(5))[scope]
        for k in roles:
            if renew or self.due[k] <= t or prev >= self.start[k]:
                self.start[k] = t
            self.due[k] = t + span

    def hides(self, t, k, stamp):
        return stamp < self.start[k] and t < self.due[k]

    def score(self, t, records):
        if t >= max(self.due):
            return
        for k, stamp, y in records:
            if t < self.due[k] and stamp < self.start[k]:
                self.offered += 1
                self.matched += y

    def mask(self, t, book, lens):
        if t >= max(self.due):
            return ()
        return tuple(s for s, (k, _, stamp, _) in book.items()
                     if s not in lens and self.hides(t, k, stamp+1))


class Induction226:
    """One optional, revocable graph node with a separate temporal language."""
    def __init__(self, cut):
        self.split = cut * 5 // 8
        self.search = [Clause226(expr) for expr in GRAMMAR] if self.split else []
        self.chosen = None
        self.book = {}  # public successful receipt order, cleared on withdrawal
        self.fit = self.holdout = self.labels = self.ties = 0
        self.train = self.valid = 0.
        self.sealed = self.live = False
        self.cap = ALL
        self.last_switch = -1000
        self.sites = set()
        self.n = self.y = 0.
        self.checked = self.correct = self.grants = self.revoked = 0
        self.rights = 0
        self.stats = dict.fromkeys(("present", "qualified", "proposals", "used",
                                    "held", "proposed", "suppressed", "opposed"), 0)

    def add(self, t, labels):
        """No extra black-box query. Labels already include sham permutations."""
        if not (self.search or self.chosen) or self.sealed:
            return
        if len(labels) != len(self.book):
            raise RuntimeError("suggestion alignment")
        rows = [(k, u, y) for (k, u), y in zip(self.book.values(), labels, strict=True)]
        self.labels += len(rows)
        if self.search:
            self.fit += sum(labels)
            for node in self.search:
                node.score(t, rows)
        else:
            self.holdout += sum(labels)
            self.chosen.score(t, rows)

    def select(self):
        """Fit once. Penalize unnecessary tests and prefer the shorter hold on ties."""
        if not self.search:
            return
        def mismatch(rule):
            return self.fit + rule.offered - 2*rule.matched
        def key(rule):
            scope, renew, span, tail = rule.expr
            size = (tail != -1) + (not renew) + (scope == 2)
            return mismatch(rule), size, span, tail, scope, renew
        winner = min(self.search, key=key)
        self.ties = sum(mismatch(n) == mismatch(winner) for n in self.search)
        self.search.clear()
        self.train = f1(self.fit, winner.offered, winner.matched)
        if self.fit >= 8 and self.train >= .80 and self.cap & E:
            self.chosen = winner
            winner.offered = winner.matched = 0

    def finish(self, ok):
        """Rejection never admits a rule, including truncated demonstration blocks."""
        self.search.clear()
        self.book.clear()
        self.sealed = True
        r = self.chosen
        if r is None:
            return
        self.valid = f1(self.holdout, r.offered, r.matched)
        if not ok or self.holdout < 4 or self.valid < .70:
            self.chosen = None
            self.live = False
            self.rights = 0
        else:
            self.rights = E
            self._refresh()

    def _refresh(self):
        # A personal check on a proposed hide asks if an old record changed.
        # This is not a return estimate for the action that would have used it.
        if not self.sealed or self.chosen is None:
            return
        p = self.confidence()
        if self.live and p < .38:
            self.live = False
            self.revoked += 1
        if not self.live and len(self.sites) >= 2 and self.checked >= 4 and p >= .50:
            self.live = True
            self.grants += 1

    def confidence(self):
        return (self.y + 1.) / (self.n + 2.)

    def receive(self, t, site, old, new, stamp):
        if not self.sealed and (self.search or self.chosen):
            self.book[site] = (new, t)
        if old is None:
            return
        r = self.chosen
        if r is not None and r.hides(t-1, old, stamp):
            # PRE-update prediction. Never reward a rule with its own suggestion.
            self.checked += 1
            self.correct += int(old != new)
            self.n = .94*self.n + 1.
            self.y = .94*self.y + int(old != new)
            if len(self.sites) < 2:
                self.sites.add(site)
            self._refresh()
        if old != new:
            self.last_switch = t
        if t - self.last_switch <= LIMIT:
            if r is not None:
                r.mark(t, stamp, old, new)
            for node in self.search:
                node.mark(t, stamp, old, new)

    def restrict(self, mask):
        if type(mask) is not int or not 0 <= mask <= ALL:
            raise ValueError("expected five-bit authority ceiling")
        self.cap = mask
        self.rights = 0
        if not mask & E:
            self.finish(False)

    def propose(self, t, book, lens, high, disabled, growth, mode):
        """E/A/P precede D. G allows a release variant of the learned program."""
        self.rights = 0
        if not self.sealed or self.chosen is None or not self.cap & E:
            return ()
        self.stats["present"] += 1
        self.stats["qualified"] += int(self.live)
        self.rights = E
        if growth and self.cap & G:
            self.rights |= G
        if not self.cap & A or t - self.last_switch >= 64:
            return ()
        self.rights |= A
        if not self.cap & P:
            return ()
        self.rights |= P
        proposal = self.chosen.mask(t, book, lens)
        self.stats["proposals"] += 1
        self.stats["proposed"] += len(proposal)
        safe = self.live and (not high or self.confidence() >= .50)
        admissible = mode != "mute226" and (proposal or mode != "nonempty226")
        if (safe or mode == "unrated226") and self.cap & D and not disabled and admissible:
            self.rights |= D
            self.stats["used"] += 1
            self.stats["held"] += len(proposal)
        else:
            self.stats["suppressed"] += 1
        return proposal

    def report(self):
        expr = self.chosen.expr if self.chosen else None
        return dict(expr=expr, train=self.train, valid=self.valid, ties=self.ties,
                    positive=self.fit, confirm=self.holdout, labels=self.labels,
                    confidence=self.confidence(), checked=self.checked, correct=self.correct,
                    grants=self.grants, revoked=self.revoked, live=self.live, sealed=self.sealed,
                    candidates=len(self.search), cap=self.cap, rights=self.rights,
                    counts=self.stats.copy())
