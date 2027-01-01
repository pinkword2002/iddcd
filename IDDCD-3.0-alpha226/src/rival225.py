"""A local, receipt-only challenger and two matched-history reference policies.

Use only past successful deliveries.  A disputed role is reviewed once per
distinct rechecked site.  The views below never edit the factual service book,
the neighbouring record, or the existing 221 lens.  No calendar is imported.
"""
from mind221 import Individual221
from mind224 import Individual224
from rival222 import Teacher222

SPAN = 32
RULES = ("local", "timer", "plain")


class Quorum225:
    """Suspend stale records until the distinct matching witnesses catch up.

    State per role: first detected switch, expiration and signed count.  A station's first successful delivery after the boundary consumes
    its pre-boundary record; subsequent repeats cannot add supporting votes.
    A new contradiction for a post-boundary record starts another cohort.
    The finite expiry is a fallback when there is no opportunity to recheck.
    """
    def __init__(self):
        self.last = {}
        self.cut = [0] * 5
        self.until = [0] * 5
        self.balance = [0] * 5

    def observe(self, t, site, old, new):
        prev = self.last.get(site, 0)
        self.last[site] = t
        if old is None:
            return
        if old == new:
            if prev < self.cut[old] and t < self.until[old]:
                self.balance[old] -= 1
                if not self.balance[old]:
                    self.until[old] = t
            return
        for k in (old, new):
            if t >= self.until[k] or prev >= self.cut[k]:
                self.cut[k] = t
                self.balance[k] = 0
            self.balance[k] += 1
            self.until[k] = t + SPAN

    def mask(self, t, book):
        """One-based receipt time corresponds to stored time + 1."""
        return frozenset(s for s, (k, _, stamp, _) in book.items()
                         if t < self.until[k] and stamp + 1 < self.cut[k])


def _new(rule):
    if rule not in RULES:
        raise ValueError("unknown comparison rule")
    return {"local": Quorum225, "timer": Teacher222, "plain": lambda: None}[rule]()


class Rival225(Individual224):
    """Identical prefix, then replace the extra navigation votes with one rule.

    The always-available timer is the published Teacher222 algorithm, not
    demonstration labels or access to an external policy after the cut.
    """
    def __init__(self, seed=714, *, stream=None, teacher_steps=1024, rule="local", **kw):
        self.rule225 = rule
        self.judge225 = _new(rule)
        super().__init__(seed, mode="adaptive224", stream=stream,
                         teacher_steps=teacher_steps, **kw)

    def enter(self):
        super().enter()
        self.judge225 = _new(self.rule225)

    def freeze(self):
        super().freeze()
        self.judge225 = _new(self.rule225)

    def receive(self, r):
        site = self.pending[0].site if self.pending else None
        previous = self.wm.service.get(site)
        super().receive(r)
        if not self.locked and self.judge225 is not None and any(r.intake):
            self.judge225.observe(self.t, site, previous[0] if previous else None,
                                  self.wm.service[site][0])

    def _navigate(self, o, d):
        if self.t < self.teacher_steps or self.locked:
            return super()._navigate(o, d)
        graph = self.network222
        if self.teacher222 is not None or graph.block is not None or graph.delayed:
            raise RuntimeError("reference requires a clean post-demonstration boundary")
        graph.disabled = True
        book = self.wm.service
        lens = self.planning_view()
        # Keep all graph feedback on a shadow path. No vote enters planning.
        graph.prepare(self.t, book, lens, d, self.t + 1)
        proposed = self.judge225.mask(self.t, book) if self.judge225 is not None else ()
        hidden = tuple(s for s in book if s in proposed and s not in lens)
        self._before222 = None
        self._report222 = dict(start=self.t+1, decisions=(), mask=hidden)
        self._book224 = book
        if hidden:
            view = book.copy()
            for s in hidden:
                view[s] = (None, *book[s][1:])
            self.wm.service = view
        try:
            action = Individual221._navigate(self, o, d)
            if lens != self._lens221 or graph.opened is not None:
                raise RuntimeError("changed local inference or unauthorized vote")
            return action
        finally:
            self.wm.service = book
            self._book224 = None


def attach(agent, rule, events):
    """Rebuild the comparator from prefix deliveries and take over the copy.

    events contains (completed step, site, prior role or None, delivered role)
    for every successful intake in chronological order.  Supply a private
    Individual224 copy at the end of the common prefix.  Mutates that copy.
    """
    if (type(agent) is not Individual224 or agent.mode224 != "adaptive224"
            or agent.t != agent.teacher_steps or agent.locked or agent.pending is not None
            or agent.teacher222 is not None or agent.network222.examples
            or agent.network222.block is not None or agent.network222.delayed):
        raise ValueError("expected a detached, unmodified Alpha 224 prefix")
    judge = _new(rule)
    last = {}
    clock = count = 0
    for t, site, old, new in events:
        if (type(t) is not int or not clock < t <= agent.t
                or last.get(site, (None, 0))[0] != old
                or type(new) is not int or not 0 <= new < 5):
            raise ValueError("inconsistent delivery history")
        count += 1
        clock = t
        last[site] = new, t
        if judge is not None:
            judge.observe(t, site, old, new)
    if (count != agent.network222.stats["teacher_receipts"]
            or last != {s: (v[0], v[2]+1) for s, v in agent.wm.service.items()}):
        raise ValueError("incomplete observed delivery history")
    agent.__class__ = Rival225
    agent.rule225, agent.judge225 = rule, judge
    return agent
