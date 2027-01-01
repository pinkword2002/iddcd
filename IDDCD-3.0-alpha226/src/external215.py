"""Public-only stream endpoint. The caller owns authentication and effect lookup."""
from __future__ import annotations

from dataclasses import asdict
import json

from kernel215 import Kernel215
from prev212 import _five212, percept212, receipt212
from state215 import dump


class Live215(Kernel215):
    """Use one explicit, immutable starting packet on every connection.

    No synthetic simulator, secret seed or external tool is ever invoked. Only
    the owner of this local endpoint may post an authoritative receipt.
    """
    stream = True

    def __init__(self, path, start, *, actor="A", epoch=0, mode="shadow",
                 backend="native", fault=None, rebuild=False):
        if type(start) is not dict or set(start) != {"observe","gaps"}:
            raise ValueError("first packet needs observe, gaps")
        o = percept212(start["observe"])
        g = tuple(start["gaps"])
        if not _five212(g) or o.meter is not None:
            raise ValueError("invalid initial observation")
        self.initial = dict(observe=asdict(o),gaps=g)
        super().__init__(path,actor=actor,epoch=epoch,seed=None,scene="external",
                         mode=mode,backend=backend,fault=fault,rebuild=rebuild)

    def _source(self, seed, scene):
        return Public215(self.initial), dict(start=self.initial,scene="external")

    def _unpack(self,data,seq):
        a, o, g = data
        if a.live != o or a.gaps != g:
            raise ValueError("inconsistent stream snapshot")
        w = Public215(self.initial)
        w.t,w.public,w.gaps = seq,o,g
        return a,w

    def _pack(self,agent,world):
        return agent,world.public,world.gaps

    def _effect(self,intent,saved):
        """Validate before writing an external acknowledgement or learning."""
        if saved is None:
            raise RuntimeError("unknown external result; query original action key")
        if type(saved) is not dict or set(saved) != {"key","receipt"} or saved["key"] != intent["key"]:
            raise ValueError("unbound external feedback")
        r = receipt212(saved["receipt"])
        if (r.serial != intent["seq"] or r.action != intent["action"] or
                r.site != self._world.public.site or
                (any(r.intake) and not self._world.public.ready)):
            raise ValueError("feedback not for the pending observation")
        if any(after+1.e-12 < min(1.,max(0.,before+cost-y))
               for before,cost,y,after in zip(self._world.gaps,r.expense,r.intake,r.gaps,strict=True)):
            raise ValueError("unexplained need decrease")
        canonical = json.loads(dump(dict(key=intent["key"], receipt=asdict(r))))
        if dump(canonical)!=dump(saved):
            raise ValueError("full, canonical public receipt required")
        self._world.t,self._world.public,self._world.gaps = r.serial,r.after,r.gaps
        return canonical

    def step(self):
        raise RuntimeError("use request() and confirm(), external effects are never simulated")

    def execute(self):
        """A live connection may only read an externally confirmed effect."""
        self._guard()
        if self.log.count == self.log.done:
            raise RuntimeError("no pending external action")
        _, effect, _ = self.log.row(self.log.count)
        if effect is None:
            raise RuntimeError("query the executor using the original key before confirmation")
        return effect

    def request(self):
        self._guard()
        if self.log.count > self.log.done:
            intent, effect, _ = self.log.row(self.log.count)
            if effect is not None:
                return {"status":"settled", "event":self.confirm(effect)}
            return {"status":"reconcile", "intent":intent}
        intent = self.issue() if self.graph is None else self.graph.advance()
        return {"status":"new", "intent":intent}

    def confirm(self,packet):
        self._guard()
        if (type(packet) is not dict or type(packet.get("receipt")) is not dict or
                type(packet["receipt"].get("serial")) is not int):
            raise ValueError("invalid confirmation")
        n = packet["receipt"]["serial"]
        if not 1 <= n <= self.log.count:
            raise ValueError("unknown action")
        intent, saved, done = self.log.row(n)
        if done:
            return self.settle(packet)  # strict idempotent comparison
        if saved is None:
            effect = self._effect(intent,packet)
            try:
                self.log.save_effect(n,effect)
                self._at("effect")
            except BaseException:
                self.failed=True
                raise
        elif dump(saved) != dump(packet):
            raise ValueError("conflict with confirmed receipt")
        return self.settle(packet) if self.graph is None else self.graph.advance()


class Public215:
    """Only public fields exist in a live feed."""
    def __init__(self,start):
        self.t, self.seed, self.schedule = 0, None, "external"
        self.public = percept212(start["observe"])
        self.gaps = tuple(start["gaps"])
