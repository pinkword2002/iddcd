"""Receipt-only challenger. Reuse Alpha 225's common navigation adapter.

The station anchor is its unique *past* most frequently delivered purpose.
This is a working hypothesis about the station, never the simulator's map.
"""
from mind224 import Individual224
from rival222 import Teacher222
from rival225 import Rival225, attach as _attach225

RULES = ("anchor",)


class Anchor226(Teacher222):
    """Amend the published 24/6 timer with one reversible exception.

    A switch back to a station's prior unique mode permits all records that
    agree with their own station's mode for 12 decisions. A switch in any
    other direction cancels this exception. Confirmation without a switch
    cannot extend it. The underlying timer keeps running in either case.
    """
    def __init__(self):
        super().__init__()
        self.counts = {}
        self.anchor = {}
        self.until = 0

    def observe(self, t, site, old, new):
        super().observe(t, site, old, new)
        if old is not None and old != new:
            self.until = t + 12 if new == self.anchor.get(site) else 0
        tally = self.counts.setdefault(site, [0] * 5)
        tally[new] += 1
        highest = max(tally)
        self.anchor[site] = tally.index(highest) if tally.count(highest) == 1 else None

    def mask(self, t, book):
        proposed = super().mask(t, book)
        if t >= self.until:
            return proposed
        return frozenset(s for s in proposed if book[s][0] != self.anchor.get(s))


def _new(rule):
    if rule not in RULES:
        raise ValueError("unknown Alpha 226 competitor")
    return Anchor226()


class Rival226(Rival225):
    """Run from birth using only the ordinary post-receipt adapter of 225."""
    def __init__(self, seed=714, *, stream=None, teacher_steps=1024, rule="anchor", **kw):
        self.rule226 = rule
        self.judge225 = _new(rule)
        Individual224.__init__(self, seed, mode="adaptive224", stream=stream,
                               teacher_steps=teacher_steps, **kw)

    def enter(self):
        Individual224.enter(self)
        self.judge225 = _new(self.rule226)

    def freeze(self):
        Individual224.freeze(self)
        self.judge225 = _new(self.rule226)


def attach(agent, rule, events):
    """Take over a private 224 prefix with ordered (step, site, old, new) hits."""
    judge = _new(rule)
    history = tuple(events)
    # Validate timing, prior roles, final ledger and paid receipt count first.
    _attach225(agent, "plain", history)
    for item in history:
        judge.observe(*item)
    agent.__class__ = Rival226
    del agent.rule225
    agent.rule226, agent.judge225 = rule, judge
    return agent
