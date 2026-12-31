"""Competing 215-derived controller: prequential time/attribute arbitration.

No simulator access, episode retrieval, named environment, known shift times or
test-horizon information.  Navigation parameters are fixed before evaluation.
"""
from __future__ import annotations
from mind215 import Individual215
from models214 import Competition214, _loss214


class Rate216(Competition214):
    """Replace fitted candidate trees with four fixed discounted frequencies."""

    def __init__(self):
        super().__init__("no_models")
        self.fast = .25
        self.by_field = [{}, {}, {}]
        self.edge = [0.0]*3
        self.axis = None
        self.changes = self.spatial = 0

    def _group(self, field, level):
        bad, count, at = self.by_field[field].get(level, (0., 0., self.n))
        decay = .94 ** (self.n-at)
        return decay*bad, decay*count

    def estimate(self, field, level):
        bad, count = self._group(field, level)
        return (bad + 1.) / (count + 3.)

    def predict(self, x):
        if self.axis is None:
            return self.fast
        return self.estimate(self.axis, x[self.axis])

    def update(self, x, failed):
        if type(failed) is not bool:
            raise TypeError("expected confirmed first-press outcome")
        y = int(failed)
        # Score the forecast that was available before receipt, with the old clock.
        # The parent class's cumulative diagnostic would advance n first.
        self.control_loss += _loss214(self.baseline(), y)
        self.loss += _loss214(self.predict(x), y)
        temporal_error = (self.fast-y)**2
        for j, level in enumerate(x[:3]):
            spatial_error = (self.estimate(j, level)-y)**2
            self.edge[j] = .96*self.edge[j] + temporal_error - spatial_error
        self.n += 1
        self.mass = .963*self.mass + y
        self.total = .963*self.total + 1.
        self.fast = max(1e-12, min(1.-1e-12, .68*self.fast + .32*y))
        for j, level in enumerate(x[:3]):
            bad, count = self._group(j, level)
            self.by_field[j][level] = (bad+y, count+1., self.n)
        winner = max(range(3), key=self.edge.__getitem__)
        next_axis = winner if self.edge[winner] > .65 else None
        self.changes += int(next_axis != self.axis)
        self.spatial += int(next_axis is not None)
        self.axis = next_axis

    def report(self):
        return dict(**super().report(), axis=self.axis, advantage=tuple(self.edge),
                    temporal=self.fast, spatial_wins=self.spatial, switches=self.changes)


class Rival216(Individual215):
    """Same resource bounds, commitments and key inference as Alpha 215."""

    def __init__(self, seed=714, *, actor="A", epoch=0):
        super().__init__(seed, mode="base", actor=actor, epoch=epoch)

    def _new214(self):
        super()._new214()
        self.models = Rate216()
        self.releases = 0

    def _offer_risk(self, site, role, risk):
        # Avoid uniformly discounting all known destinations against the frontier.
        # Only the planning penalty is capped. The forecast is scored unaltered.
        return min(risk, .15) if self.models.axis is None else risk

    def receive(self, receipt):
        before = self.backoffs
        super().receive(receipt)
        if self.backoffs > before and self.models.axis is None:
            self.hold.pop(receipt.site, None)
            self.releases += 1

    def explain(self):
        info = super().explain()
        info["version"] = "IDDCD 3.0 Alpha 216 competitor"
        info["rival216"] = {"released_holds": self.releases, "axis": self.models.axis}
        return info
