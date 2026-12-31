"""Independent low-memory family for Alpha 221. Only first-hand deliveries can start a lease."""
from mind220 import Individual220

# (temporarily transpose old roles, lifetime in decisions, allow early falsification)
RULES = {
    **{f"swap{h}": (True,h,True) for h in (6,12,24,48)},
    **{f"hide{h}": (False,h,True) for h in (6,12,24)},
    "open12": (True,12,False),
}


class PairRule221(Individual220):
    """One pair, one clock. No extra search, access to another source or forecast votes."""
    def __init__(self, rule, seed=714, *, stream=None, **kwargs):
        self.transpose, self.span, self.refute = RULES[rule]
        super().__init__(seed, stream=stream, **kwargs)
        self.pair = None

    def enter(self):
        super().enter()
        self.pair = None

    def freeze(self):
        super().freeze()
        self.pair = None

    def _observe_pair(self, old, new):
        # Ledger times use the zero-based press index. self.t is the settled step count.
        if self.pair is not None:
            x,y,first = self.pair
            if self.t >= first + self.span:
                self.pair = None
            elif old and old[0] in (x,y) and old[2]+1 < first:
                if new in (x,y):
                    if self.refute and old[0] == new:
                        self.pair = None
                    # Later matches within a putative incident are not new clocks.
                    return
        if old and old[0] != new:
            self.pair = (old[0], new, self.t)

    def receive(self, r):
        old = self.wm.service.get(r.site)
        super().receive(r)
        if not self.locked and any(r.intake):
            self._observe_pair(old, self.wm.service[r.site][0])

    def _temporary_view(self):
        if self.pair is None or self.locked:
            return None
        x,y,first = self.pair
        if self.t >= first + self.span:
            return None
        view = self.wm.service.copy()
        for s,(j,amount,at,support) in view.items():
            if j in (x,y) and at+1 < first:
                # This proposal has no independent evidential weight.
                k = (y if j==x else x) if self.transpose else None
                view[s] = (k,amount,at,support)
        return view

    def _navigate(self, o, d):
        view = self._temporary_view()
        if view is None:
            return super()._navigate(o,d)
        facts = self.wm.service
        self.wm.service = view
        try:
            return super()._navigate(o,d)
        finally:
            self.wm.service = facts
            # Newly compiled hints may use an alternate role. Never keep such a link.
            links = self.near220.get(o.site)
            if links:
                for j,(s,h,t,k) in tuple(links.items()):
                    if t == self.t and facts[s][0] != j:
                        del links[j]
