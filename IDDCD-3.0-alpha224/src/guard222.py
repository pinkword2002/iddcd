"""Optional, separately tested post-audit restrictions. Never installed in the frozen kernel."""
from collections import Counter, deque
from mind222 import Individual222
from network222 import Network222, covers

ARMS = ("instrumented","distinct","regional","joint_guard")


class EvidenceGuard222(Network222):
    """Ablate two specific mechanisms without changing the demonstration process."""
    def __init__(self, treatment):
        if treatment not in ARMS:
            raise ValueError("unknown guard")
        super().__init__("adaptive222")
        self.treatment = treatment
        self.distinct = treatment in ("distinct","joint_guard")
        self.regional = treatment in ("regional","joint_guard")
        self.seen = {}
        self.clock = 0
        self.audit = Counter()

    def _remove(self,t,unit):
        self.seen.pop(unit.uid,None)
        super()._remove(t,unit)

    def feedback(self,t,site,old,new,feature,predicted):
        super().feedback(t,site,old,new,feature,predicted)
        if feature is None or old is None:
            return
        # Store the IDs of the last 32 personal receipts since revocation. A
        # composite's set is a conservative union over its active and idle areas.
        for p in self.nodes.values():
            if p.born >= t or p.last != t:
                continue
            if not p.samples:
                self.seen.pop(p.uid,None)
            else:
                self.seen.setdefault(p.uid,deque(maxlen=32)).append(t)

    def advance(self,t,old=None,new=None):
        self.clock = t
        if self.regional:
            for p in self.nodes.values():
                for j,q in enumerate(p.regions):
                    if t-q.last > 384 and q.samples:
                        if q.live:
                            self.audit["local_expiry"] += 1
                            q.revoked += 1
                            self._log(t, "expired_region"+str(j), p)
                        q.live = False
                        q.samples = q.negative = 0
                        q.good = q.bad = 0.
                        q.sites.clear()
                        q.history.clear()
        super().advance(t,old,new)

    def _limited(self,ready,x,record):
        revised=[]
        for w,p in ready:
            if p.regions:
                local=0.
                old=False
                for r in p.regions:
                    if r.live and covers(r.clauses,x):
                        if self.clock-r.last<=384:
                            local=max(local,r.margin)
                        else:
                            old=True
                if record and p.eligible(x):
                    self.audit["union_matches"]+=1
                    self.audit["idle_region_matches"]+=int(old)
                    self.audit["excess_weight"]+=int(w>local)
                w=min(w,local)
            if w>0.:
                revised.append((w,p))
        return revised

    def evaluate(self,x,ready,record=False):
        limited=self._limited(ready,x,record)
        use=limited if self.regional else ready
        suspend,best,margin=super().evaluate(x,use,record)
        if record and not self.regional:
            alternative=super().evaluate(x,limited,False)[0]
            self.audit["local_flip"]+=int(suspend!=alternative)
        if not ((best[0] and best[2]) or (best[1] and best[3])):
            return suspend,best,margin
        w={p.uid:v for v,p in use}
        w[0]=0.
        forbid=identical=shared=False
        for sign in (0,1):
            a,b=best[sign],best[sign+2]
            if not a or not b:
                continue
            same=self.nodes[a].clauses==self.nodes[b].clauses
            sa,sb=self.seen.get(a,()),self.seen.get(b,())
            overlap=not set(sa).isdisjoint(sb)
            identical |= same
            shared |= overlap
            if same or overlap or not sa or not sb:
                forbid=True
        if not forbid:
            return suspend,best,margin
        # Recompute, avoiding effects of subtracting floating point bonuses at ties.
        def score(i):
            a,b=best[i],best[i+2]
            if not a or not b:
                return max(w[a],w[b])
            sa,sb=self.seen.get(a,()),self.seen.get(b,())
            add=(self.nodes[a].clauses!=self.nodes[b].clauses and sa and sb and set(sa).isdisjoint(sb))
            return max(w[a],w[b])+(.2*min(w[a],w[b]) if add else 0.)
        corrected=score(1)-score(0)
        changed=corrected>.06
        if record:
            self.audit["agreement_filtered"]+=1
            self.audit["same_expression"]+=int(identical)
            self.audit["shared_receipts"]+=int(shared)
            self.audit["bonus_flip"]+=int(changed!=suspend)
            if self.distinct and changed!=suspend:
                n0,n1,e0,e1=map(w.get,best)
                diff=int(changed)-int(suspend)
                self.stats["masked"]+=diff
                self.stats["external_pivotal"]+=(-diff if n1-n0>.06 else diff)
                self.stats["joint"]+=diff*int(n1-n0<=.06 and e1-e0<=.06)
        return (changed,best,corrected) if self.distinct else (suspend,best,margin)


class Guarded222(Individual222):
    """Python research interface. The default CLI and frozen model remain unchanged."""
    def __init__(self,seed=714,*,stream=None,treatment="joint_guard",teacher_steps=1024):
        self.treatment=treatment
        super().__init__(seed,mode="adaptive222",stream=stream,teacher_steps=teacher_steps)

    def _reset222(self):
        super()._reset222()
        self.network222=EvidenceGuard222(self.treatment)
