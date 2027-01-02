"""Causal targets for a 12-tick permission, learned after 192 actual receipts.

No fork labels enter this object. Predictions are frozen *before* randomization.
The target is S, not a rule's accuracy or the 224 weighted gap burden.
"""
from collections import deque
from math import isfinite
from value224 import settle_credit, code
from rights223 import score

HORIZON = 192
PRIOR = 24.


def bounded(x, limit):
    return max(-limit,min(limit,x))


class Return225:
    def __init__(self):
        self.last = None
        self.history = deque(maxlen=HORIZON)
        self.total = 0
        self.running = 0
        self.wait = deque()
        self.table = {}
        self.shorter = {12:{},48:{}}
        self.latest = None
        self.done = self.canceled = self.skipped = 0
        self.peak = 0
        self.collapsed = 0
        self.error = [0.,0.,0.]
        self.graded = 0

    def retire(self,uid):
        self.table.pop(("node",uid),None)
        for table in self.shorter.values():
            table.pop(("node",uid),None)

    def forecasts(self,g,offers,gaps):
        peak = max(gaps)
        high = peak >= .55
        origin = self.total
        base = (self.running+8.)/(len(self.history)+40.)  # 20% prior
        keys, proposed = [],[]
        for j,(_,neg,effect) in enumerate(offers):
            i = -neg
            p = g.nodes[i]
            bucket = ("kind",int(p.sign),int(high)+int(peak>=.75),int(not effect))
            member = ("node",i)
            keys.append((member,bucket))
            # The earlier estimates are retained as comparators on a different scale.
            previous = score(g.future,("id",i),6.)
            brief = score(g.scores,("id",i),6.)
            u = score(self.table,member,PRIOR)
            group = score(self.table,bucket,2*PRIOR)
            estimate = .70*u+.30*group
            comparable = tuple(bounded(.70*score(self.shorter[h],member,PRIOR)
                                       +.30*score(self.shorter[h],bucket,2*PRIOR),.12)
                               for h in (12,48))
            proposed.append((bounded(estimate,.12),previous,brief,*comparable))
        return dict(base=base,origin=origin,keys=tuple(keys),estimates=tuple(proposed))

    def _learn(self,key,value,table=None):
        if table is None:
            table = self.table
        count,total = table.get(key,(0.,0.))
        # Stabilize the *learner*. Always retain untrimmed estimates for the audit.
        table[key] = (.97*count+1,.97*total+bounded(value,.35))

    def observe(self,t,gaps,g):
        if self.last is not None and self.last+1 != t:
            raise RuntimeError("out-of-sequence long outcome")
        self.last = t
        self.latest = None
        y = int(max(gaps) >= .75)
        self.total += y
        if len(self.history)==HORIZON:
            self.running -= self.history[0]
        self.history.append(y)
        self.running += y
        for h,q in ((12,g.last_settlement),(48,g.matured224)):
            if q is None or q["override"]:
                continue
            f = q["forecast225"]
            if q["start"]+h-1!=t:
                raise RuntimeError("wrong short maturity")
            actual = (self.total-f["origin"])/h
            e = settle_credit(q["p"],q["match"],f["base"],actual)
            for i,keys,v in zip(q["ids"],f["keys"],e["credit"],strict=True):
                if i in g.nodes:
                    self._learn(keys[0],v,self.shorter[h])
                self._learn(keys[1],v,self.shorter[h])
        s = g.last_settlement
        if s is not None:
            if s["override"]:
                self.skipped += 1
            else:
                self.wait.append({k:s[k] for k in ("start","ids","p","z","match","forecast225")})
        if self.wait and self.wait[0]["start"]+HORIZON-1 == t:
            b = self.wait.popleft()
            f = b["forecast225"]
            if self.total - f["origin"] != self.running or len(self.history) != HORIZON:
                raise RuntimeError("192-tick tally mismatch")
            actual = self.running/HORIZON
            stats = settle_credit(b["p"],b["match"],f["base"],actual)
            direct = settle_credit(b["p"],(code(b["z"]),),f["base"],actual)
            self.done += 1
            self.collapsed += int(len(b["match"])>1)
            self.latest = dict(start=b["start"],stop=t,ids=b["ids"],base=f["base"],
                               means=actual,credit=stats["credit"],raw=direct["credit"],
                               pre=f["estimates"],match=b["match"])
            for i,keys,est,z in zip(b["ids"],f["keys"],f["estimates"],stats["credit"],strict=True):
                if not isfinite(z):
                    raise RuntimeError("invalid long score")
                if i in g.nodes:
                    self._learn(keys[0],z)
                self._learn(keys[1],z)
                self.graded += 1
                for j,prediction in enumerate((est[0],0.,est[1])):
                    self.error[j] += (prediction-z)**2
        self.peak = max(self.peak,len(self.wait))
        if (self.wait and self.wait[0]["start"]+HORIZON-1<=t) or len(self.wait)>15:
            raise RuntimeError("late or excessive pending permission history")

    def clear(self):
        self.canceled += len(self.wait)
        self.wait.clear()
        self.latest = None

    def summary(self):
        return dict(windows192=self.done,canceled192=self.canceled,pending192=len(self.wait),
                    projected=self.graded,peak192=self.peak,reduced192=self.collapsed,
                    cells192=len(self.table),errors192=tuple(self.error))
