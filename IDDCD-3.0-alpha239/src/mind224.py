"""IDDCD Alpha 224: decisions, source-specific credit and self-correction."""
from copy import deepcopy
from mind222 import Individual222
from mind223 import Individual223
from network222 import HORIZON, validate_packet
from rights223 import A,P,D,score
from rights224 import Rights224, risk_reason
from routes224 import refine, confirm
from value224 import POLICIES

MODES = POLICIES


class Individual224(Individual223):
    """One measured history. No access to a scene name or unchosen outcome."""
    def __init__(self,seed=714,mode="adaptive224",*,stream=None,teacher_steps=1024,**kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 224 policy")
        self.mode224 = mode
        parent = {"native224":"native223","sham224":"sham223","reverse224":"reverse223"}
        super().__init__(seed,parent.get(mode,"adaptive223"),stream=stream,
                         teacher_steps=teacher_steps,**kw)

    def _reset222(self):
        Individual222._reset222(self)
        self.network222 = Rights224(self.mode224,self.seed223)
        if self.mode224=="quiet224":
            self.network222.disabled = True

    def enter(self):
        previous = self.network222.selector
        super().enter()
        self.network222.selector = previous

    def freeze(self):
        super().freeze()
        self.network222.cancel224()

    def disable_external_votes(self):
        super().disable_external_votes()
        self.network222.cancel224()

    def _relief219(self,o,d,paths,frontier,ranked,local,cache,rates,pressure):
        super()._relief219(o,d,paths,frontier,ranked,local,cache,rates,pressure)
        # Never turn a temporary vote into a persistent absence of a neighbour.
        # Preserve the lower-level 221 inference on its own, disjoint sites.
        book = getattr(self,"_book224",None)
        if (self.mode224=="oldmap224" or not book or self.wm.service is book
                or not self._report220["screen"] or not self.params220[5]):
            return
        links = {}
        for s,path in paths.items():
            if path and s in book:
                role = cache[s].role if s in self._lens221 else book[s][0]
                if role is not None:
                    links.setdefault(role,(s,len(path),self.t,cache[s].last_hit))
        self.near220[o.site] = links

    def _navigate(self,o,d):
        prediction = None
        if not self.locked:
            g = self.network222
            lens = {}
            if (self.t>=self.teacher_steps and g.block is None and g.memory.recent
                    and self.t-g.memory.recent[-1][0] < HORIZON):
                lens = self.planning_view()
            g.prepare(self.t,self.wm.service,lens,d,self.teacher_steps)
        self._book224 = self.wm.service if self.t >= self.teacher_steps else None
        try:
            if not self.locked:
                prediction = refine(self,o,d)
            result = Individual222._navigate(self,o,d)
            confirm(self,o,result,prediction)
            return result
        finally:
            self._book224 = None

    def select224(self,rule="joint"):
        """Narrow to measured expressions. Never transfer a vote, score or parent."""
        if rule not in ("joint","positive","all","legacy"):
            raise ValueError("unknown transplant filter")
        self._available()
        if self.teacher222 is not None:
            raise RuntimeError("teacher still present")
        g = self.network222
        packet = g.packet()
        if rule=="all":
            return packet
        if rule=="legacy":
            return self.selective223()
        nodes = [p for p in g.nodes.values() if p.source and p.live]
        eligible,keep = {},set()
        for entry,p in zip(packet["rules"],nodes,strict=True):
            i = p.uid
            q = g.profile[i]
            if (q["cap"]&(A|P|D) != A|P|D or self.t<q["sleep"] or
                    q["examples"]<2 or q["net"]<=0 or risk_reason(p,q,self.t)
                    or any(not r.live for r in p.regions)):
                continue
            value = score(g.future,("id",i),6.)
            eligible[i] = entry
            if q["observed"] and value>0.:
                keep.add(i)
        if rule=="joint":
            for (i,j),(count,team,interaction,seen) in g.complements.items():
                if (i in eligible and j in eligible and seen and team>0. and interaction>0.):
                    keep.update((i,j))
        packet["rules"] = [entry for i,entry in eligible.items() if i in keep]
        return packet

    def start224(self,packet):
        """Strict data-only cold start. A single admission, before the first step."""
        self._available()
        if (self.t or self.network222.serial or self.teacher222 is not None
                or self.teacher_steps!=0 or getattr(self,"_received224",False)):
            raise RuntimeError("one packet on a fresh detached receiver")
        expressions = validate_packet(packet)
        if len(set(expressions)) != len(expressions):
            raise ValueError("duplicate expressions")
        super().import222(packet)
        self._received224 = True

    def report224(self):
        return self.network222.summary()

    @property
    def trace224(self):
        g = self.network222
        return dict(authority=deepcopy(g.trace), short=deepcopy(g.last_settlement),
                    long=deepcopy(g.matured224))

    def explain(self):
        data = super().explain()
        data.update(version="IDDCD 3.0 Alpha 224",policy224=self.mode224,
                    progress224=self.report224(), credit224=self.trace224)
        return data
