"""A revocable statement about failure *extent*, never the identity of its cause."""
from collections import deque
from math import exp
from prev212 import _site212


class Scope217:
    """One completed opportunity per report. A station has at most one current vote.

    No attempt to infer the correctness of the other key or of the person B.
    A recent successful visit contradicts simultaneous universal blockage.
    It cannot rule out common intermittent degradation.
    """
    LOOKBACK = 18

    def __init__(self):
        self.events = deque(maxlen=self.LOOKBACK)
        self.clock = self.n = self.reversals = self.cleared = 0
        self.latest = None
        self.changes = deque(maxlen=12)

    def report(self, t, site):
        if type(t) is not int or t < self.clock or not _site212(site):
            raise ValueError("expected a current time and valid public site")
        tail = {}
        for k, s, failed in self.events:
            if t-k < self.LOOKBACK:
                tail[s] = (k, failed)
        misses = [(k,s) for s,(k,bad) in tail.items() if bad]
        hits = [(k,s) for s,(k,bad) in tail.items() if not bad]
        anchor = max(misses, default=(None, None))
        p = .5
        witnesses = []
        label = "clear" if hits else "unknown"
        if misses:
            # Evidence before the last success is no longer counted toward
            # an uninterrupted common outage. Age limits temporal aliasing.
            k0, origin = anchor
            last_hit = max((k for k,_ in hits), default=-1)
            log_odds = 0.
            for station,(k,failed) in tail.items():
                if station == origin:
                    continue
                reliability = 2.**(-(t-k)/11.)
                if failed:
                    if k < last_hit:
                        continue
                    weight = 1.47 * reliability
                elif k > k0:
                    weight = -1.96 * reliability
                else:
                    weight = -.55 * reliability
                log_odds += weight
                witnesses.append((k,station,failed))
            p = 1./(1.+exp(-max(-2.75,min(2.75,log_odds))))
            label = "global" if p>=.72 else "local" if p<=.32 else "unknown"
        return dict(p_global=p,label=label,anchor=anchor[1],at=anchor[0],
                    failed_sites=len(misses),witnesses=tuple(sorted(witnesses)),
                    support=tuple(sorted(k for k,_ in misses)),observed=len(tail))

    def observe(self,t,site,failed):
        if (type(t) is not int or t<=self.clock or not _site212(site)
            or type(failed) is not bool):
            raise ValueError("a new, fully settled binary service outcome is required")
        before = self.report(t,site)
        self.events.append((t,site,failed))
        self.clock = t
        self.n += 1
        now = self.report(t,site)
        a,b = before["label"],now["label"]
        self.latest = dict(at=t,site=site,failed=failed,before=a,after=b,
                           prior=before["p_global"],current=now["p_global"])
        if a != b:
            self.changes.append((t,a,b))
            self.reversals += int({a,b}=={"local","global"})
            self.cleared += int(b=="clear" and before["at"] is not None)
        return now
