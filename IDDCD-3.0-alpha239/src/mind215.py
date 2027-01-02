"""Three-layer episode gate. Only public observation and signed-off receipts enter here.

The 214 scorer / trust ledger learn exactly once. Recalled episodes change a
planning heuristic only. They never add outcome labels or votes to these models.
"""
from __future__ import annotations

from collections import deque
from letta215 import focus215, _scope
from memory215 import event215, recall215
from monitor214 import Observed214
from prev212 import REPLAY212

ARMS = ("base", "local", "recent", "full", "no_focus", "no_memory", "exact")
WINDOW, TTL, PICKS = 64, 96, 4


class Individual215(Observed214):
    """U keeps a bounded active index, P binds references, C evaluates risk."""

    def __init__(self, seed=714, mode="full", *, actor="A", epoch=0,
                 cap=6, budget=2, window=32, bank=REPLAY212):
        _scope(actor, epoch, 0)
        if mode not in (*ARMS, "shadow"):
            raise ValueError("unknown research arm")
        super().__init__(seed, "local" if mode == "local" else "full",
                         cap=cap, budget=budget, window=window, bank=bank)
        self.actor, self.epochs, self.arm = actor, epoch, mode
        self.hits215 = self.queries215 = self.analogies = self.adjusted = 0
        self.focal_changes = self.controls = self.encoded = self.expired = 0
        self._reset215()

    @property
    def epoch(self):
        return self.epochs  # one clock for evidence, stamps and measured cues

    def _reset215(self):
        self.episodes = deque(maxlen=WINDOW)
        self.focal = ()
        self.bindings = []
        self.refs = ()
        self._lookup = None

    def enter(self):
        """A deliberate context change, never used as a restart."""
        if self.pending:
            raise ValueError("cannot migrate mid-action")
        super().enter()
        self._reset215()

    def decide(self, o, d, *, context=None, lookup=None):
        # Do not change the focus, rerun a plugin or spend a token on a retry.
        if self.pending is not None:
            return super().decide(o, d)
        context = self.focal if context is None else tuple(context)
        if any(type(v) is not int for v in context) or context != self.focal:
            raise ValueError("stale or unverified context")
        self._lookup = lookup
        self._ctx_prior215 = context
        try:
            act = super().decide(o, d)
        finally:
            self._lookup = None
        self.refs = tuple(sorted({n for b in self.bindings for n in b["refs"]}))
        return act

    def _navigate(self, o, d):
        # This runs after public input validation and only on a fresh intent.
        self.bindings = []
        self.refs = ()
        new = focus215(d, self._ctx_prior215, capacity=2)
        if self.focal and new != self.focal:
            self.focal_changes += 1
        self.focal = new
        return super()._navigate(o, d)

    def _offer_risk(self, site, role, risk):
        # Familiar, measured and alternate local answers are still controlled by 214.
        # Unknown station function never gains a label from a similar panel.
        if self.arm in ("base", "local", "no_memory") or role is None:
            return risk
        if self.arm != "no_focus" and role not in self.focal:
            return risk
        if not self.episodes:
            return risk
        self.queries215 += 1
        before = self.t + 1
        if self.arm == "recent":
            # Same gate and maximum 4 items; put most recent eligible cases first.
            rows = [r for r in reversed(self.episodes)
                    if tuple(r["site"]) == site or sum(x == y for x,y in zip(r["site"],site)) == 2]
            rows = rows[:PICKS]  # private log created only by receive()
        else:
            ids = None if self._lookup is None else self._lookup(site, before)
            rows = recall215(self.episodes, self.actor, self.epoch, before, site,
                             k=PICKS, candidate_ids=ids, exact=self.arm == "exact")
        # Same-station episodes have full weight. Analogy is weak and can never
        # assert which key works, identify a cause, or change trust in a speaker.
        total = loss = 0.
        refs = []
        for row in rows:
            n = row["seq"]
            same = sum(x == y for x,y in zip(row["site"],site))
            if same < 2 or not 1 <= before - n <= TTL:
                continue
            weight = (1. if same == 3 else .20) * 2 ** (-(before - n) / 48.)
            self.analogies += int(same == 2)
            refs.append(n)
            loss += weight * (not row["success"])
            total += weight
        # A bounded interpolation of two estimates from overlapping data.
        # This is not an extra observation or an independent Bayesian update.
        delta = max(-.15, min(.15, (loss - total*risk) / (4. + total)))
        adjusted = risk + delta
        self.hits215 += len(refs)
        self.adjusted += int(abs(delta) > 1.e-12)
        self.bindings.append(dict(site=site, role=role, refs=tuple(refs),
                                  prior=risk, proposal=adjusted, used=risk if self.arm == "shadow" else adjusted))
        return risk if self.arm == "shadow" else adjusted

    def receive(self, receipt):
        current = self.pending
        first = (current is not None and current[2] in (4, 5)
                 and current[0].ready and self.last["kind"] != "trial"
                 and not self.locked)
        super().receive(receipt)  # validates and settles before admitting a memory
        while self.episodes and self.t - self.episodes[0]["seq"] >= TTL:
            self.episodes.popleft()
            self.expired += 1
        if first:
            entry = event215(self.actor, self.epoch, self.t, current[0].site,
                             current[2], bool(any(receipt.intake)))
            self.expired += int(len(self.episodes) == WINDOW)
            self.episodes.append(entry)
            self.encoded += 1
        self.controls += 1

    def explain(self):
        data = super().explain()
        data["version"] = "IDDCD 3.0 Alpha 215"
        data["layers215"] = {
            "U": dict(actor=self.actor, epoch=self.epoch, active=len(self.episodes),
                      encoded=self.encoded, expired=self.expired),
            "P": dict(focus=self.focal, referenced=self.refs, searches=self.queries215,
                      analogies=self.analogies, slots_used=self.hits215),
            "C": dict(mode=self.arm, adjustments=self.adjusted,
                      evaluated=[b.copy() for b in self.bindings], settled=self.controls)}
        return data
