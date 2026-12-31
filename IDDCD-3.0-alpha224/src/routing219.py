"""Reappraise existing bids by useful relief. No new site search, observations or labels."""
from mind218 import Individual218
from regulator216 import clip


class Route219(Individual218):
    """The preview and the active strategy use the same bounded bid set.

    The ordinary policy is explicit, so it can be held fixed during gate ablations.
    """
    settings = (1., 0., 0., 0.)

    def _navigate(self, o, d):
        self._map219 = None
        try:
            return super()._navigate(o, d)
        finally:
            self._map219 = None

    def _relief219(self, o, d, paths, frontier, ranked, local, cache, rates, pressure):
        self._map219 = (frontier,cache,rates,pressure)
        local_factor, renewal, exposure, persistence = self.settings
        if not ranked or self.locked or self.settings==(1.,0.,0.,0.):
            return
        t = self.t
        covered = {cache[s].role for _,s,_,_ in ranked if s is not None}
        missing = max((d[i] for i in range(5) if i not in covered),default=0.)
        unmet = clip((missing-.37)/.43)
        for ix,(v,s,projected,risk) in enumerate(ranked):
            if s is None:
                continue
            station = cache[s]
            j = station.role
            steps = len(paths[s])
            stale = clip((t-station.last_hit-16.)/90.) if j is not None else 1.
            if not steps:
                # A current usable service can cost one step, even with no travel.
                v *= local_factor
            if exposure:
                count,when = self._run217.get(s,(0,t))
                if count:
                    v *= 1.-exposure*min(1.,.42+.28*count)*2.**(-(t-when)/38.)
            if persistence and j is not None:
                # Prefer a known route that actually covers a looming shortfall.
                danger = clip((d[j]+rates[j]*(steps+1)-.43)/.33)
                v *= 1.+persistence*danger*(1.-.7*stale)
            if renewal and unmet:
                # Service labels can have moved. Escape loops in regions that
                # offer nothing for a missing, pressing need.
                unseen = clip((t-self.seen.get(s,t-64))/32.) if steps else 0.
                v += renewal*unmet*(.65*stale+.35*unseen)/(1.+steps)**.85
            ranked[ix] = (v,s,projected,risk)
