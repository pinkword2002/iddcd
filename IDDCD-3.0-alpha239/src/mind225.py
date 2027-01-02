"""IDDCD 3.0 Alpha 225. All decisions run inside one real receipt history."""
from copy import deepcopy

from expiry225 import Quarantine225
from gate225 import nominate,present
import joint225
from mind222 import Individual222
from mind224 import Individual224
from network222 import VERSION,validate_packet
from rights225 import MODES,Rights225


class Individual225(Individual224):
    """The default of this explicit research class is the 225 candidate."""
    def __init__(self,seed=714,mode="adaptive225",*,stream=None,teacher_steps=1024,**kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 225 policy")
        self.mode225 = mode
        base = {"native225":"native224","sham225":"sham224"}.get(mode,"adaptive224")
        super().__init__(seed,base,stream=stream,teacher_steps=teacher_steps,**kw)

    def _reset222(self):
        Individual222._reset222(self)
        self.network222 = Rights225(self.mode225,self.seed223)
        self.versions = Quarantine225()
        self._report225 = {}
        self._received225 = False

    def enter(self):
        used = self._received225
        super().enter()
        self._received225 = used

    def freeze(self):
        super().freeze()
        self.versions = Quarantine225()
        self._report225 = {}

    def _navigate(self,o,d):
        empty = dict(hold=(),voted=(),new=(),high=max(d)>=.75,allowed=())
        self._report225 = empty
        if self.locked or self.t<self.teacher_steps:
            return super()._navigate(o,d)
        g = self.network222
        lens = self.planning_view()
        book = self.wm.service
        hold = ()
        use = self.mode225!="nohold225" and not (self.mode225=="release225" and max(d)>=.75)
        if use and self.versions.watch:
            hold = self.versions.held(self.t,book,lens)
        nominate(g,self.t,book,lens,d,self.teacher_steps)
        allowed = g.permits(self.t)
        result = present(self,o,d,lens,hold,allowed)
        g.extra["planned"] += 1
        g.extra["guarded"] += int(bool(hold))
        g.extra["held"] += len(hold)
        g.extra["added_hold"] += len(self._report225["new"])
        g.extra["urgent_held"] += int(bool(hold) and max(d)>=.75)
        g.extra["coincide"] += int(bool(hold) and bool(self._report225["voted"]))
        return result

    def receive(self,r):
        site = self.pending[0].site if self.pending else None
        prev = self.wm.service.get(site)
        super().receive(r)  # includes validation and both previous maturities
        if self.locked:
            return
        event = None
        if any(r.intake):
            event = (site,prev[0] if prev else None,self.wm.service[site][0])
        self.versions.observe(self.t,self.wm.service,event)

    def import222(self,packet):
        """Legacy public methods share the one-shot cold start."""
        return self.start224(packet)

    def start224(self,packet):
        validate_packet(packet)
        return self.start225(dict(format=joint225.FORMAT,rules=packet["rules"],links=[]))

    def start225(self,packet,*,observe=0):
        """One data-only import before step one. Observation withholds external votes."""
        self._available()
        if (self._received225 or getattr(self,"_received224",False) or self.t
                or self.network222.serial or self.teacher_steps!=0 or self.teacher222 is not None
                or type(observe) is not int or observe<0):
            raise RuntimeError("need a fresh, detached receiver and a valid observation span")
        rules = joint225.unpack(packet)
        if rules and self.mode225=="native225":
            raise ValueError("native policy cannot accept donated rules")
        g = self.network222
        super().start224(dict(format=VERSION,rules=packet["rules"]))
        ids = tuple(g.nodes)
        if len(ids)!=len(rules) or any(p.live or p.samples for p in g.nodes.values()):
            raise RuntimeError("unexpected authority import")
        g.links = {(ids[i],ids[j]) for i,j in packet["links"]}
        g.extra["imported_pairs"] = len(g.links)
        g.escrow = observe
        self._received225 = True

    def select225(self,style="joint"):
        return joint225.export(self,style)

    @property
    def trace225(self):
        g = self.network222
        return deepcopy(dict(step=self.t,plan=self._report225,updates=self.versions.last,
                             outcome192=g.trail.latest))

    def report225(self):
        g = self.network222
        return dict(**g.summary()["extension"],watch=len(self.versions.watch),
                    expiry=self.versions.counts.copy(),risk=g.warning())

    def explain(self):
        data = super().explain()
        data.update(version="IDDCD 3.0 Alpha 225",policy225=self.mode225,
                    progress225=self.report225(),decision225=self.trace225)
        return data
