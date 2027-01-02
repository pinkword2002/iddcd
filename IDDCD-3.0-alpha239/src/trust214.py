"""Conditional accuracy of B's *report*. No access to B's private state.

The caller supplies one boolean per independently verified, attributable report.
Neither querying a context nor imagining a result advances the filters.
"""
from collections import OrderedDict


class _Context214:
    """Four competing one-step predictors for one observable context."""
    __slots__ = ("n", "hits", "flip", "drift", "weights", "sign", "last", "q")
    prior = (.30, .35, .25, .10)
    grid = (.10, .30, .50, .70, .90)

    def __init__(self):
        self.n = self.hits = self.sign = self.last = 0
        self.flip = self.q = .5
        self.drift = (.2,) * 5
        self.weights = self.prior

    def predictions(self):
        stable = (1 + self.hits) / (2 + self.n)
        switching = .15 + .70 * self.flip
        drift = sum(w * p for w, p in zip(self.drift, self.grid))
        return stable, switching, drift, .5

    def learn(self, correct):
        # Score the predictions made BEFORE receiving this observation. A fixed
        # share returns to each hypothesis so a long stable run cannot lock it in.
        p = self.predictions()
        likelihood = p if correct else tuple(1 - x for x in p)
        scores = tuple(w * x for w, x in zip(self.weights, likelihood))
        z = sum(scores)
        self.weights = tuple(.92 * x / z + .08 * base
                             for x, base in zip(scores, self.prior))
        self.n += 1
        self.hits += correct
        # Bayesian filtering, then transition to the NEXT verified encounter.
        # The two-state model may flip direction. The grid can reset to any
        # level, including chance, without assuming a complete inversion.
        high = self.flip * (.85 if correct else .15) / likelihood[1]
        self.flip = .07 + .86 * high
        hits = tuple(w * (x if correct else 1 - x)
                     for w, x in zip(self.drift, self.grid))
        normalizer = sum(hits)  # explicitly renormalize even after long negative runs
        self.drift = tuple(.04 + .80 * h / normalizer for h in hits)
        self.q = sum(w * x for w, x in zip(self.weights, self.predictions()))

        # Withdraw the old vote close to chance. Either direction needs stronger
        # evidence to acquire authority. Scoring continues during suspension.
        previous = self.sign
        if previous * (self.q - .5) < .04:
            self.sign = 0
        if not self.sign and self.n >= 2 and abs(self.q - .5) >= .12:
            self.sign = 1 if self.q > .5 else -1
        revoked = previous != 0 and self.sign != previous
        reversed_vote = self.sign * self.last == -1
        resumed = previous == 0 and self.sign != 0 and self.sign == self.last
        if self.sign:
            self.last = self.sign
        return revoked, reversed_vote, resumed


class Trust214:
    """Bounded context table. Only verified updates affect replacement order."""
    capacity = 32

    def __init__(self):
        self._contexts = OrderedDict()
        self._updates = self._evictions = 0
        self._revoked = self._reversed = self._resumed = 0

    def prob(self, context):
        """Effective probability B is right for voting. Neutral when suspended."""
        state = self._contexts.get(context)
        return state.q if state is not None and state.sign else .5

    def update(self, context, correct):
        if type(correct) is not bool:
            raise TypeError("requires a verified boolean outcome")
        state = self._contexts.get(context)
        if state is None:
            if len(self._contexts) == self.capacity:
                self._contexts.popitem(last=False)
                self._evictions += 1
            state = self._contexts[context] = _Context214()
        else:
            self._contexts.move_to_end(context)
        revoked, reversed_vote, resumed = state.learn(correct)
        self._updates += 1
        self._revoked += revoked
        self._reversed += reversed_vote
        self._resumed += resumed

    def report(self):
        """Summaries only. No context keys or private attributions are exported."""
        signs = [s.sign for s in self._contexts.values()]
        return dict(updates=self._updates, contexts=len(signs), evictions=self._evictions,
                    positive=signs.count(1), negative=signs.count(-1), neutral=signs.count(0),
                    revoked=self._revoked, reversed=self._reversed, resumed=self._resumed)
