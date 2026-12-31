"""One subject / one epoch / one transaction writer, with resumable local effects."""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import asdict
import json
from uuid import uuid4

from journal215 import Journal215, PERIOD
from mind215 import Individual215
from prev212 import receipt212
from scenes214 import Habitat214
from state215 import encode_state, decode_state, dump

PHASES = ("before_intent", "intent", "effect", "before_settle", "settled")
SDK_BACKENDS = ("sdk","rolling")
BACKENDS = ("native", "graph", *SDK_BACKENDS)


def _json(obj):
    return json.loads(dump(obj))


class Kernel215:
    """The agent is never given a world object, seed, ground truth or change clock.

    issue() can be repeated. execute() returns the cached local effect if one exists.
    settle() accepts exactly that stored packet. Use run_until(N) for retryable jobs.
    """
    stream = False
    _make_agent = staticmethod(Individual215)

    def _source(self,seed,scene):
        return Habitat214(seed,scene), dict(seed=seed,scene=scene)

    def _pack(self,agent,world):
        return agent,world

    def _unpack(self,data,seq):
        return data

    def __init__(self, path, *, actor="A", epoch=0, seed=1, scene="switch",
                 mode="full", backend="native", fault=None, rebuild=False):
        if backend not in BACKENDS:
            raise ValueError("invalid runtime")
        self.agent = self._make_agent(mode=mode, actor=actor, epoch=epoch)
        self._world, source = self._source(seed,scene)
        self.backend, self.fault = backend, fault
        self._stack = ExitStack()
        self.graph, self.plugins, self.closed, self.failed = None, None, False, False
        self.restored, self.replayed, self.rebuilt = 0, 0, False
        try:
            self.log = Journal215(path, dict(actor=actor, epoch=epoch, **source,
                                             mode=mode, backend=backend))
            self._stack.callback(self.log.close)
            self._restore(rebuild)
            self.quarantined = None
            if rebuild:
                self._rebuild_derived()
            if backend in SDK_BACKENDS:
                from plugins215 import LocalSDKs
                self.plugins = LocalSDKs(self.log.root, self.agent, rolling=backend=="rolling")
                self._stack.callback(self.plugins.close)
            if backend != "native":
                from graph215 import Schedule215
                self.graph = Schedule215(self)
                self._stack.callback(self.graph.close)
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def close(self):
        self.closed = True
        self._stack.close()

    def _guard(self):
        if self.closed or self.failed:
            raise RuntimeError("close and reopen from the durable journal")

    def _at(self,stage):
        if self.fault is not None:
            self.fault(stage)

    def _rebuild_derived(self):
        """Preserve rather than delete indexes. No primary record may be repaired here."""
        if self.agent.t and self.agent.pending is None:
            self.log.refresh_snapshot(encode_state(self._pack(self.agent,self._world)))
        names = []
        if self.backend in SDK_BACKENDS:
            names += ["mem0","memfs"]
        if self.backend != "native":
            names += ["schedule.sqlite"+tail for tail in ("","-wal","-shm","-journal")]
        for name in names:
            item = self.log.root / name
            if not item.exists():
                continue
            if item.is_symlink():
                raise ValueError("cannot quarantine a symlink")
            if self.quarantined is None:
                self.quarantined = "prior-" + uuid4().hex
                (self.log.root/self.quarantined).mkdir(mode=0o700)
            item.rename(self.log.root/self.quarantined/name)

    def _restore(self,rebuild):
        # Logical replay re-evaluates deterministic proposals. It never calls a
        # real tool, sends a request to a model, recharges a user or appends evidence.
        try:
            snap = None if rebuild else self.log.load_snapshot()
            if snap is not None:
                seq, data = snap
                a, w = self._unpack(decode_state(data),seq)
                if (type(a) is not type(self.agent) or type(w) is not type(self._world)
                    or a.t != seq or w.t != seq or a.pending is not None
                    or (a.actor,a.epoch,a.arm) != (self.agent.actor,self.agent.epoch,self.agent.arm)
                    or a.gaps != w.gaps or a.live != w.public or
                    (w.seed,w.schedule) != (self._world.seed,self._world.schedule)
                    or encode_state(self._pack(a,w)) != data):
                    raise ValueError("inconsistent materialized state")
                self.restored, self.agent, self._world = seq, a, w
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
            # Only an optional cache may be lost. The journal has already been verified.
            self.rebuilt = True
        self.rebuilt |= bool(rebuild)
        for n in range(self.restored+1, self.log.count+1):
            expected, effect, done = self.log.row(n)
            if dump(self._plan(n)) != dump(expected):
                raise ValueError(f"divergent action on replay {n}")
            if effect is not None:
                actual = self._effect(expected,effect)
                if dump(actual) != dump(effect):
                    raise ValueError(f"divergent world replay {n}")
                if done:
                    self.agent.receive(receipt212(effect["receipt"]))
            self.replayed += 1
        if self.agent.t != self.log.done or (self.agent.pending is None) != (self.log.done == self.log.count):
            raise ValueError("pending state mismatch")

    def _plan(self,n,context=None,lookup=None):
        a = self.agent
        act = a.decide(self._world.public, self._world.gaps, context=context, lookup=lookup)
        views = a.perspectives()
        # Every value is copied, so a client cannot mutate the controller via a response.
        return _json(dict(seq=n, key=f"{self.log.uid}:{a.actor}:{a.epoch}:{n}",
                          action=act, tokens=a.last["tokens"], route=a.last["route"],
                          path=views["route"], kind=a.last["kind"], six=views["six"],
                          origin=views["objective"]["sources"], goal=a.last["goal"],
                          refs=a.refs, focus=a.focal, risk=a.bindings,
                          verify_remaining=a.last["remaining"]))

    def _effect(self,intent,saved=None):
        r = self._world.step(intent["action"],intent["tokens"])
        return _json(dict(key=intent["key"], receipt=asdict(r)))

    def prepare(self):
        self._guard()
        if self.plugins is not None and self.log.done == self.log.count:
            self.plugins.prepare(self.agent, self._world.gaps)

    def issue(self):
        self._guard()
        if self.log.count > self.log.done:
            return self.log.row(self.log.count)[0]
        self.prepare()
        tools = self.plugins
        try:
            intent = self._plan(self.agent.t + 1, tools.context if tools else None,
                                tools.lookup if tools else None)
            self._at("before_intent")
            self.log.save_intent(intent)
            self._at("intent")
            return intent
        except BaseException:
            self.failed = True
            raise

    def execute(self):
        self._guard()
        if self.log.count == self.log.done:
            raise ValueError("issue an intent first")
        intent, effect, _ = self.log.row(self.log.count)
        if effect is not None:
            return effect
        try:
            effect = self._effect(intent)
            self.log.save_effect(intent["seq"], effect)
            self._at("effect")
            return effect
        except BaseException:
            self.failed = True
            raise

    def settle(self,packet):
        self._guard()
        if (type(packet) is not dict or set(packet) != {"receipt","key"}
                or type(packet["receipt"]) is not dict):
            raise ValueError("invalid envelope")
        n = packet["receipt"].get("serial")
        if type(n) is not int or not 1 <= n <= self.log.count:
            raise ValueError("invalid sequence")
        intent, saved, done = self.log.row(n)
        if saved is None or dump(saved) != dump(packet):
            raise ValueError("receipt not confirmed by actuator")
        if not done:
            if n != self.agent.t+1 or n != self.log.count:
                raise ValueError("wrong subject or tick")
            r = receipt212(saved["receipt"])
            try:
                self.agent.receive(r)
                self._at("before_settle")
                blob = encode_state(self._pack(self.agent,self._world)) if n % PERIOD == 0 else None
                self.log.finish(n,blob)
                self._at("settled")
                if self.plugins:
                    self.plugins.sync(self.agent)
            except BaseException:
                self.failed = True
                raise
        return self._result(intent,saved)

    @staticmethod
    def _result(intent,effect):
        r = effect["receipt"]
        return dict(**intent,receipt=r,gaps=r["gaps"])

    def event(self,n):
        self._guard()
        if type(n) is not int or not 1 <= n <= self.log.done:
            raise ValueError("expected settled event")
        i,e,_ = self.log.row(n)
        return self._result(i,e)

    def step(self):
        """Advance exactly one not-yet-settled tick, including any partial action."""
        self._guard()
        if self.graph is not None:
            return self.graph.advance()
        self.issue()
        return self.settle(self.execute())

    def run_until(self,target):
        """Absolute target: safe after the last response was lost."""
        self._guard()
        if type(target) is not int or target < self.agent.t:
            raise ValueError("target already passed or invalid")
        while self.agent.t < target:
            self.step()
        return self.status()

    def status(self):
        self._guard()
        n = self.log.count
        phase = "settled" if n == self.log.done else (
            "effect" if self.log.row(n)[1] else "intent")
        return dict(version="215", backend=self.backend, actor=self.agent.actor, epoch=self.agent.epoch,
                    mode=self.agent.arm, settled=self.log.done, working_tick=self.agent.t, phase=phase,
                    recovered_from=self.restored, replayed=self.replayed, rebuilt=self.rebuilt,
                    needs=self.agent.gaps, focus=self.agent.focal, preserved=self.quarantined,
                    routes=self.agent.routes.copy(), first=self.agent.models.n,
                    active=len(self.agent.episodes), queries=self.agent.queries,
                    plugins=self.plugins.stats.copy() if self.plugins else {},
                    scheduler=self.graph.stats.copy() if self.graph else {})
