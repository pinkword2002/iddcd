"""Observed recoveries only. A time discount can reopen a bid, never certify a service."""
from regulator216 import clip

# first / repeat failure, recent evidence for a widespread interruption,
# then (0,12], (12,36], or (36,+inf) steps to the proposed first press.
def key220(k, common, delay):
    return (int(k>1), int(common), 0 if delay<=12 else 1 if delay<=36 else 2)


class Returns220:
    """At most twenty unsettled sites, twelve discounted rate cells and sixty edge ages."""
    def __init__(self):
        self.failed = {}
        self.cells = {}
        self.moves = {}
        self.latest = None
        self.reset_counts()

    def reset_counts(self):
        self.tested = self.returned = self.restored = self.replaced = 0
        self.unknown = self.missed = self.disagreements = self.rechecked = 0
        self.loss = self.base_loss = 0.

    def cell(self, site, press):
        t,k,common,_ = self.failed[site]
        return key220(k, common, press-t)

    def estimate(self, site, press, release, learn=True):
        """Probability-like score, calibrated on *selected* visits, not all opportunities."""
        step,k,common,_ = self.failed[site]
        age = max(0,press-step-1)
        half = (7. if release else 16.) if common else 38.
        scale = min(1.,.42+.28*k)
        penalty = .90*scale*2.**(-age/half)
        if common and release:
            penalty *= .30
        q0 = 1.-penalty
        cell = self.cell(site, press)
        count,credit = self.cells.get(cell,(0.,0.))
        base = (credit+5.*q0)/(count+5.)
        # Old misses cease to suppress a bid indefinitely. Direct evidence alone
        # can restore the factual label, including a changed service function.
        mix = 2.**(-max(0,age-36)/40.) if learn else 0.
        q = clip(q0+(base-q0)*mix,.08,1.)
        return q,q0,cell

    def prepare(self, o, t, act, trial, last_hit):
        # Record both shadow predictions, including in ablations that do not
        # act on one or either of them. A retry keeps the first press forecast.
        if trial:
            return
        self.latest = None
        if act in (4,5) and o.ready and o.site in self.failed:
            up = last_hit>self.failed[o.site][0]
            q,base,key = self.estimate(o.site,t+1,up)
            self.latest = (o.site,t+1,q,base,key)

    def settle(self, t, site, hit, value, prior, event, used):
        """Called after the parent validates a factual completion. No canceled label."""
        old = self.failed.get(site)
        if old is not None:
            if self.latest is None or self.latest[0]!=site or t-self.latest[1] not in (0,1):
                raise RuntimeError("unmatched reattempt")
            _,start,q,prior_q,key = self.latest
            mass,credit = self.cells.get(key,(0.,0.))
            self.cells[key] = (.96*mass+1.,.96*credit+int(hit))
            self.tested += 1
            self.loss += (hit-q)**2
            self.base_loss += (hit-prior_q)**2
            if hit:
                self.returned += 1
                if old[3] is None:
                    self.unknown += 1
                elif value==old[3]:
                    self.restored += 1
                else:
                    self.replaced += 1
            else:
                self.missed += 1
        self.latest = None
        if hit:
            self.failed.pop(site,None)
        else:
            self.failed[site] = (t,event,used=="global",prior)

    def movement(self, net, src, move, now, guard):
        """When two different commands predict the same endpoint, resolve that
        ambiguity by spending the actual action on a less recently tested command.
        No extra graph expansion and no inferred destination replacement.
        """
        if not guard or move not in (1,2,3):
            return move,None
        dst = net.predict(src,move)
        if dst is None:
            return move,None
        oldest = self.moves.get((src,move),now)
        pick = move
        for cmd in (1,2,3):
            if cmd!=move and net.predict(src,cmd)==dst:
                age = self.moves.get((src,cmd),now)
                if age<oldest:
                    pick, oldest = cmd,age
        if pick==move:
            return move,None
        return pick,(move,pick,dst,now-oldest)
