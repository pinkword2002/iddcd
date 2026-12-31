"""Alpha 222 external competitor. The teacher has only settled delivery events.

Independent expiring alarms for each role. A repeated discrepancy about records
older than the first alarm does not disqualify receipts obtained since that alarm.
Only the navigation view can hide an old role. Never replace it with a guess.
"""
from mind220 import Individual220


class Teacher222:
    span = 24
    tail = 6

    def __init__(self):
        self.begin = [0] * 5
        self.end = [0] * 5
        self.last = {}

    def observe(self, t, site, old, new):
        """One call per actual intake. t counts completed steps, starting at 1."""
        at = self.last.get(site, 0)
        self.last[site] = t
        if old is None:
            return
        if old == new:
            # A genuinely old record was still correct elsewhere. Release only
            # that role sooner. Re-reading a post-alarm receipt is not a test.
            if at < self.begin[old] and t < self.end[old]:
                self.end[old] = min(self.end[old], t + self.tail)
            return
        for role in (old, new):
            if t >= self.end[role] or at >= self.begin[role]:
                self.begin[role] = t
            self.end[role] = t + self.span

    def mask(self, t, book):
        """No state change. book[site][2] indexes completed receipts from zero."""
        if t >= max(self.end):
            return frozenset()
        return frozenset(s for s, record in book.items()
                         if t < self.end[record[0]] and record[2] + 1 < self.begin[record[0]])


class Rival222(Individual220):
    """Use the black-box teacher in the same controller and budget as local."""
    def __init__(self, seed=714, *, stream=None, **kw):
        super().__init__(seed, stream=stream, **kw)
        self.teacher = Teacher222()

    def enter(self):
        super().enter()
        self.teacher = Teacher222()

    def freeze(self):
        super().freeze()
        self.teacher = Teacher222()

    def receive(self, r):
        old = self.wm.service.get(r.site)
        super().receive(r)
        if not self.locked and any(r.intake):
            new = self.wm.service[r.site][0]
            self.teacher.observe(self.t, r.site, old[0] if old else None, new)

    def _navigate(self, o, d):
        book = self.wm.service
        hidden = self.teacher.mask(self.t, book) if not self.locked else ()
        if not hidden:
            return super()._navigate(o, d)
        view = book.copy()
        for s in hidden:
            view[s] = (None, *book[s][1:])
        self.wm.service = view
        try:
            return super()._navigate(o, d)
        finally:
            self.wm.service = book
