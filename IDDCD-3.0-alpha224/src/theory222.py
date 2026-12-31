"""Alpha 222. Exact transfer and fusion counterexamples, independent of the agent.

One episode has two independent disagreement contexts (10, 01).
A teacher leaves two proposals T and disconnects. Subsequent checks V are
observable, shared origins C and new station outcomes Z are not. Costs are
averaged over the two contexts. All probabilities and losses are rational.
"""
from argparse import ArgumentParser
from collections import defaultdict
from fractions import Fraction as Q
from itertools import combinations, product
import json
from pathlib import Path


PAIRS = tuple(product((0, 1), repeat=2))
STATES = tuple(product(PAIRS, repeat=2))  # (teacher bits, most recent checks)
P = Q(3, 4)
HALF = Q(1, 2)


def branch(q, rho):
    """Marginalize the latent rule H and the teacher's private reading W."""
    q, rho = Q(q), Q(rho)
    if not (0 <= q <= 1 and 0 <= rho <= 1):
        raise ValueError("probabilities must be in [0,1]")
    mass = defaultdict(Q)
    for h, w, v, z, c in product((0, 1), repeat=5):
        # A shared record is fixed before the demonstration, revealed later.
        t = v if c else w
        prob = HALF * (q if w == h else 1-q) * (rho if c else 1-rho)
        prob *= (P if v == h else 1-P) * (P if z == h else 1-P)
        if prob:
            mass[t, v, z, c] += prob
    return mass


def loss(action, z):
    """0 = retain, 1 = suspend. A missed failure costs twice a false alarm."""
    return 2*z if action == 0 else 1-z


def local(t, v):
    return tuple(a if a == b else 1 for a, b in zip(t, v))


def grants(t, v):
    return tuple(a == b for a, b in zip(t, v))


def decisions(t, v):
    """All routine controllers have access at most to (T,V)."""
    ok = grants(t, v)
    native = (1, 1)
    return dict(native=native, imitate=t, local=local(t, v),
                joint=t if all(ok) else native, any_match=t if any(ok) else native)


def evaluate(q, rho):
    mass = branch(q, rho)
    observed = defaultdict(Q)
    failures = defaultdict(Q)
    score = match = Q(0)
    for (t, v, z, _), weight in mass.items():
        key = f"{t}{v}"
        observed[key] += weight
        failures[key] += weight*z
        match += weight*(t == v)
        forecast = Q(3, 8) + Q(t, 4)
        score += weight*((HALF-v)**2 - (forecast-v)**2)

    risks = defaultdict(Q)
    # Minimize only after summing compatible hidden cases at each observation.
    table = defaultdict(lambda: [Q(0)]*4)
    for ((t0, v0, z0, c0), w0), ((t1, v1, z1, c1), w1) in product(mass.items(), repeat=2):
        t, v = (t0, t1), (v0, v1)
        weighted = {a: w0*w1*(loss(a[0], z0) + loss(a[1], z1))/2 for a in PAIRS}
        for name, action in decisions(t, v).items():
            risks[name] += weighted[action]
        # Extra-information comparison only. This controller can observe C.
        a0, a1 = local(t, v)
        risks["fresh_only_with_origin"] += weighted[(1 if c0 else a0, 1 if c1 else a1)]
        for j, a in enumerate(PAIRS):
            table[t, v][j] += weighted[a]
    risks["optimal_known_q_rho"] = sum(min(row) for row in table.values())
    return dict(q=q, rho=rho, observed_TV=dict(observed),
                failure_given_TV={k: failures[k]/p for k, p in observed.items()},
                agreement=match, brier_gain_vs_half=score, loss=dict(risks),
                transfer_gain=risks["native"] - risks["local"])


def ambiguity(left, right):
    """Minimax regret for two regimes with identical pre-transfer observations.

    For one random branch, the other branch carries no information about
    outcome or regime. Enumerate the 16 pure maps and their two-point mixes.
    The lowest maximum regret on a convex polygon occurs on a boundary edge.
    """
    if left["observed_TV"] != right["observed_TV"]:
        raise ValueError("the two observation distributions must agree")
    keys = sorted(left["observed_TV"])

    def regret(world, actions):
        p = world["failure_given_TV"]
        risk = sum(world["observed_TV"][k]*loss(a, p[k]) for k, a in zip(keys, actions))
        return risk - world["loss"]["optimal_known_q_rho"]

    pure = {a: (regret(left, a), regret(right, a)) for a in product((0, 1), repeat=len(keys))}
    best, keep = min((max(r), tuple(1-x for x in a)) for a, r in pure.items())
    deterministic = best
    for (a, (u, v)), (b, (s, t)) in combinations(pure.items(), 2):
        if u-v == s-t:
            continue
        weight = (t-s)/(u-v+t-s)
        if 0 < weight < 1 and weight*u + (1-weight)*s < best:
            best = weight*u + (1-weight)*s
            keep = tuple(1-weight*x-(1-weight)*y for x, y in zip(a, b))
    return dict(deterministic_single_branch_regret=deterministic, randomized_regret=best,
                keep_probability=dict(zip(keys, keep)))


def fresh_check_design(left, right, bound=Q(1, 20), limit=1000):
    """First fixed sample size meeting both errors for the empirical cost rule.

    Only accept TV=00 from independently redrawn branches. One new outcome
    per accepted branch is used for calibration, never for final evaluation.
    Each row stores unnormalized binomial probabilities as integer counts.
    """
    rates = [world["failure_given_TV"]["00"] for world in (left, right)]
    rows = [[1], [1]]
    for n in range(1, limit+1):
        k = (n-1)//3  # grant only if 2*failures < n-failures
        chance = []
        for i, p in enumerate(rates):
            a, b = p.numerator, p.denominator
            row = rows[i]
            rows[i] = [(b-a)*stay + a*step for stay, step in zip(row+[0], [0]+row)]
            chance.append(Q(sum(rows[i][:k+1]), b**n))
        miss, false_grant = 1-chance[0], chance[1]
        if max(miss, false_grant) <= bound:
            return dict(error_bound=bound, accepted_branches=n, grant_through=k,
                        miss_ppm_floor=int(miss*10**6),
                        false_grant_ppm_floor=int(false_grant*10**6))
    raise ValueError("no fixed sample size in the search range met both bounds")


def advance(state, event):
    """One additional receipt replaces the latest check in just one context."""
    t, v = state
    i, value = event
    return t, v[:i] + (value,) + v[i+1:]


def quotient(audit=False):
    """Minimize the update automaton by refining future-output equivalence."""
    groups = {s: (local(*s), grants(*s) if audit else ()) for s in STATES}
    counts = [len(set(groups.values()))]
    while True:
        signatures = {}
        nxt = {}
        for s in STATES:
            key = (groups[s], tuple(groups[advance(s, e)] for e in PAIRS))
            nxt[s] = signatures.setdefault(key, len(signatures))
        if len(signatures) == counts[-1]:
            return counts, nxt
        counts.append(len(signatures))
        groups = nxt


def compute():
    regimes = [evaluate(P, r) for r in (Q(0), Q(1, 3), Q(1))]
    alias = evaluate(HALF, Q(1, 4))
    return dict(model="Alpha 222 finite examples, separate from agent evaluation",
                cost=dict(missed_failure=2, false_alarm=1), receipt_accuracy=P,
                common_origin_sweep=regimes, indistinguishable_from_first=alias,
                minimax=ambiguity(regimes[0], alias),
                fresh_checks=fresh_check_design(regimes[0], alias),
                merge_classes=dict(states=len(STATES), actions=quotient()[0],
                                   actions_and_grants=quotient(True)[0]))


def serialized():
    return json.dumps(compute(), sort_keys=True, indent=2, default=str) + "\n"


def main():
    cli = ArgumentParser(description=__doc__)
    g = cli.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="compare with adjacent theory222.json")
    g.add_argument("--out", type=Path, help="write a new file, default stdout")
    args = cli.parse_args()
    result = serialized()
    if args.check:
        if Path(__file__).with_suffix(".json").read_text(encoding="utf-8") != result:
            raise SystemExit("Alpha 222 theory mismatch")
        print("Alpha 222 exact theory results verified")
    elif args.out:
        with args.out.open("x", encoding="utf-8") as f:
            f.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
