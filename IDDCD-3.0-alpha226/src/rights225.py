"""Pre-draw predictions, revocable execution and relationship proposals."""
from network222 import covers
from rights223 import P,D
from rights224 import Rights224,risk_reason
from value225 import Return225,bounded
from joint225 import slate

MODES = ("adaptive225","nohold225","release225","allhigh225","quieted225",
         "no192_225","norisk225","native225","unlink225",
         "sham225")


class Rights225(Rights224):
    def __init__(self,mode,stream):
        if mode not in MODES:
            raise ValueError("unknown 225 policy")
        super().__init__("adaptive224",stream)
        self.policy225 = mode
        self.trail = Return225()
        self.possibilities = {}
        self.links = set()
        self.reliability = {}
        self.high = False
        self.escrow = 0
        self.extra = dict.fromkeys(("joined","changed_pair","adjusted","risk_stops",
                                    "high_stops","high_pass","high_opportunities",
                                    "exposure","high_votes","graded_risk","grade_bad",
                                    "guarded","held","added_hold","urgent_held",
                                    "coincide","planned","imported_pairs"),0)

    def _remove(self,t,p):
        self.trail.retire(p.uid)
        for k in tuple(self.possibilities):
            if p.uid in k:
                del self.possibilities[k]
        self.links = {e for e in self.links if p.uid not in e}
        for high in (True,False):
            self.reliability.pop((p.uid,high),None)
        super()._remove(t,p)

    def _offers(self,t,book,lens,high):
        raw = super()._offers(t,book,lens,high)
        return slate(self,t,book,lens,raw,high)

    def feedback(self,t,site,old,new,feature,predicted):
        # Score the old predicate before updating it. Only a personal,
        # successful intake can label an old version as correct or wrong.
        if feature is not None and old is not None:
            y = int(old!=new)
            for i,p in self.nodes.items():
                if not p.source or p.born>=t or not covers(p.clauses,feature):
                    continue
                k = (i,self.high)
                n,bad = self.reliability.get(k,(0.,0.))
                self.reliability[k] = (.94*n+1,.94*bad+int(p.sign!=y))
                self.extra["graded_risk"] += 1
                self.extra["grade_bad"] += int(p.sign!=y)
        super().feedback(t,site,old,new,feature,predicted)

    def risk(self,i,high):
        n,bad = self.reliability.get((i,high),(0.,0.))
        m,other = self.reliability.get((i,not high),(0.,0.))
        support = n+.25*m
        # This measures predictive dissent. It is not a calibrated probability
        # that a receiver will lose one percentage point of S.
        return (bad+.25*other+1.5)/(support+3),support

    def warning(self):
        live = [i for i,p in self.nodes.items() if p.source and p.live]
        if not live:
            return dict(exposed=0,risk=None,flag=False,coverage=0)
        stats = [self.risk(i,h) for i in live for h in (False,True)]
        observed = [z for z,n in stats if n>=3]
        risk = max(observed) if observed else None
        return dict(exposed=len(live),risk=risk,flag=risk is not None and risk>=.45,
                    coverage=len(observed))

    def prepare(self,t,book,lens,gaps,cut):
        self.high = max(gaps)>=.75
        disabled = self.disabled
        self.disabled = disabled or t<self.escrow
        try:
            super().prepare(t,book,lens,gaps,cut)
        finally:
            self.disabled = disabled

    def _open(self,t,gaps,offers):
        forecast = self.trail.forecasts(self,offers,gaps)
        # A positive 192-tick reduction raises the logit. Rank, count and
        # identity of nominees remain fixed here. No realized outcome is read.
        shifted = []
        for (v,n,k),(pred,previous,brief,s12,s48) in zip(offers,forecast["estimates"],strict=True):
            dv = 0. if self.policy225=="no192_225" else bounded(24.*pred,.36)
            self.extra["adjusted"] += int(bool(dv))
            shifted.append((v+dv,n,k))
        super()._open(t,gaps,shifted)
        self.block["forecast225"] = self.opened["forecast225"] = forecast
        self.block["margins225"] = self.opened["margins225"] = tuple(x[0] for x in shifted)

    def permits(self,t):
        """Filter all potential members identically before inspecting who won."""
        b = self.block
        if not b or self.disabled or t<self.escrow:
            return ()
        ids = []
        for i in b["ids"]:
            if i not in self.nodes or not self.rights[i]&P or not self.profile[i]["cap"]&D:
                continue
            self.extra["exposure"] += 1
            self.extra["high_opportunities"] += int(self.high)
            p = self.nodes[i]
            r,n = self.risk(i,self.high)
            if self.policy225!="norisk225" and (r>=.46 and n>=3 or
                    risk_reason(p,self.profile[i],t) is not None):
                self.extra["risk_stops"] += 1
                continue
            if self.high:
                if self.policy225=="quieted225" or (self.policy225!="allhigh225"
                    and (p.margin<.075 or self.profile[i]["examples"]<2 or
                         (self.policy225!="norisk225" and r>.36))):
                    self.extra["high_stops"] += 1
                    continue
                self.extra["high_pass"] += 1
                self.extra["high_votes"] += int(bool(self.rights[i]&D))
            ids.append(i)
        return tuple(ids)

    def settle(self,t,gaps):
        super().settle(t,gaps)
        self.trail.observe(t,gaps,self)

    def cancel224(self):
        super().cancel224()
        self.trail.clear()

    def summary(self):
        r = super().summary()
        r["extension"] = dict(**self.extra,**self.trail.summary(),links=len(self.links),
                              tested_pairs=len(self.possibilities),risk_cells=len(self.reliability))
        return r
