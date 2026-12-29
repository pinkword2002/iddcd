"""A small competing control for Alpha 217. No simulation or task labels."""
from mind216 import Individual216
from models214 import Competition214


class Rival217(Individual216):
    """Stop using a site briefly unless multiple distinct sites just failed.

    A provisional miss is never a training label for this rule. In particular,
    no observation about an unchosen key or a distant site is imputed.
    """
    HOLD = 18
    MIN_SITES = 3

    def __init__(self, seed=714, *, actor="A", epoch=0, cap=6, budget=2, window=32):
        super().__init__(seed, "mute", actor=actor, epoch=epoch, cap=cap,
                         budget=budget, window=window)

    def _new214(self):
        super()._new214()
        self.models = Competition214("no_models")
        self.recent_misses = {}
        self.last_miss = None
        self.streak = self.spread = self.released = 0

    def _settle_miss(self, site):
        t = self.t
        recent = {s:n for s,n in self.recent_misses.items() if t-n < 16}
        same = site == self.last_miss and site in recent
        self.streak = min(3, self.streak+1) if same else 1
        self.last_miss = site
        recent[site] = t
        self.recent_misses = recent
        shared = len(recent) >= self.MIN_SITES
        self.spread += int(shared)
        if shared and self.streak < 3:
            self.hold.pop(site, None)
            self.released += 1
        else:
            self.hold[site] = t + self.HOLD

    def receive(self, receipt):
        prior = self.reg.closed
        super().receive(receipt)
        if self.locked or self.reg.closed == prior:
            return
        if any(receipt.intake):
            self.recent_misses.clear()
            self.last_miss = None
            self.streak = 0
        else:
            self._settle_miss(receipt.site)

    def explain(self):
        info = super().explain()
        info["version"] = "IDDCD 3.0 Alpha 217 competitor"
        info["rival217"] = dict(hold=self.HOLD, min_sites=self.MIN_SITES,
                                recent=sum(self.t-n < 16 for n in self.recent_misses.values()),
                                spread=self.spread, released=self.released)
        return info
