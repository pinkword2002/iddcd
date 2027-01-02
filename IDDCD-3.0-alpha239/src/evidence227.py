"""Three distinct quantities: first return, version reliability and persistence.

Only the observation clock, successful receipts, and current versioned records
enter this module. No world, evaluator label, unsampled outcome or teacher.
"""
from collections import deque
from hazard226 import Empirical, CAP, estimate
from recovery226 import Duration226, HORIZONS, survival
from prev212 import SITES212

INDEX = {s:i for i,s in enumerate(SITES212)}
REVIEW = (4, 12, 48)
PERSIST = (1, 12, 48)


def trim(x):
    return max(.01,min(.99,x))


class Evidence227(Duration226):
    """Align observation clocks even when a close is observed early.

    Native and empirical learners train on intervals of equal final age.
    A fresh receipt updates current evidence without letting early closures
    dominate the learned survival curve. Mixed episodes remain marked.
    """
    def __init__(self, origin=0):
        super().__init__()
        self.t = origin
        self.emp = Empirical()
        self.emp.t = origin
        self.later = deque()
        self.cohorts = {}
        self.audit = {}
        self.last_key = {}
        self.fits = {}
        self.matured = [0]*3
        self.missing = [0]*3
        self.enrolled = 0

    def _learn(self, ep, end=None):
        if end is not None:
            self.later.append((ep,end))
        else:
            super()._learn(ep,None)

    def advance(self, t):
        # Called once even on ticks without a successful delivery.
        if t != self.t+1:
            raise ValueError("nonconsecutive evidence")
        # Teach neither learner from an early close before age 145.
        super().advance(t)
        if self.later:
            ready = sorted((row for row in self.later if t-row[0][2]>CAP),
                           key=lambda x:x[0][2])
            if ready:
                self.later = deque(row for row in self.later if t-row[0][2]<=CAP)
                for ep,end in ready:
                    super()._learn(ep,end)

    def complete(self, t, event=None):
        """Called after the inherited duration state has consumed this receipt."""
        if self.t != t or self.emp.t != t-1:
            raise ValueError("unaligned evidence")
        self.emp.tick(None if event is None else (INDEX[event[0]],event[2]))
        if event:
            s,old,new = event
            if old is not None and old != new:
                self.cohorts[old] = self.cohorts[new] = t,s,old,new
            # A version ceases to be the current factual version on a new hit.
            # Its first subsequent grade stays pending until scheduled maturity.
            key = self.last_key.pop(s,None)
            if key in self.audit:
                row = self.audit[key]
                if key[1]!=old or row[2] is not None:
                    raise RuntimeError("different version was tested")
                row[2] = (t, int(old==new))
        for key, row in tuple(self.audit.items()):
            start,cell,seen = row
            age = t - start
            if age not in REVIEW:
                continue
            i = REVIEW.index(age)
            if seen is not None and (REVIEW[i-1] if i else 0) < seen[0]-start <= age:
                n,y = self.fits.get((i,*cell),(0.,0.))
                self.fits[i,*cell] = (.955*n+1, .955*y+seen[1])
                self.matured[i] += 1
            else:
                self.missing[i] += 1
            if age == REVIEW[-1]:
                del self.audit[key]
                # Keep last_key until the factual version changes. No re-entry
                # for the same version merely because 48 ticks have passed.
        if len(self.audit)>68 or len(self.later)>CAP+1:
            raise RuntimeError("evidence buffer exceeded")

    def curves(self, s, horizons=HORIZONS):
        ep = self.open[s]
        age = self.t-ep[2]
        if age+max(horizons)>CAP:
            raise ValueError("forecast exceeds common follow-up")
        native = self.forecast(s,horizons)
        empirical = self.emp.predict(INDEX[s],horizons)
        return native,empirical

    def _remaining(self, k, stamp, emp):
        """Working probability of a still active related change tomorrow.
        Do not substitute a site's first-return anchor for its current role.
        """
        hit = self.cohorts.get(k)
        if not hit or hit[0] <= stamp or self.t-hit[0]>=CAP:
            return .35
        at,s,old,new = hit
        ep = self.open.get(s)
        if ep and ep[2]==at and ep[:2]==(old,new):
            native,empirical = self.curves(s,(1,))
            return .25*native[0]+.75*empirical[0] if emp else native[0]
        age = self.t-at
        strong = self.last[s][2]>=2
        native = survival(self.weights(strong),age+1)
        if not emp:
            return native
        aligned = self.emp.book[INDEX[s]][0] == old
        if self.emp.curves[aligned] is None:
            self.emp.curves[aligned] = estimate(self.emp.samples[aligned])
        return .25*native+.75*self.emp.curves[aligned][age+1]

    def assess(self, s, record, anchors, *, alarm=0, emp=True, enroll=False):
        """Read pre-action information. Return current/12/48 working scores.

        The interval grade is the FIRST re-observed role in one delay band,
        not a witness of continuous correctness. The persistence discount is a
        hypothesis to test against held-out physical histories, not a label.
        """
        k,_,stamp0,_=record
        stamp = stamp0+1
        key = (s,k,stamp)
        if self.last.get(s,())[:2] != (k,stamp):
            raise ValueError("stale record submitted")
        witness,roles,age,paired,returned = anchors.witness(self.t,s,k)
        original = next(((x,y) for clock,x,y in reversed(anchors.switch_history)
                         if clock==alarm),None) if alarm else None
        same_pair = None if not roles or not original else set(roles)==set(original)
        fresh = bool(returned and age<24 and witness!=s and self.t-age>stamp)
        later = bool(same_pair and fresh and self.t-age>alarm)
        related = bool(fresh and paired and self.t-age>alarm)
        modal = anchors.modal.get(s)==k
        ep = self.open.get(s)
        mixed = bool(ep and ep[5])
        cue = (2 if later else 1 if fresh else 0)
        cell = (cue,modal,mixed)
        if enroll and self.last_key.get(s)!=key:
            self.enrolled += 1
            self.last_key[s]=key
            self.audit[key]=[self.t,cell,None]
        # One source per site; several aligned sites may describe one shock.
        peers = set()
        for other,(back,end) in self.returned.items():
            if other!=s and not back[5] and end>stamp and k in back[:2]:
                peers.add(other)
        # A shared cause cannot buy a fresh independent likelihood factor.
        start = self._remaining(k,stamp,emp)
        cost = (.58 if modal else .80)*start
        prior = (1-cost) if modal else (.85-cost)
        if cue==2:
            prior = .75*prior+.25*.92
        if peers:
            prior = .90*prior+.10*.91
        if mixed:
            prior *= .75
        prior = trim(prior)
        point = []
        support = []
        for j in range(3):
            n,y = self.fits.get((j,*cell),(0.,0.))
            # An absence of rechecks contributes zero successes AND failures.
            point.append((4*prior+y)/(4+n))
            support.append(n)
        # Future stability is a stronger statement than a recheck at one date.
        # Shrink monotonically, never increase on an unobserved future.
        short = min(point[0],point[1])*(.95 if related else .89)
        long = min(short,point[2])*(.77 if not mixed else .56)
        return dict(version=key, peer=witness, pair=roles, age=age, same=paired,
                    alarm=alarm, fresh=fresh, later_pair=later, initial_pair=original, same_pair=same_pair,
                    modal=modal, support=tuple(support), peers=len(peers),
                    mixed=mixed, first_active=start, score=tuple(point),
                    persistent=(point[0],short,long))

    def summary227(self):
        return dict(enrolled=self.enrolled, matured=tuple(self.matured), missing=tuple(self.missing),
                    waiting=len(self.audit), curves=tuple(len(x) for x in self.emp.samples),
                    delayed=len(self.later), closed=self.emp.closed,
                    right=self.emp.right, silent=self.emp.silent)
