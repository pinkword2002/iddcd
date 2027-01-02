"""Reproduce the pre-lock exposure check. Uses only Alpha 224 and development worlds."""
from collections import Counter
from random import Random
from unittest.mock import patch

import audit225 as study
from audit225_check import Expiry

ORIGINAL = study.design
SIX = study.SCENES
FOUR = SIX[:4]


def schedule(seed, initial, dual):
    with patch.object(study, "SCENES", SIX):
        warm, full = ORIGINAL(seed, initial)
    # Recreate the original continuation draw for the four-future pilot.
    urn = Random("audit225/target/" + str(seed))
    for _ in range(8):
        urn.sample(range(5), 2)
    for _ in range(2):
        urn.sample(range(5), 5)
    urn.shuffle(list(range(10)))
    continuation = list(FOUR)*2 + urn.sample(FOUR, 2)
    urn.shuffle(continuation)
    trials = []
    for (stopped, choices, _), keep in zip(full, continuation, strict=True):
        cases = {k: choices[k+"16" if dual and k in ("quick", "long") else k] for k in FOUR}
        trials.append((stopped, cases, keep))
    return warm, trials


def screen(seed, dual):
    counts = Counter()

    class Observer(study.Witness):
        def __init__(self):
            super().__init__()
            self.watch = Expiry()

        def advance(self, actor, world, shock, calls, paired_action):
            t = actor.t
            high = max(world.gaps) >= .75
            row, seen = super().advance(actor, world, shock, calls, paired_action)
            hold = self.watch.required(t, study.bits(actor._lens221), "adaptive225", high)
            extra = hold & ~study.bits(actor._report222["mask"])
            if t >= 1024 and 26 <= (t-1024) % 112 < 66:
                counts["scored"] += 1
                counts["urgent"] += high
                counts["new"] += bool(extra)
                counts["new_urgent"] += bool(extra) and high
            self.watch.intake(t+1, row.site, row.need)
            return row, seen

    with (patch.object(study, "Witness", Observer), patch.object(study, "SCENES", FOUR),
          patch.object(study, "design", lambda key, law: schedule(key, law, dual))):
        study.trial(seed, "adaptive224")
    return counts


if __name__ == "__main__":
    for key, rows in [(32589005, [(53, 0), (717, 29)]), (32589006, [(64, 0), (557, 4)])]:
        for flag, expected in enumerate(rows):
            result = screen(key, flag)
            study.require(result["scored"] == 1600 and
                          (result["new"], result["new_urgent"]) == expected, "pilot differs")
            print(key, "dual" if flag else "single", dict(result), flush=True)
