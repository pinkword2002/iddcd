"""Predecision planning contrast and a bounded, receipt-only microtrial.

Scores are in severe steps saved over a twelve-step reference window. The
first-service approximation knows no counterfactual. Randomized corrections
use the actions actually executed. A preview has no access to the simulator.
"""
from collections import deque
from random import Random
from routes224 import preview
from world213 import _routes213


def clipped(x, bound):
    return max(-bound, min(x,bound))


class Prices227:
    """One transient assessment. Cap the number of planning prefixes at four."""
    def __init__(self, a, o, gaps, lens, scores):
        self.a, self.o, self.gaps = a,o,gaps
        self.lens, self.scores = lens,scores
        self.views = {}
        self.paths = None
        self.n = self.stops = 0

    def _plan(self, mask):
        key = frozenset(mask)
        if key not in self.views:
            if self.n>=4:
                return None
            self.n += 1
            q = preview(self.a, self.o, self.gaps, mask)
            if q is None:
                self.stops += 1
                self.views[key] = None
            else:
                # A local press/measurement is left unresolved, never guessed.
                cmd, dest = q[0][0], q[1]
                self.views[key] = (-1 if cmd is None else cmd, dest)
        return self.views[key]

    def accessible(self, site):
        if self.paths is None:
            self.paths = _routes213(self.a.net, self.o.site, self.a.cap)[0]
        return 1./(1.+len(self.paths[site])) if site in self.paths else 0.

    def _gain(self, destination):
        """Expected severe ticks averted by one service, allowing later travel.
        No additional service is imputed on either path. Ignore benefits beyond
        the first twelve ticks and discount highly contingent distant effects.
        """
        a, d = self.a,self.gaps
        record = a.wm.service.get(destination)
        if not record:
            return 0.
        if self.paths is None:
            self.paths = _routes213(a.net,self.o.site,a.cap)[0]
        if destination not in self.paths:
            return 0.
        h = 1+len(self.paths[destination])
        j,y = record[:2]
        q = self.scores.get(destination)
        p = q["persistent"][0] if q else .82
        if destination in self.lens:
            actual,alt,diff,show,_ = self.lens[destination]
            p = diff if show==alt else 1-diff
            j = show
        if j is None:
            p = 0.
        rates = [r+c for r,c in zip(a.goals.forecast(),a.cost220,strict=True)]
        out = 0.
        for u in range(h,13):
            predicted = [v+u*r for v,r in zip(d,rates,strict=True)]
            heavy = [i for i,v in enumerate(predicted) if v>=.75]
            if len(heavy)!=1:
                continue
            k = heavy[0]
            if predicted[k]-y >= .75:
                continue
            share = .2 if j is None else (p if k==j else (1.-p)*.25)
            out += share * (.82**(u-h))
        return out

    def contrast(self, first, second):
        if set(first)==set(second):
            return dict(kind="identical", raw=0., old=None, new=None)
        one,two = self._plan(first), self._plan(second)
        if one is None or two is None:
            return dict(kind="unknown", raw=None, old=one, new=two)
        if one[0]==two[0]:
            tag = "local" if one[0]==-1 else "same"
            return dict(kind=tag, raw=None if tag=="local" else 0., old=one, new=two)
        # A move, rest and a local operation are disjoint command classes.
        return dict(kind="different", raw=self._gain(two[1])-self._gain(one[1]),
                    old=one, new=two)


class Value227:
    """Frozen priors plus residuals learned only from the selected arm.

    At most one random assignment every 12 decisions. Each scheduled trial is
    followed to 12 and 48, even if intervening observations are uninformative.
    """
    def __init__(self, stream):
        self.rng = Random("IDDCD/227/personal/"+str(stream))
        self.scores = {}
        self.pending = deque()
        self.until = 0
        self.window = deque(maxlen=192)
        self.total = self.tokens = self.probes = 0
        self.last = ()
        self.n = {"group":0,"local":0}
        self.grades = [0,0]
        self.revoked = self.enabled = 0
        self.pauses = {}
        self.running = 0

    def assessment(self, t, which, contrast, tag, *, allow_updates=True):
        key = (which,tag)
        raw = contrast["raw"]
        if raw is None:
            return dict(key=key, forecast=None, shift=0., pause=False, count=0., p=None)
        if contrast["kind"] != "different":
            return dict(key=key,forecast=None,shift=0.,pause=False,count=0.,p=None)
        n,z = self.scores.get((12,key), (0.,0.))
        late,s = self.scores.get((48,key), (0.,0.))
        early = z/(n+12.)
        slow = s/(late+24.)
        shift = clipped(.8*early+.2*slow,.65) if allow_updates else 0.
        pause = allow_updates and self.pauses.get(key,0)>t
        return dict(key=key, forecast=raw+shift, shift=shift, pause=pause, count=n, p=None)

    def enroll(self, t, row, selected, prob):
        if t<self.until or prob not in (.20,.80):
            raise ValueError("unsafe trial timing")
        self.until = t+12
        self.n[row["key"][0]] += 1
        base = (self.running+8.)/(len(self.window)+40.)
        row.update(p=prob, selected=bool(selected), anchor=base)
        self.pending.append((t,row["key"],prob,bool(selected),base,self.total,
                             self.tokens,self.probes,row["forecast"],row["forecast"]-row["shift"]))
        if len(self.pending)>4:
            raise RuntimeError("trial overlap")

    def settle(self, t, gaps, tokens, cmd):
        self.last = ()
        y = int(max(gaps)>=.75)
        if len(self.window)==192:
            self.running -= self.window[0]
        self.window.append(y)
        self.running += y
        self.total += y
        self.tokens += tokens
        self.probes += int(cmd==6)
        for start,key,p,z,base,origin,cost,checks,forecast,raw in tuple(self.pending):
            h = t-start
            if h not in (12,48):
                continue
            count = self.total-origin
            # Horvitz-Thompson contrast with a pre-draw control variate.
            gain = (base-count/h)*(1./p if z else -1./(1.-p))*12
            self.grades[int(h==48)] += 1
            self.last += ((start+1,key,h,p,z,count,self.tokens-cost,self.probes-checks,
                           forecast,gain),)
            n,v = self.scores.get((h,key),(0.,0.))
            n,v = .975*n+1, .975*v+clipped(gain-raw,4.)
            self.scores[h,key] = n,v
            if h==12 and n>=4 and v/(n+12)<-.36:
                self.pauses[key]=t+48
                self.revoked += 1
        while self.pending and t-self.pending[0][0]>=48:
            self.pending.popleft()
        for k,until in tuple(self.pauses.items()):
            if t>=until:
                del self.pauses[k]
                self.enabled += 1

    def summary(self):
        return dict(trials=self.n.copy(), grades=tuple(self.grades), waiting=len(self.pending),
                    cells=len(self.scores), revoked=self.revoked, reopened=self.enabled,
                    active=len(self.pauses))
