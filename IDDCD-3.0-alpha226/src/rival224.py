"""One duration, learned at severance, filters the Alpha 222 foreign votes.

The selector sees the original rolling examples only once. It neither retains
them nor calls a teacher after severance. It uses no clock, role identity,
private map, rewards for alternatives, or study calendar. Its ages are already
part of the public 222 record features. The first-hand graph remains intact.
"""
from mind222 import Individual222
from network222 import HORIZON, Network222

MIN_SIDE = 5
FLOOR = .055
CRITICAL = .75


def fit_duration(rows):
    """Best nonconstant one-sided classifier, with shorter expiry breaking ties.

    For each age k, delta[k] counts errors avoided relative to always retaining
    a record. Only contradictions *newer* than that record count as evidence.
    Ages >= HORIZON include the stale/unrelated sentinel and stay negative.
    """
    delta = [0] * HORIZON
    size = positives = 0
    for features, suspend in rows:
        age = features[5]
        if type(age) is not int or age < 0 or suspend not in (0, 1):
            raise ValueError("unknown relative age or teacher judgment")
        size += 1
        positives += suspend
        if age < HORIZON:
            delta[age] += 2*suspend - 1
    if min(positives, size-positives) < MIN_SIDE:
        return None
    best = max(0, 2*positives-size)
    threshold = None
    gain = 0
    for age, value in enumerate(delta):
        gain += value
        if gain > best:
            best = gain
            threshold = age
    return threshold


class Expiry224(Network222):
    """Personal certification comes first. An expiry fit cannot create votes."""
    def __init__(self):
        super().__init__("adaptive222")
        self.duration = None
        self.urgent = False
        self.stopped = False
        self.gates = dict.fromkeys((
            "tested", "emergency", "no_rule", "disabled", "allow_hold", "allow_keep",
            "scanned_external", "admitted_external", "inputs"
        ), 0)

    def sever(self, t):
        if self.stopped:
            raise RuntimeError("duration already fitted")
        self.duration = fit_duration(self.examples)
        super().sever(t)
        self.stopped = True

    def demonstrate(self, t, pairs):
        if self.stopped:
            raise RuntimeError("teacher detached")
        super().demonstrate(t, pairs)

    def evaluate(self, x, ready, record=False):
        if self.disabled:
            status, direction = "disabled", None
        elif self.urgent:
            status, direction = "emergency", None
        elif self.duration is None:
            status, direction = "no_rule", None
        else:
            direction = int(x[5] <= self.duration)
            status = "allow_hold" if direction else "allow_keep"
        filtered = []
        scanned = accepted = 0
        for weight, p in ready:
            if p.source:
                scanned += 1
                if not p.live or direction != p.sign or p.margin <= FLOOR:
                    continue
                accepted += 1
            filtered.append((weight, p))
        if record:
            self.gates["tested"] += 1
            self.gates[status] += 1
            self.gates["inputs"] += len(ready)
            self.gates["scanned_external"] += scanned
            self.gates["admitted_external"] += accepted
        return super().evaluate(x, filtered, record)


class Rival224(Individual222):
    """Use the same planner, demonstration budget, and receipt-based network."""
    def __init__(self, seed=714, *, stream=None, teacher_steps=1024, **kw):
        super().__init__(seed, mode="adaptive222", stream=stream,
                         teacher_steps=teacher_steps, **kw)

    def _reset222(self):
        super()._reset222()
        self.network222 = Expiry224()

    def _navigate(self, o, d):
        self.network222.urgent = max(d) >= CRITICAL
        return super()._navigate(o, d)

    def meter224(self):
        """Counts are record opportunities and candidate scans, not outcomes."""
        n = self.network222
        return dict(**n.gates, duration=n.duration, stopped=n.stopped)
