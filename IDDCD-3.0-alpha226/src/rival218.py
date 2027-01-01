"""Fixed alternative for Alpha 218. No extra information-gathering actions.

Only the existing compiled bids and accepted receipts are used. The inherited
216 machinery still learns ordinary station functions, cues and route risks.
"""
from mind216 import Individual216


class Rival218(Individual216):
    """Value immediate local service and let other business supply evidence."""

    PAUSE = 12
    LOCAL_WEIGHT = 1.5

    def __init__(self, seed=714, *, actor="A", epoch=0, cap=6, budget=2, window=32):
        super().__init__(seed, "mute", actor=actor, epoch=epoch, cap=cap,
                         budget=budget, window=window)

    def _memory(self, site, role, prior, base, best_other, sensitivity, d, urgent):
        # No episodic lookup or retrieval-value training, even in a close tie.
        self._trace["gate"] = "disabled"
        return base

    def _redirect217(self, o, d, paths, ranked, local):
        # Adjust one bid. Never launch a cross-check or add another candidate.
        if local is not None:
            i = local[0]
            value, site, state, risk = ranked[i]
            ranked[i] = (value * self.LOCAL_WEIGHT, site, state, risk)
        return None

    def receive(self, receipt):
        closed = self.reg.closed
        super().receive(receipt)
        if not self.locked and self.reg.closed > closed and not any(receipt.intake):
            # Eligibility is assessed at predicted arrival by the base planner.
            self.hold[receipt.site] = self.t + self.PAUSE

    def explain(self):
        out = super().explain()
        out.update(version="IDDCD 3.0 Alpha 218 competitor",
                   rival218=dict(pause=self.PAUSE, local_weight=self.LOCAL_WEIGHT))
        return out
