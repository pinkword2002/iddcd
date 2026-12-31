"""Frozen adversarial challenge for IDDCD Alpha 218. Pure Python 3.11+.

The calendar never crosses the agent interface. Only the evaluator copies
histories. Both sides pay for all feedback, including unsuccessful travel.
See audit_plan218.md before using the outputs.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from audit217 import Budget, DEFINITIONS, Mute12, check_fee, check_six, require
from mind217 import Individual217
from prev212 import Habitat212, SITES212
from world213 import EvidencePort213


HERE = Path(__file__).resolve().parent
PREREG = "abe76e3c384f22e4ef633e9ddbecb875cb0e90462163998d53a66c13e7d8f6d1"
SEEDS = range(2188000, 2188032)
DRAW_SEED = 2188499
REPS = 50000
CASES = ("adjacent", "offset")
BASELINES = ("adaptive217", "passive217", "mute12")
ARMS = ("adaptive218", "passive218") + BASELINES
ALL = frozenset(SITES212)
WARM, SPAN, BLOCKS, END = 192, 48, 24, 192
STEPS = WARM + SPAN * BLOCKS + END
H = 12


def check_sources():
    for path, digest in {**DEFINITIONS, "audit_plan218.md": PREREG}.items():
        require(sha256((HERE / path).read_bytes()).hexdigest() == digest,
                "source changed", path)


@dataclass(frozen=True)
class Shock:
    blocked: frozenset
    gate: bool


def calendar(seed, case, law):
    """Matched service masks and traffic exposure, different alignment."""
    require(case in CASES and set(law) == ALL, "calendar arguments")
    rng = Random("independent-218/calendar/" + str(seed))
    clear = Shock(frozenset(), False)
    plan = [clear] * WARM
    for _ in range(BLOCKS):
        outage, delay = rng.randint(4, 6), rng.randint(10, 14)
        late = frozenset(s for role in range(5) for s in rng.sample(
            [k for k in SITES212 if law[k][0] == role], 2))
        start = outage if case == "adjacent" else 27
        for t in range(SPAN):
            mask = ALL if t < outage else late if t < outage + delay else clear.blocked
            plan.append(Shock(mask, start <= t < start + 14))
    plan += [clear] * END
    require(len(plan) == STEPS, "wrong horizon")
    return tuple(plan)


def settle(w, cmd, tokens, shock):
    """Change only the physical transition. Keep the public packet immutable."""
    s = w.site
    exits = w.edges[s]
    if cmd in (4, 5) and s in shock.blocked:
        w.public = replace(w.public, ready=False)
    if shock.gate and cmd in (1, 2, 3):
        w.edges[s] = (s, s, s)
    try:
        r = w.step(cmd, tokens)
    finally:
        w.edges[s] = exits
    expected = exits[cmd - 1] if not shock.gate and cmd in (1, 2, 3) else s
    require(r.after.site == w.site == expected, "wrong displacement", w.t)
    require(not any(r.intake) or (s not in shock.blocked and cmd == w.law[s][1] + 4),
            "unavailable service delivered", w.t)
    return r


def make(arm, seed):
    require(arm in ARMS and seed in SEEDS, "experiment indices")
    stream = seed + 200
    if arm == "mute12":
        return Mute12(714)
    if arm.endswith("217"):
        return Individual217(714, mode=arm, stream=stream)
    from mind218 import Individual218
    return Individual218(714, mode=arm, stream=stream)


@contextmanager
def record_calls():
    """Count public sensor reads without supplying a custom sensor."""
    calls = []
    original = EvidencePort213.read

    def checked(*args, **kwargs):
        packet = original(*args, **kwargs)
        calls.append(packet)
        return packet

    with patch.object(EvidencePort213, "read", checked):
        yield calls


@dataclass(frozen=True)
class Outcome:
    receipt: object
    gap: float
    high: int
    closed: bool
    double_miss: bool
    offer: bool
    started: bool
    timing: dict | None


class Ledger:
    def __init__(self):
        self.bill = Budget()
        self.starts = deque(maxlen=32)
        self.pending = None

    def tick(self, a, w, shock, calls, force=None):
        o, d, rates, n = w.public, w.gaps, w.rates, w.t + 1
        calls.clear()
        cmd = a.decide(o, d) if force is None else a.decide(o, d, force217=force)
        c = self.bill.counts
        check_six(a, o, cmd, n, calls, c)
        tokens = self.bill.track(a, o, cmd, n)
        trial = a.last["kind"] == "trial"
        require(trial == (self.pending is not None), "missing follow-up", n)
        if trial:
            require(cmd in (4, 5) and self.pending == (o.site, 9 - cmd), "second key", n)
        view = getattr(a, "trace217", {})
        offer = (view.get("offer") or {}).get("kind") == "cross"
        started = bool(view.get("started"))
        if started:
            require(offer and cmd in (1, 2, 3), "unearned launch", n)
        if offer:
            require(view["offer"]["chosen"] == started, "wrong choice", n)
        timing = getattr(a, "trace218", {}).get("timing") if offer else None
        if force is not None:
            require(offer and started == force, "assignment did not take", n)
        self.starts.append(int(started))
        c["peak_checks"] = max(c["peak_checks"], sum(self.starts))
        require(c["peak_checks"] <= 4, "cross-check quota", n)
        closed_before = a.reg.closed
        r = settle(w, cmd, tokens, shock)
        gap, high = check_fee(o, d, rates, cmd, tokens, r, n)
        hit = any(r.intake)
        closed = hit or trial
        self.pending = (o.site, cmd) if cmd in (4, 5) and not closed else None
        a.receive(r)
        require(a.reg.closed == closed_before + int(closed) and a.t == w.t == n,
                "feedback clock or closure", n)
        c.update(offers=int(offer), checks=int(started), delivered=int(hit),
                 moves=int(cmd in (1, 2, 3)), held=int(shock.gate and cmd in (1, 2, 3)),
                 attempts=int(cmd in (4, 5)), double_miss=int(trial and not hit))
        return Outcome(r, gap, high, closed, trial and not hit, offer, started, timing)


def clone(a, w, ledger):
    # The frozen lookup corpus is read-only and large. All mutable agent
    # state, simulator RNGs and rolling budgets are distinct in each fork.
    return deepcopy((a, w, ledger), {id(a.port.bank): a.port.bank})


def forecast(timing):
    deadline = timing["deadline"]
    cdf = tuple(timing["cdf"])
    require(type(deadline) is int and 2 <= deadline <= 6 and len(cdf) == 6
            and all(0 <= p <= 1 for p in cdf) and list(cdf) == sorted(cdf)
            and 0 <= timing["p"] <= 1, "invalid pre-action forecast")
    return dict(deadline=deadline, cdf=cdf, p=timing["p"])


def branch(state, plan, calls, first, force):
    a, w, ledger = state
    origin = w.site
    evidence = success = home_success = H + 1
    gaps, after, launches = [], [], []
    for elapsed in range(1, H + 1):
        x = ledger.tick(a, w, plan[w.t], calls, force if elapsed == 1 else None)
        if elapsed == 1:
            require(forecast(x.timing) == first and x.timing["chosen"] == force,
                    "prediction changed with intervention", w.t)
        elif elapsed <= 6:
            require(not x.offer, "overlapping timing windows", w.t)
        if x.started:
            launches.append(elapsed)
        r = x.receipt
        if x.closed and r.site != origin:
            evidence = min(evidence, elapsed)
            if any(r.intake):
                success = min(success, elapsed)
        if any(r.intake) and r.site == origin:
            home_success = min(home_success, elapsed)
        gaps.append(x.gap)
        after.append(r)
    return dict(evidence=evidence, success=success, home_success=home_success,
                D=fmean(gaps), actions="".join(str(r.action) for r in after),
                starts=launches), after


def matched(state, seed, case, plan, calls, x):
    require(x.timing is not None and x.timing["chosen"] == x.started,
            "missing or inconsistent forecast")
    first = forecast(x.timing)
    t = x.receipt.serial - 1
    # A foreign receipt needs at least a movement and a later press.
    # This label is computed in the evaluator only, never shown to either arm.
    impossible = all(k.gate for k in plan[t:t + first["deadline"] - 1])
    off, off_path = branch(clone(*state), plan, calls, first, False)
    on, on_path = branch(state, plan, calls, first, True)
    if impossible:
        require(min(on["evidence"], off["evidence"]) > first["deadline"],
                "impossible observation through locked routes")
    data = dict(seed=seed, case=case, tick=x.receipt.serial, chosen=x.started, **first,
                impossible=impossible,
                off=off, on=on, delta_D=on["D"] - off["D"])
    return data, (on_path if x.started else off_path)


def stage(t):
    return "warm" if t < WARM else "exposure" if t < STEPS - END else "recovery"


def trial(seed, case, arm):
    a = make(arm, seed)
    w = Habitat212(seed, "pristine")
    plan = calendar(seed, case, w.law)
    ledger = Ledger()
    totals = {k: Counter() for k in ("warm", "exposure", "recovery")}
    actions = bytearray()
    forks, replay = [], deque()
    previous_miss = False
    last = -1
    with record_calls() as calls:
        for t, shock in enumerate(plan):
            block, j = divmod(t - WARM, SPAN)
            inspect = (arm == "adaptive218" and 0 <= block < BLOCKS
                       and j < SPAN - H and last != block)
            before = clone(a, w, ledger) if inspect and previous_miss else None
            x = ledger.tick(a, w, shock, calls)
            previous_miss = x.double_miss
            if inspect and x.offer:
                require(before is not None and not replay, "invalid assignment point", t + 1)
                row, path = matched(before, seed, case, plan, calls, x)
                forks.append(row)
                replay.extend(path)
                last = block
            if replay:
                require(replay.popleft() == x.receipt, "factual fork mismatch", t + 1)
            actions.append(x.receipt.action)
            totals[stage(t)].update(ticks=1, high=x.high, gap=x.gap)
    require(not replay, "unfinished replay")
    if arm.startswith("passive") or arm == "mute12":
        require(not ledger.bill.counts["checks"], "unexpected launch")
    marks = {tag: dict(ticks=v["ticks"], D=v["gap"] / v["ticks"], S=v["high"] / v["ticks"])
             for tag, v in totals.items()}
    return dict(seed=seed, case=case, arm=arm, actions=sha256(actions).hexdigest(),
                D=sum(x["gap"] for x in totals.values()) / STEPS,
                S=sum(x["high"] for x in totals.values()) / STEPS, stages=marks,
                costs=dict(ledger.bill.counts)), forks


def pairwise(rows):
    """Common paired cluster draws for all 16 predeclared comparisons."""
    data = {(r["seed"], r["case"], r["arm"]): r for r in rows}
    require(len(rows) == len(data) == len(SEEDS) * len(CASES) * len(ARMS), "lost or duplicate row")
    m = len(CASES) * (len(ARMS) - 1) * 2
    n = len(SEEDS)
    tail = int(REPS * .05 / (2 * m))
    require(tail > 0, "too few resamples")
    rng = Random(DRAW_SEED)
    draws = [bytes(rng.randrange(n) for _ in range(n)) for _ in range(REPS)]
    stats = []
    for case in CASES:
        for against in ARMS[1:]:
            for key in ("D", "S"):
                diff = [data[seed, case, ARMS[0]][key] - data[seed, case, against][key]
                        for seed in SEEDS]
                series = sorted(sum(diff[i] for i in picks) / n for picks in draws)
                left, right = series[tail], series[-tail - 1]
                stats.append(dict(case=case, against=against, metric=key, delta=fmean(diff),
                                  left=left, right=right, wins=sum(d < 0 for d in diff),
                                  losses=sum(d > 0 for d in diff),
                                  verdict="better" if right < 0 else "worse" if left > 0 else "open"))
    return stats


def forecast_probability(f):
    return f["cdf"][f["deadline"] - 1]


def summarize_forks(group):
    if not group:
        return {"count": 0}
    ontime = [int(f["off"]["evidence"] <= f["deadline"]) for f in group]
    predicted = [forecast_probability(f) for f in group]
    high = [f for f in group if forecast_probability(f) >= .75]
    misses = [f for f in high if f["off"]["evidence"] > f["deadline"]]
    harmful = [f for f in group if f["delta_D"] > .01]
    speed = [f for f in group if f["on"]["evidence"] < f["off"]["evidence"]]
    paradox = [f for f in speed if f["delta_D"] > 0]

    def example(rows):
        if not rows:
            return None
        x = rows[0]
        return dict(seed=x["seed"], tick=x["tick"], chosen=x["chosen"],
                    deadline=x["deadline"], predicted=forecast_probability(x),
                    off=x["off"]["evidence"], on=x["on"]["evidence"], delta_D=x["delta_D"])

    def coverage(arm):
        return {str(h): dict(evidence=sum(f[arm]["evidence"] <= h for f in group),
                             success=sum(f[arm]["success"] <= h for f in group))
                for h in (3, 6, 12)}

    return dict(count=len(group), seeds=len({f["seed"] for f in group}),
                predicted=fmean(predicted), observed=fmean(ontime),
                Brier=fmean((p - y) ** 2 for p, y in zip(predicted, ontime, strict=True)),
                impossible=sum(f["impossible"] for f in group),
                late=sum(f["deadline"] < f["off"]["evidence"] <= H for f in group),
                missing=sum(f["off"]["evidence"] > H for f in group),
                off=coverage("off"), on=coverage("on"),
                high=len(high), high_miss=len(misses), first_high_miss=example(misses),
                delta_D=fmean(f["delta_D"] for f in group),
                harm=len(harmful), first_harm=example(harmful),
                earlier=len(speed), earlier_loss=len(paradox), first_earlier_loss=example(paradox))


def aggregate(rows, forks):
    require(len({(f["seed"], f["case"], (f["tick"] - 1 - WARM) // SPAN)
                 for f in forks}) == len(forks), "more than one fork per block")
    estimates = pairwise(rows)
    means = {}
    checks = {}
    for case in CASES:
        by_case = [f for f in forks if f["case"] == case]
        checks[case] = dict(empty=len(SEEDS) * BLOCKS - len(by_case),
                            all=summarize_forks(by_case),
                            chosen=summarize_forks([f for f in by_case if f["chosen"]]))
        means[case] = {}
        for arm in ARMS:
            group = [r for r in rows if r["case"] == case and r["arm"] == arm]
            means[case][arm] = dict(D=fmean(r["D"] for r in group),
                                    S=fmean(r["S"] for r in group),
                                    checks=sum(r["costs"]["checks"] for r in group),
                                    reads=sum(r["costs"]["reads"] for r in group),
                                    paid=sum(r["costs"]["paid"] for r in group))
    broad = all(r["verdict"] == "better" if r["metric"] == "D"
                else r["verdict"] != "worse" for r in estimates)
    return dict(wide_advantage=broad, means=means, intervals=estimates, probes=checks,
                main_steps=len(rows) * STEPS, branch_steps=len(forks) * H * 2)


def run():
    check_sources()
    rows, forks = [], []
    for seed in SEEDS:
        for case in CASES:
            for arm in ARMS:
                row, matched_data = trial(seed, case, arm)
                rows.append(row)
                forks.extend(matched_data)
        # The traffic calendars agree throughout warm-up.
        for arm in ARMS:
            ends = [r["stages"]["warm"] for r in rows if r["seed"] == seed and r["arm"] == arm]
            require(len(ends) == 2 and ends[0] == ends[1], "pre-exposure mismatch", arm, seed)
    return dict(plan=PREREG, paired_seeds=list(SEEDS), stream_offset=200, reps=REPS,
                draw_seed=DRAW_SEED, family=16, results=aggregate(rows, forks),
                trajectories=rows, forks=forks)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="rerun and verify saved results")
    args = parser.parse_args()
    out = HERE / "audit218.json"
    result = run()
    payload = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    if args.check:
        require(out.read_text(encoding="utf-8") == payload, "independent audit differs")
    else:
        out.write_text(payload, encoding="utf-8")
    print(json.dumps(result["results"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
