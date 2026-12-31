"""Exact two-step identification and coalition examples, independent of IDDCD trajectories."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from fractions import Fraction as Q
from itertools import permutations, product
from math import prod
from pathlib import Path
import json


HALF = Q(1, 2)
BITS = (0, 1)
ARMS = tuple(product(BITS, repeat=2))


def legal(bits):
    """Minimal admissibility of stored permissions. A particular engine may narrow this set."""
    e, a, p, d, g = bits
    return all(x in BITS for x in bits) and d <= p <= a <= e and g <= e


@dataclass(frozen=True)
class World:
    p: Q = Q(5, 8)   # parent accuracy in step 0
    r: Q = Q(7, 8)   # probability the latent relation persists
    u: Q = Q(1)      # receive verification on (context=1, action=0)
    v: Q = Q(0)      # receive verification on (context=1, action=1)
    cost: Q = Q(1, 16)
    discount: Q = Q(1)

    def __post_init__(self):
        if any(not isinstance(x, (int, Q)) for x in asdict(self).values()):
            raise TypeError("exact inputs only")
        if self.cost < 0 or any(not 0 <= x <= 1 for x in (self.p, self.r, self.u, self.v, self.discount)):
            raise ValueError("invalid probability, discount or cost")


def atoms(w):
    """Only the selected verification channel is observed. The other is for enumeration."""
    prob = (HALF, HALF, 1 - w.p, 1 - w.r, w.u, w.v)
    for row in product(BITS, repeat=6):
        mass = prod(t if i else 1-t for i, t in zip(row, prob))
        if mass:
            yield row, mass


def outcome(w, row, d, g, *, reuse=False, family=False):
    """The immediate score and true targets are released only after the second choice."""
    x0, x1, latent, flip, report0, report1 = row
    y0 = x0 ^ latent
    y1 = x1 ^ latent ^ flip
    a0 = x0 if d else 0
    # 'reuse' deliberately gives the counterfactual the factual arm's receipt.
    seen = (not x0) or (report1 if reuse or a0 else report0)
    receipt = y0 if seen else None
    child_allowed = g and seen and (d or not family)
    a1 = x1 ^ x0 ^ receipt if child_allowed else 0
    reward = int(a0 == y0) + w.discount * int(a1 == y1) - g*w.cost
    log = (x0, a0, receipt, x1, a1, y0, y1, reward)
    return log


def distribution(w, d, g, *, reuse=False, family=False):
    mass = defaultdict(Q)
    for row, prob in atoms(w):
        mass[outcome(w, row, d, g, reuse=reuse, family=family)] += prob
    return dict(mass)


def value(w, d, g, *, reuse=False, family=False):
    logs = distribution(w, d, g, reuse=reuse, family=family)
    return sum(row[-1]*prob for row, prob in logs.items())


def table(w):
    """Ex ante gains vs 00, with E=A=P=1 in all four arms."""
    reference = value(w, 0, 0)
    return {f"{d}{g}": value(w, d, g) - reference for d, g in ARMS}


def formula(w):
    b = w.p - HALF
    z = w.discount * (w.r - HALF)
    h = z * (1 + w.u) * HALF - w.cost
    interaction = z * (w.v - w.u) * HALF
    return {f"{d}{g}": d*b + g*h + d*g*interaction for d, g in ARMS}


def randomized(w, coupling=Q(0)):
    """Exact population means under contextual randomization, and per-window HT variance."""
    if not isinstance(coupling, (int, Q)) or abs(coupling) >= Q(1,8):
        raise ValueError("positive joint propensities required")
    weighted, naive, assigned, wrong = (defaultdict(Q) for _ in range(4))
    marginal = {"D": Q(0), "G": Q(0)}
    moments = {offset: [Q(0), Q(0)] for offset in (0, 1)}
    for row, prob in atoms(w):
        pd = Q(3, 4) if row[0] == 0 else Q(1, 4)
        for d, g in ARMS:
            arm = f"{d}{g}"
            separate = HALF * (pd if d else 1-pd)
            pi = separate + (coupling if d == g else -coupling)
            mass = prob * pi
            result = outcome(w, row, d, g)[-1]
            weighted[arm] += mass * result / pi
            wrong[arm] += mass * result / separate
            naive[arm] += mass * result
            assigned[arm] += mass
            marginal["D"] += mass * (2*d-1) * result / (2*separate)
            marginal["G"] += mass * (2*g-1) * result / HALF
            for offset, terms in moments.items():
                score = g * (2*d-1) * (result-offset) / pi
                terms[0] += mass * score
                terms[1] += mass * score**2
    estimates = dict(raw={a: naive[a]/assigned[a] for a in assigned},
                     product_ipw=dict(wrong), ipw=dict(weighted))
    return dict(means=estimates, marginal_assuming_independence=marginal,
                decision_given_growth={m: y["11"] - y["01"] for m, y in estimates.items()},
                interaction={m: y["11"]-y["10"]-y["01"]+y["00"] for m,y in estimates.items()},
                score={a: dict(mean=r, variance=q-r*r) for a,(r,q) in moments.items()})


def station_masks():
    """Station-level substitution need not survive a third, opposing proposal."""
    # Per station (keep, suspend) in hundredths. Max weight on each side.
    personal = ((0,0), (0,8))
    candidates = {"W": ((0,10), (0,0)), "S": ((0,20), (0,0)), "K": ((9,0), (9,0))}
    profiles = {}
    for bits in product(BITS, repeat=3):
        ids = "".join(k for k,b in zip(candidates,bits) if b)
        selected = [personal] + [candidates[k] for k in ids]
        profiles[ids or "none"] = "".join(str(int(max(z[1] for z in group)
                                                    - max(z[0] for z in group) > 6))
                                          for group in zip(*selected))
    return profiles


def allocation(values, copies, grouped):
    """Exact Shapley or Owen value. D copies are interchangeable in every coalition."""
    if copies not in range(1, 7):
        raise ValueError("use 1..6 copies in this finite enumerator")
    totals = [Q(0)] * (copies+1)  # last index denotes development
    count = 0
    for order in permutations(range(copies+1)):
        if grouped and order[0] != copies and order[-1] != copies:
            continue
        count += 1
        d = g = 0
        prev = values["00"]
        for i in order:
            if i == copies:
                g = 1
            else:
                d = 1
            now = values[f"{d}{g}"]
            totals[i] += now-prev
            prev = now
    return dict(decision_sum=sum(totals[:-1])/count,
                per_copy=[v/count for v in totals[:-1]], development=totals[-1]/count)


def describe(w):
    v = table(w)
    if v != formula(w):
        raise ArithmeticError("closed form and enumeration disagree")
    return dict(parameters=asdict(w), gain=v,
                decision_with_development=v["11"]-v["01"],
                development_with_decision=v["11"]-v["10"],
                interaction=v["11"]-v["01"]-v["10"]+v["00"],
                best=[a for a in v if v[a] == max(v.values())])


def compute():
    a = World()
    b = replace(a, u=0)
    worlds = dict(A=a, B=b, complement=replace(a, p=Q(3, 8), u=0, v=1, cost=Q(7, 32)),
                  reversal=replace(a, r=Q(1, 8)), short_horizon=replace(a, discount=Q(1, 4)),
                  break_even=replace(a, u=Q(2, 3)))
    v = table(a)
    obs = distribution(a, 1, 1)
    return dict(scope="Constructed exact example only. Not agent performance or human observations.",
                permissions_EAPDG=["".join(map(str, bits))
                                   for bits in product(BITS, repeat=5) if legal(bits)],
                worlds={name: describe(w) for name, w in worlds.items()},
                station_masks=station_masks(),
                family_gate_A={f"{d}{g}": value(a,d,g,family=True) - value(a,0,0)
                               for d,g in ARMS},
                identification=dict(equal_factual_logs=obs == distribution(b, 1, 1),
                                    log_support=len(obs),
                                    effect_bounds=[value(w, 1, 1)-value(w, 0, 1) for w in (a, b)],
                                    reused_effect_A=value(a, 1, 1)-value(a, 0, 1, reuse=True),
                                    independent_grants=randomized(a),
                                    dependent_grants=randomized(a, Q(1,16))),
                credit_A={k: dict(single_last=v["11"]-v["01" if k==1 else "11"],
                                   group_last=v["11"]-v["01"],
                                   shapley=allocation(v, k, False), owen=allocation(v, k, True))
                          for k in (1, 2, 4)})


def serialized():
    return json.dumps(compute(), default=str, sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--out", type=Path)
    opts = p.parse_args()
    data = serialized()
    if opts.check:
        if Path(__file__).with_suffix(".json").read_text(encoding="utf8") != data:
            raise SystemExit("theory223 mismatch")
        print("Alpha 223 exact finite model verified")
    elif opts.out:
        with opts.out.open("x", encoding="utf8") as f:
            f.write(data)
    else:
        print(data, end="")
