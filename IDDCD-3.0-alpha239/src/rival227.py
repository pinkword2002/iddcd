"""Challenge policy for IDDCD Alpha 227. Only past paid deliveries enter this code.

A single return to a station's previous unique mode supports the implicated
pair of purposes. Two different returning sites AND two different target
purposes permit a wider exception. This is a heuristic, not an assertion of
independence. Every contradictory switch clears all exceptions.
"""
from mind224 import Individual224
from rival222 import Teacher222
from rival225 import Rival225, attach as _install


class Witness227(Teacher222):
    """A 24/6 timer with a 12-decision exception for supported modal records."""
    def __init__(self):
        super().__init__()
        self.counts = {}
        self.mode = {}
        self.witness = {}

    def observe(self, t, site, old, new):
        super().observe(t, site, old, new)
        if old is not None and old != new:
            if new == self.mode.get(site):
                self.witness[site] = t + 12, old, new
            else:
                self.witness.clear()
        freq = self.counts.setdefault(site, [0] * 5)
        freq[new] += 1
        peak = max(freq)
        self.mode[site] = freq.index(peak) if freq.count(peak) == 1 else None

    def mask(self, t, book):
        held = super().mask(t, book)
        if not held or not self.witness:
            return held
        roles, targets = set(), set()
        for until, old, new in self.witness.values():
            if t < until:
                roles.update((old, new))
                targets.add(new)
        wide = len(targets) >= 2
        return frozenset(s for s in held if
                         book[s][0] != self.mode.get(s) or (not wide and book[s][0] not in roles))


def _new(rule):
    if rule != "witness":
        raise ValueError("unknown Alpha 227 reference")
    return Witness227()


class Rival227(Rival225):
    """Use the unchanged reference adapter with an independent receipt rule."""
    def __init__(self, seed=714, *, stream=None, teacher_steps=1024, rule="witness", **kw):
        self.rule227 = rule
        self.judge225 = _new(rule)
        Individual224.__init__(self, seed, mode="adaptive224", stream=stream,
                               teacher_steps=teacher_steps, **kw)

    def enter(self):
        Individual224.enter(self)
        self.judge225 = _new(self.rule227)

    def freeze(self):
        Individual224.freeze(self)
        self.judge225 = _new(self.rule227)


def attach(agent, rule, events):
    """Private simulation twin. Reconstruct from the complete prefix history."""
    validator = _new(rule)
    history = tuple(events)
    _install(agent, "plain", history)
    for item in history:
        validator.observe(*item)
    agent.__class__ = Rival227
    del agent.rule225
    agent.judge225, agent.rule227 = validator, rule
    return agent
