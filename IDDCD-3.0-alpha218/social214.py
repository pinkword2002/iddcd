"""Matched prequential tests of report weights, separate from navigation and parsing."""
import argparse
from collections import Counter, defaultdict, deque
import json
from math import sqrt
from pathlib import Path
from random import Random
from statistics import fmean, stdev

from prev212 import Lens
from trust214 import Trust214
from world213 import _evidence, _ratio

START, N = 21451000, 384
ARMS = ("stable", "swap", "one_side", "chance", "sparse_swap")
MODELS = ("trust214", "rule213", "panel", "beta", "window4", "discount70", "two_state", "soft")
SECTIONS = {"first2": (10, 12), "later8": (12, 20), "post": (10, 20), "return": (20, 30)}
PANEL = .70  # common working accuracy for A, not a key or a world-specific estimate


def check(ok, detail):
    if not ok:
        raise AssertionError(detail)


class Rivals:
    """Per-context alternatives. All see the same verified examples in order."""
    def __init__(self):
        self.legacy = (3., 1.)
        self.hits = self.n = self.good = self.mass = 0
        self.window = deque(maxlen=4)
        self.high = .5

    def probs(self, present):
        # Exact 213 independent text-channel vote, literal report, no model bank.
        soft = .88 if present else .58
        old = max(.501, min(.94, .32*soft + .68*_ratio(self.legacy)))
        return (old, .5, (1+self.hits)/(2+self.n),
                (1+sum(self.window))/(2+len(self.window)),
                (1+self.good)/(2+self.mass), .15 + .70*self.high)

    def update(self, hit):
        self.legacy = _evidence(self.legacy, hit)
        self.n += 1
        self.hits += hit
        self.window.append(hit)
        self.mass = .70*self.mass + 1
        self.good = .70*self.good + hit
        a = self.high * (.85 if hit else .15)
        b = (1-self.high) * (.15 if hit else .85)
        self.high = .07 + .86*a/(a+b)


def combine(panel, peer, q):
    """Equal key frequencies and independent symmetric errors assumed in every arm."""
    p1 = (PANEL if panel else 1-PANEL) * (q if peer else 1-q)
    p0 = (1-PANEL if panel else PANEL) * (1-q if peer else q)
    # Break a numerical tie in favor of the common physical instrument.
    return (panel if abs(p1-p0) < 1e-12 else int(p1 > p0)), p1/(p1+p0)


def inspect_six(present, panel, peer, q, forecast):
    """Negative reliability changes A's inference only. B's statement stays intact."""
    from math import log
    view = Lens(12)
    view.set_environment(present, True)
    view.record("B", 0, peer, "report")
    view.record("A", 0, panel, "panel", log(PANEL/(1-PANEL))/log(3))
    if q != .5:
        view.record("A", 0, peer ^ int(q < .5), "report", abs(log(q/(1-q)))/log(3))
    a, hidden_a, current, physical, b, hidden_b = view.six(0)
    check(abs(a-forecast) < 1e-12 and (b > .5) == peer, "changed report or inference")
    check(current is present and physical is False, "environment flag")
    check(hidden_a is hidden_b is None, "unsupported attribution")


def trial(seed, arm):
    """Only the fixture sees the regime, the key and the unverified scores."""
    rng = Random(seed)
    contexts = sum((rng.sample([True, False]*5, 10) for _ in range(3)), [])
    trust, rivals = Trust214(), defaultdict(Rivals)
    scores, predictions, paths = [], [], defaultdict(list)
    for i, present in enumerate(contexts):
        y = rng.randrange(2)
        panel = y ^ int(rng.random() >= .69)
        rate = .90 if present else .25
        if 10 <= i < 20:
            if arm in ("swap", "sparse_swap"):
                rate = .25 if present else .90
            elif arm == "one_side":
                rate = .25
            elif arm == "chance":
                rate = .50
        peer = y ^ int(rng.random() >= rate)
        audit = rng.random()
        # The learner knows neither the branch nor whether a label will arrive.
        ctx = (present, True, False)
        state = trust._contexts.get(ctx)  # soft ablation, same evidence and weights
        probs = (trust.prob(ctx), *rivals[ctx].probs(present), state.q if state else .5)
        choices = [combine(panel, peer, p) for p in probs]
        check(choices[0][0] == choices[-1][0], "soft and gated actions differ")
        predictions.append((probs, choices))
        inspect_six(present, panel, peer, probs[0], choices[0][1])
        hit = (peer == y)
        scores.append([(int(action != y), (key_p-y)**2, (q-hit)**2)
                       for q, (action, key_p) in zip(probs, choices)])
        if arm != "sparse_swap" or i < 10 or audit < .25:
            trust.update(ctx, hit)
            rivals[ctx].update(hit)
        paths[present].append(trust.prob(ctx))
    return scores, predictions, paths, trust.report()


def diagnostics(paths, counts):
    # World/context pairs, conditional on *correctly* authorized direction
    # just before the shift. All paths include suspended readings and censoring.
    for present, path in paths.items():
        before = 1 if present else -1
        rel = [(q-.5)*before for q in path]
        group = "current" if present else "residual"
        c = counts[group]
        c["eligible"] += int(rel[4] > 0)
        if rel[4] <= 0:
            continue
        post, recovery = rel[5:10], rel[10:]
        c["lost_vote"] += int(min(post) <= 0)
        c["opposite_at_least_once"] += int(min(post) < 0)
        c["opposite_at_end"] += int(post[-1] < 0)
        c["suspended_at_end"] += int(post[-1] == 0)
        c["original_at_end_of_return"] += int(recovery[-1] > 0)
        c["opposite_then_restored"] += int(post[-1] < 0 < recovery[-1])
        delay = next((i for i, x in enumerate(post, 1) if x < 0), None)
        c["first_opposite_" + (str(delay) if delay else "censored")] += 1


def paired(delta):
    m = fmean(delta)
    half = 1.966 * stdev(delta) / sqrt(N)
    return [m, m-half, m+half]


def selective_feedback():
    """A counterexample with a fixed behavior policy: always press B's key.

    Each pair of independent worlds exchanges *observation masks* as a random
    control. This preserves exactly the number of labels in each pair without
    using future events or feeding labels from one world to the other.
    """
    first, pairs, horizon = 21452000, 96, 64
    modes = ("all", "successful_only", "independent_mask")
    rows = defaultdict(list)
    updates = Counter()
    for index in range(pairs):
        rng = [Random(first+2*index+j) for j in range(2)]
        models = [{m: Trust214() for m in modes} for _ in rng]
        for t in range(horizon):
            forecasts = [{m: agent.prob(()) for m, agent in group.items()} for group in models]
            hits = [r.randrange(2) == r.randrange(2) for r in rng]  # key and B independent
            for j, hit in enumerate(hits):
                for mode, observed in zip(modes, (True, hit, hits[1-j])):
                    q = forecasts[j][mode]
                    if t >= horizon//2:
                        rows[mode].append((q, (q-hit)**2))
                    if observed:
                        models[j][mode].update((), hit)
                        updates[mode] += 1
    check(updates[modes[1]] == updates[modes[2]], "unmatched verification counts")
    return dict(start=first, pairs=pairs, horizon=horizon, updates=updates,
                last_half={m: dict(mean_q=fmean(q for q, _ in values),
                                   brier=fmean(b for _, b in values)) for m, values in rows.items()})


def summarize(rows):
    # First average within a world. Independent units for uncertainty are worlds.
    values = list(zip(*rows))
    names = ("error", "key_brier", "report_brier")
    out = {}
    for j, name in enumerate(names):
        out[name] = dict(zip(MODELS, (fmean(v[j] for v in world) for world in values)))
        out[name+"_214_minus"] = {model: paired([r[0][j]-r[k][j] for r in rows])
                                 for k, model in enumerate(MODELS) if k}
    return out


def evaluate():
    rows = defaultdict(list)
    diag = {arm: defaultdict(Counter) for arm in ARMS}
    stats = {arm: Counter() for arm in ARMS}
    for seed in range(START, START+N):
        prior = None
        for arm in ARMS:
            scores, forecasts, paths, summary = trial(seed, arm)
            check(prior is None or forecasts[:10] == prior[:10], "pre-shift leakage")
            check(prior is None or forecasts[10][0] == prior[10][0], "foreknowledge")
            prior = forecasts
            diagnostics(paths, diag[arm])
            stats[arm].update(summary)
            for name, (lo, hi) in SECTIONS.items():
                rows[arm, name].append([[fmean(row[k][j] for row in scores[lo:hi])
                                         for j in range(3)] for k in range(len(MODELS))])
    result = dict(start=START, worlds=N, models=MODELS, sections=SECTIONS,
                  six_checks=N*len(ARMS)*30, counts=diag, totals=stats, scores={},
                  selective=selective_feedback())
    for arm in ARMS:
        result["scores"][arm] = {name: summarize(rows[arm, name]) for name in SECTIONS}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", help="recompute and compare with social214.json")
    args = p.parse_args()
    report = json.dumps(evaluate(), indent=2, ensure_ascii=False, allow_nan=False)
    if args.check:
        stored = Path(__file__).with_suffix(".json").read_text(encoding="utf-8")
        check(json.loads(report) == json.loads(stored), "social214.json mismatch")
        print("Verified social214.json")
    else:
        print(report)
