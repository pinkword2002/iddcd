"""Alpha 219 fixed control. Prefer trying a real service to buying a reading.

The inherited planner can try the other key if the site remains ready. There
is no claim that a real press dominates measurement in a changing world.
"""
from rival218 import Rival218


class Rival219(Rival218):
    """No special detour, no episodic retrieval, no paid reading."""
    REUSE = True
    LOCAL_WEIGHT = 1.75
    PAUSE = 12

    def _choose_key(self, o, d, can):
        old = self.scope.direct.get(o.site)
        retry = self.provisional and self.provisional[0] == o.site
        if self.REUSE and old and o.meter is None and not retry:
            bit = old[1] - 1
            strength = .5 + .485 * 2.**(-(self.t - old[2])/92.)
            return 4 + bit, dict(route="familiar", kind="skill", p=strength,
                                 bit=bit, sources=["skill"])
        return super()._choose_key(o, d, False)

    def explain(self):
        out = super().explain()
        out.update(version="IDDCD 3.0 Alpha 219 competitor",
                   rival219=dict(reuse=self.REUSE, buy=False))
        return out
