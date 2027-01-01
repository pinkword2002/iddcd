"""Exact finite examples for Alpha 226. No controller, calendar or sample data."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path


def supports():
    """1 = changed. Enumerate times 1..9, keeping time zero at baseline."""
    paths = [(0, *p) for p in product((0, 1), repeat=9)]
    single = {p for p in paths if sum(a < b for a, b in zip(p, p[1:])) <= 1}
    seen = [x for x in paths if (x[2], x[5], x[8]) == (1, 1, 0)]
    report = {}
    for once, shared in product((False, True), repeat=2):
        label = ("single" if once else "repeat") + ("_joint" if shared else "_separate")
        rows = []
        for x in seen:
            if once and x not in single:
                continue
            start = 1 + max(t for t in range(2) if x[t] == 0)
            end = x.index(0, 3)
            others = (x,) if shared else (single if once else paths)
            for y in others:
                restored = any(y[1:8]) and not any(x[8:] + y[8:])
                rows.append((end-start, end-2, 1-x[9], 1-y[9], int(restored)))
        names = ("width", "remaining", "x_valid_9", "y_valid_9", "both_returned_8_9")
        report[label] = dict(paths=len(rows), **{
            k: sorted(set(values)) for k, values in zip(names, zip(*rows), strict=True)})
    return report


def cdf_bounds(intervals, horizon):
    """Bounds for the empirical CDF. A missing upper end is right censoring."""
    rows = tuple(intervals)
    if not rows or any(l < 1 or (u is not None and u < l) for l, u in rows):
        raise ValueError("nonempty positive time intervals required")
    forced = sum(u is not None and u <= horizon for _, u in rows)
    possible = sum(l <= horizon for l, _ in rows)
    return Q(forced, len(rows)), Q(possible, len(rows))


# Whether to read at 3, then the set of observations that trigger a read at 4.
POLICIES = {"none": (False, ()), "4": (False, (None,)), "3": (True, ()),
            "3_then_4_if_old": (True, (0,)), "3_then_4_if_changed": (True, (1,)),
            "both": (True, (0, 1))}


def trace(world, policy):
    """Return the observed law (counts out of two) and the realized mean duration."""
    read3, trigger = POLICIES[policy]
    mass = Counter()
    total = 0
    for u in (0, 1):
        x3 = u
        x4 = {"same": u, "opposite": 1-u, "reactive": u if read3 else 1-u}[world]
        first = x3 if read3 else None
        second = x4 if first in trigger else None
        mass[first, second] += 1
        total += 1 + (x3, x4, 1, 0).index(0)  # time 5 changed, 6 restored
    return mass, Q(total, 2)


def interventions():
    result = {}
    for w in ("same", "opposite", "reactive"):
        result[w] = dict(natural_mean=trace(w, "none")[1], both_mean=trace(w, "both")[1],
                         distinguished_from_same_by=[
                             p for p in POLICIES if trace(w, p)[0] != trace("same", p)[0]])
    return result


def release(old, changed):
    """Assigned-route probabilities. Missing receipts can hide either label."""
    if any(type(x) not in (int, Q) for x in (old, changed)):
        raise TypeError("exact probabilities required")
    if min(old, changed) < 0 or old + changed > 1:
        raise ValueError("invalid observation law")
    low, high = Q(old), 1-Q(changed)
    worst, best = 5*low-3, 5*high-3
    a, b = max(0, -worst), max(0, best)
    choice = b/(a+b) if a+b else Q(0)
    return dict(valid=[low, high], gain=[worst, best], delivery_gain=worst,
                complete_only=low/(old+changed) if old+changed else None,
                minimax_open=choice, regret=a*choice)


def hold(rule, age, confirmation=None):
    """One conflict and at most one qualifying confirmation. True means held."""
    span, tail = rule
    if confirmation is not None and confirmation <= age:
        span = min(span, confirmation+tail)
    return age < span


def identify(ask):
    """Only nine answer bits are returned by the black box, one per query."""
    queries = []

    def find(lo, hi, confirmation):
        while lo < hi:
            mid = (lo+hi)//2
            age = mid if confirmation is None else mid+confirmation
            bit = ask(age, confirmation)
            if type(bit) is not bool:
                raise TypeError("expected one mask bit")
            queries.append([age, confirmation, int(bit)])
            if bit:
                lo = mid+1
            else:
                hi = mid
        return lo

    rule = (find(16, 47, None), find(0, 15, 1))
    return rule, queries


def revise(prior, last_wrong, first_right):
    """Project onto the feasible deadlines of a deterministic single change."""
    if not 0 <= last_wrong < first_right:
        raise ValueError("empty interval, reconsider the single-change model")
    return min(first_right, max(last_wrong+1, prior))


def adaptation():
    """Local probes come from distinct episodes with the same context deadline."""
    def cost(cutoff, d, age):
        return 2*(d <= age < cutoff) + 3*(cutoff <= age < d)

    fitted, q1 = identify(lambda a, c: hold((24, 6), a, c))
    other, q2 = identify(lambda a, c: hold((25, 7), a, c))
    if [q[:2] for q in q1] != [q[:2] for q in q2]:
        raise ArithmeticError("changed input histories")
    probes = ((8, 15), (29, 36))  # wrong, correct in two public contexts
    deadlines = {"teacher": [fitted[0]]*2,
                 "revised": [revise(fitted[0], *p) for p in probes],
                 "local_only": [b for _, b in probes]}
    sources = (fitted, other)
    revised = [(revise(h, *probes[1]), k) for h, k in sources]
    losses = {name: set() for name in deadlines}
    gain = set()
    for truth in product(*(range(a+1, b+1) for a, b in probes)):
        for name, policy in deadlines.items():
            loss = sum(cost(cutoff, d, age)
                       for cutoff, d in zip(policy, truth, strict=True) for age in (18, 26))
            losses[name].add(loss)
        d = truth[1]
        gain.add(cost(deadlines["local_only"][1], d, 32)-cost(deadlines["revised"][1], d, 32))
    return dict(decoded=sources, queries=[q1, q2],
                hold_age24_confirm18=[hold(r, 24, 18) for r in sources],
                late_revised=revised,
                hold_age26_confirm20=dict(before=[hold(r, 26, 20) for r in sources],
                                           after=[hold(r, 26, 20) for r in revised]),
                probes=probes, deadlines=deadlines, test_ages=[18, 26],
                losses={k: sorted(v) for k, v in losses.items()},
                revised_vs_local_late_age32=sorted(gain))


def serialized():
    report = dict(scope="Exact constructions only. No Alpha 226 performance estimates.",
                  paths=supports(), interventions=interventions(),
                  cdf_at_4=cdf_bounds([(4, 6), (1, 2), (3, None)], 4),
                  incomplete=release(Q(1, 2), Q(1, 4)), transfer=adaptation())
    return json.dumps(report, default=str, sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = serialized()
    if args.check:
        if Path(__file__).with_suffix(".json").read_text(encoding="utf-8") != result:
            raise SystemExit("theory226 mismatch")
        print("Exact temporal, intervention, release and transfer results matched")
    elif args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(result)
    else:
        print(result, end="")
