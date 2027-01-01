"""Fixed return penalty and fixed expiry. No access to the evaluation context."""
from rival219 import Rival219


class Rival220(Rival219):
    """Favor a useful local service. Avoid promptly walking back along a route.

    The first hop is already in the bounded public route snapshot. No graph
    traversal, lookup, or second forecast for the destination is needed.
    """
    PAUSE = 12
    LOCAL_WEIGHT = 1.3
    RETURN_COST = .45
    HALF_LIFE = 3.

    def __init__(self, seed=714, *, stream=None, **kwargs):
        # Account for the same physical charges. We never draw an assignment coin.
        super().__init__(seed, **kwargs)

    def _discount(self, station):
        last = self.seen.get(station)
        if last is None:
            return 1.
        age = max(0, self.t - last - 1)
        return 1. - self.RETURN_COST * 2. ** (-age / self.HALF_LIFE)

    def _redirect217(self, o, d, paths, ranked, local):
        super()._redirect217(o, d, paths, ranked, local)
        first = {path[0]: site for site, path in paths.items() if len(path) == 1}
        for i, (value, site, state, risk) in enumerate(ranked):
            if site is None or site == o.site:
                continue
            station = first[paths[site][0]]
            ranked[i] = value * self._discount(station), site, state, risk
        return None

    def explain(self):
        v = super().explain()
        v.update(version="IDDCD 3.0 Alpha 220 competitor",
                 rival220=dict(pause=self.PAUSE, local_weight=self.LOCAL_WEIGHT,
                               return_cost=self.RETURN_COST, half_life=self.HALF_LIFE))
        return v
