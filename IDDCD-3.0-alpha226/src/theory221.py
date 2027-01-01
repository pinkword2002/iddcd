"""Alpha 221. Exact small-world counterexamples, independent of the agent.

All weights and risks use rational arithmetic. No imported simulator, fitting,
hidden seed or online callback. JSON fractions are canonical strings.
"""
from argparse import ArgumentParser
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path


def coin(p):
    if not 0 <= p <= 1:
        raise ValueError("probability outside [0,1]")
    return ((0, 1 - p), (1, p))


def reports(q_wide, q_local):
    """Marginalize both scope and whether the second report copied the first."""
    seen = {key: Q(0) for key in ("++", "+-", "-+", "--")}
    wide_positive = Q(0)
    for wide, pw in coin(Q(1, 4)):
        signal = coin(Q(3, 4) if wide else Q(1, 4))
        root = coin(q_wide if wide else q_local)
        for (same, ps), (a, pa), (fresh, pf) in product(root, signal, signal):
            b = a if same else fresh
            weight = pw * ps * pa * pf
            seen["-+"[a] + "-+"[b]] += weight
            if wide and a and b:
                wide_positive += weight
    w = wide_positive / seen["++"]
    return dict(q_wide=q_wide, q_local=q_local, observed=seen,
                wide_given_both=w, changed_given_both=w * Q(3, 4))


def joint_interval(w, d):
    """Sharp bounds for P(wide AND survives) given the two marginals."""
    return max(Q(0), w+d-1), min(w, d)


def minimax(low, high, urgency):
    """Minimize worst regret of randomizing a single suspension decision."""
    if not 0 <= low <= high <= 1 or urgency < 0:
        raise ValueError("invalid interval or urgency")
    keep_penalty = max(Q(0), urgency * high - (1-high))
    suspend_penalty = max(Q(0), (1-low) - urgency * low)
    x = keep_penalty / (keep_penalty + suspend_penalty) if keep_penalty + suspend_penalty else Q(0)
    return dict(keep=keep_penalty, suspend=suspend_penalty, suspend_probability=x,
                regret=x * suspend_penalty)


def wrong_target(urgency, estimated, true):
    """Expected excess over a decision knowing the true probability, not the outcome."""
    keep = urgency * estimated <= 1 - estimated
    k, s = urgency * true, 1 - true
    return dict(chosen="keep" if keep else "suspend", regret=(k if keep else s) - min(k, s))


# Each tree may condition only on the observed branch, never on the latent state.
# wait reports short/long/missing, probe reports local/wide. Each can be used once.
STOP = ("keep", "suspend")
ARITY = {"wait": 3, "probe": 2}
PRICE = {"wait": Q(1, 32), "probe": Q(1, 8)}


def policies(limit, channels=("probe", "wait")):
    for action in STOP:
        yield (action, ())
    if limit:
        for act in channels:
            left = tuple(ch for ch in channels if ch != act)
            children = list(policies(limit - 1, left))
            for nodes in product(children, repeat=ARITY[act]):
                yield act, nodes


def loss_line(tree, world):
    """Compute intercept and slope in urgency for ONE world, after routing observations."""
    wide, lasts, arrived = world
    obs = {"probe": wide, "wait": lasts if arrived else 2}
    slope = Q(0)
    action, children = tree
    while action not in STOP:
        slope += PRICE[action]
        action, children = children[obs[action]]
    changed = wide and lasts
    if action == "keep":
        return Q(0), slope + changed
    return Q(1 - changed), slope


def risks(limit):
    """Return all contingent plans, grouped by identical affine expected loss."""
    worlds = []
    axes = coin(Q(3, 4)), coin(Q(3, 4)), coin(Q(1, 2))
    for (w, pw), (d, pd), (a, pa) in product(*axes):
        worlds.append(((w, d, a), pw * pd * pa))
    lines = {}
    for tree in policies(limit):
        intercept = slope = Q(0)
        for state, mass in worlds:
            b, m = loss_line(tree, state)
            intercept += mass * b
            slope += mass * m
        lines.setdefault((intercept, slope), []).append(tree[0])
    return lines


def envelope(lines):
    """Intersect pairwise half-lines. Keep segments of positive length for u>=0."""
    intervals = []
    for (b, m), actions in lines.items():
        lo, hi = Q(0), None
        for c, n in lines:
            if n == m:
                if b > c:
                    hi = Q(-1)
                    break
                continue
            crossing = (c-b)/(m-n)
            if m > n:
                hi = crossing if hi is None else min(hi, crossing)
            else:
                lo = max(lo, crossing)
        if hi is None or lo < hi:
            intervals.append(dict(start=lo, end=hi, first=sorted(set(actions)), intercept=b, slope=m))
    return sorted(intervals, key=lambda s: s["start"])


def best_first(lines, u):
    """Optimal continuation after every possible first action."""
    by_first = {}
    for (b, m), actions in lines.items():
        value = b + m*u
        for action in actions:
            by_first[action] = min(by_first.get(action, value), value)
    value = min(by_first.values())
    return dict(urgency=u, optima=sorted(a for a, v in by_first.items() if v == value),
                risk=value, by_first=by_first)


def timing(limit):
    lines = risks(limit)
    levels = Q(1, 4), Q(1), Q(4, 3), Q(2), Q(4), Q(5)
    return dict(trees=sum(map(len, lines.values())), lines=len(lines),
                segments=envelope(lines), examples=[best_first(lines, u) for u in levels])


def no_correction(n):
    """Conditional hazards per eligible opportunity, given no correction so far."""
    if n < 0:
        raise ValueError("negative number of opportunities")
    fixed = harmonic = square = Q(1)
    for k in range(1, n+1):
        fixed *= 1 - Q(1, 4)
        harmonic *= 1 - Q(1, k+1)
        square *= 1 - Q(1, (k+1)**2)
    return dict(offers=n, constant=fixed, harmonic=harmonic, summable=square)


def compute():
    a = reports(Q(0), Q(1, 3))
    b = reports(Q(1), Q(0))
    lo, hi = a["changed_given_both"], b["changed_given_both"]
    return dict(
        model="Alpha 221 finite identification and timing counterexamples",
        two_positive=[reports(q, q) for q in (Q(0), Q(1, 5), Q(1))],
        same_observations=[a, b],
        risk_interval=[lo, hi],
        equal_loss_minimax=minimax(lo, hi, Q(1)),
        duration_coupling=joint_interval(a["wide_given_both"], Q(3, 4)),
        amplification=[dict(urgency=u, low_estimate=wrong_target(u, lo, hi),
                            trusted=wrong_target(u, Q(0), hi))
                       for u in (Q(1), Q(6, 5), Q(2), Q(4))],
        one=timing(1), two=timing(2),
        no_correction=[no_correction(n) for n in (1, 12, 32, 100)])


def serialized():
    return json.dumps(compute(), sort_keys=True, indent=2, default=str) + "\n"


def main():
    cli = ArgumentParser(description=__doc__)
    g = cli.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="recompute and compare to adjacent theory221.json")
    g.add_argument("--out", type=Path, help="new file only, by default write to stdout")
    args = cli.parse_args()
    result = serialized()
    if args.check:
        if Path(__file__).with_suffix(".json").read_text(encoding="utf-8") != result:
            raise SystemExit("Alpha 221 theory mismatch")
        print("Alpha 221 theory exact results verified")
    elif args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
