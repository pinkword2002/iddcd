"""A small contextual selector benchmark built only on the frozen Alpha 222.

Every successful revisit can update a contest between the *two whole policies*
for hiding a record. It has no causal access to the unchosen action's outcome.
It does not maintain individual permissions, descendant credit or simulated
worlds. The optional teacher is detached by Individual222 exactly as before.
"""
from mind222 import Individual222
from network222 import Network222, COST


class Selector223(Network222):
    """Eight buckets for predictive disagreement, decayed on new evidence."""
    period = 24
    discount = .94
    prior = .0

    def __init__(self):
        super().__init__("adaptive222")
        # (old record predated a recent conflict, recent outgoing conflict,
        #  augmented recommendation is to suspend). Each match is scored once.
        self.advantage = [0.] * 8
        self.observations = [0] * 8
        self.contests = self.accepted = self.external_wins = 0

    def context(self, x, augmented):
        return 4 * (x[5] <= self.period) + 2 * (x[1] <= self.period) + int(augmented)

    def compare(self, x, ready):
        # Scoring is pure. Only the chosen decision is logged.
        aug, ids, _ = super().evaluate(x, ready)
        if not (ids[2] or ids[3]):
            return None
        local = [(w, p) for w, p in ready if not p.source]
        personal = super().evaluate(x, local)[0]
        return None if aug == personal else (self.context(x, aug), local)

    def feedback(self, t, site, old, new, feature, predicted):
        # The old proposals and the pre-action observation are read before
        # the current receipt updates either graph or context.
        if old is not None and feature is not None and not self.disabled:
            contest = self.compare(feature, self.eligible())
            if contest is not None:
                k, _ = contest
                augmented = k & 1
                actual = int(new != old)
                gain = (2 * augmented - 1) * (actual - COST)
                self.advantage[k] = self.discount * self.advantage[k] + gain
                self.observations[k] += 1
                self.external_wins += int(gain > 0)
        super().feedback(t, site, old, new, feature, predicted)

    def evaluate(self, x, ready, record=False):
        contest = self.compare(x, ready)
        if contest is not None:
            k, local = contest
            use_augmented = self.advantage[k] > self.prior
            if record:
                self.contests += 1
                self.accepted += int(use_augmented)
            if not use_augmented:
                ready = local
        return super().evaluate(x, ready, record)


class Rival223(Individual222):
    """Frozen graph, demonstrator and transient planning view, new selector."""
    def __init__(self, seed=714, *, stream=None, teacher_steps=1024, **kw):
        super().__init__(seed, mode="adaptive222", stream=stream,
                         teacher_steps=teacher_steps, **kw)

    def _reset222(self):
        super()._reset222()
        self.network222 = Selector223()

    def meter223(self):
        n = self.network222
        return dict(contests=n.contests, accepted=n.accepted,
                    opportunities=sum(n.observations), external_wins=n.external_wins,
                    cells=n.observations.copy(), scores=n.advantage.copy())
