"""A receipt-only challenger for the independent stress test.

Track which habitual purpose led to which observed purpose. Ignore stale
mapping hints. If two active entries cease to fit a partial permutation,
clear them and start again with the current observation. A current coherent
entry can veto a timer release *or* release an obsolete timer hold. Do not
supply an inferred fact to the planner. Site habits use only past intakes.
"""
from mind224 import Individual224
from rival222 import Teacher222
from rival225 import Rival225


class Partial(Teacher222):
    horizon = 12

    def __init__(self):
        super().__init__()
        self.hits = {}
        self.mode = {}
        self.recent = {}

    def observe(self,t,site,old,new):
        super().observe(t,site,old,new)
        prior=self.mode.get(site)
        if prior is not None:
            if any(t<end and ((prior==u)!=(new==v)) for u,(v,end) in self.recent.items()):
                self.recent.clear()
            self.recent[prior] = (new,t+self.horizon)
        bin=self.hits.setdefault(site,[0]*5)
        bin[new]+=1
        peak=max(bin)
        self.mode[site]=bin.index(peak) if bin.count(peak)==1 else None

    def mask(self,t,book):
        result=set(super().mask(t,book))
        for s,(past,_,stamp,_) in book.items():
            if stamp+1>=t:
                continue
            origin=self.mode.get(s)
            recent=self.recent.get(origin)
            if recent and t<recent[1]:
                if recent[0]==past:
                    result.discard(s)
                else:
                    result.add(s)
            elif origin is not None and any(t<end and v==past for v,end in self.recent.values()):
                result.add(s)
        return frozenset(result)


class Challenger(Rival225):
    """Identical 224 machinery and 225 driver to the published direct comparators."""
    def __init__(self, seed=714, *, stream=None, teacher_steps=1024, **kw):
        self.judge225=Partial()
        Individual224.__init__(self,seed,mode="adaptive224",stream=stream,
                               teacher_steps=teacher_steps,**kw)

    def enter(self):
        Individual224.enter(self)
        self.judge225=Partial()

    def freeze(self):
        Individual224.freeze(self)
        self.judge225=Partial()
