"""IDDCD 3.0 Alpha 222. A graph of competing, revisable views of old records."""
from copy import deepcopy
from random import Random
from types import MappingProxyType

from mind221 import Individual221
from network222 import Network222, HORIZON

MODES = ("adaptive222","native222","sham222","reverse222","mute222","sticky222",
         "nosplit222","nofusion222","solo222","noexternal222","unchecked222")


class Individual222(Individual221):
    """Only public inputs and receipts. The optional donor has no authority."""
    def __init__(self, seed=714, mode="adaptive222", *, stream=None, teacher_steps=1024, **kw):
        if mode not in MODES or type(teacher_steps) is not int or teacher_steps < 0:
            raise ValueError("invalid Alpha 222 mode or demonstration window")
        super().__init__(seed, "adaptive221", stream=stream, **kw)
        self.arm = mode
        self.teacher_steps = teacher_steps
        self.teacher222 = None
        if teacher_steps and mode != "native222":
            from rival222 import Teacher222
            self.teacher222 = Teacher222()
        self.shuffle222 = Random("222/negative-control/"+str(seed if stream is None else stream))
        self._reset222()

    def _reset222(self):
        self.network222 = Network222(self.arm)
        self.network222.disabled = self.arm == "noexternal222"
        self._report222 = {}
        self._before222 = None

    def enter(self):
        """New context clears local evidence. Do not silently reattach the donor."""
        disabled = self.network222.disabled
        super().enter()
        self.teacher222 = None
        self._reset222()
        self.network222.disabled = disabled

    def freeze(self):
        super().freeze()
        self.teacher222 = None
        self.network222.examples.clear()
        self.network222.imitation = ()
        self._report222 = {}

    def disable_external_votes(self):
        """Same-history intervention. Preserve evidence and continue grading."""
        if self.pending is not None:
            raise RuntimeError("finish current action first")
        self.network222.disabled = True

    def export222(self):
        return self.network222.packet()

    def import222(self, packet):
        if self.pending is not None or self.locked or self.teacher222 is not None:
            raise RuntimeError("transplant only at a detached, learnable boundary")
        self.network222.transplant(self.t, packet)

    def _demonstrate(self):
        """Labels are collected after the completed action and personal scoring."""
        t, book, net = self.t, self.wm.service, self.network222
        if t % 4 or not net.memory.recent or t-net.memory.recent[-1][0] >= HORIZON:
            return
        try:
            mask = self.teacher222.mask(t, MappingProxyType(book.copy()))
            if type(mask) is not frozenset or not mask.issubset(book):
                raise ValueError("unknown donor references")
        except (TypeError, ValueError, KeyError, RuntimeError, AttributeError):
            net.stats["teacher_rejections"] += 1
            self.teacher222 = None
            net.examples.clear()
            net.imitation = ()
            return
        values = [int(s in mask) for s in book]
        if self.arm == "sham222":
            self.shuffle222.shuffle(values)
        if self.arm == "reverse222":
            values = [1-y for y in values]
        net.demonstrate(t, [(net.memory.encode(t, v), y) for v,y in zip(book.values(),values)])

    def _navigate(self, o, d):
        t, net, book = self.t, self.network222, self.wm.service
        self._report222 = dict(start=t+1, decisions=(), mask=())
        self._before222 = None
        if self.locked or not net.memory.recent or t-net.memory.recent[-1][0] >= HORIZON:
            return super()._navigate(o,d)
        if o.site in book:
            self._before222 = (net.memory.encode(t,book[o.site]), None)
        if t < self.teacher_steps or self.arm == "mute222":
            return super()._navigate(o,d)
        ready = net.eligible()
        if self.arm == "unchecked222" and not net.disabled:
            # Deliberate control. Give untested external suggestions a prior vote.
            ready += [(.12, p) for p in net.nodes.values()
                      if p.source and not p.live and p.operation=="external" and not p.revoked]
        original = self.planning_view()
        items, hidden = [], []
        for site, entry in book.items():
            if site in original or entry[2]+1 >= t:
                continue
            x = net.memory.encode(t,entry)
            suspend, voters, strength = net.evaluate(x,ready,True)
            if site == o.site:
                self._before222 = x, suspend
            if any(voters):
                items.append((site, voters, strength))
            if suspend:
                hidden.append(site)
        self._report222.update(decisions=tuple(items), mask=tuple(hidden))
        if not hidden:
            return super()._navigate(o,d)
        net.stats["mask_steps"] += 1
        view = book.copy()
        for site in hidden:
            view[site] = (None,*book[site][1:])
        self.wm.service = view
        try:
            chosen = super()._navigate(o,d)
            if original != self._lens221:
                raise RuntimeError("Alpha 222 perturbed existing conditional forecasts")
            return chosen
        finally:
            self.wm.service = book

    def receive(self, r):
        pending = self.pending
        record = self.wm.service.get(pending[0].site) if pending else None
        before = self._before222
        super().receive(r)  # validate action, serial and public outcome first
        self._before222 = None
        if self.locked:
            return
        t, net = self.t, self.network222
        if any(r.intake):
            old = record[0] if record else None
            new = self.wm.service[r.site][0]
            feature, pred = before if before is not None else (None,None)
            net.feedback(t,r.site,old,new,feature,pred)
            if self.teacher222 is not None:
                net.stats["teacher_receipts"] += 1
                self.teacher222.observe(t,r.site,old,new)
        else:
            net.advance(t)
        if self.teacher222 is not None:
            self._demonstrate()
            if t >= self.teacher_steps:
                self.teacher222 = None
                net.sever(t)

    @property
    def trace222(self):
        return deepcopy(self._report222)

    def report222(self):
        return dict(**self.network222.report(),teacher_live=self.teacher222 is not None,
                    teacher_steps=self.teacher_steps)

    def explain(self):
        out = super().explain()
        out.update(version="IDDCD 3.0 Alpha 222", decision222=self.trace222,
                   progress222=self.report222(), structures222=self.network222.graph())
        return out
