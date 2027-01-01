"""Alpha 225. Exact finite counterexamples, independent of the controller and its data.

Run with --check to reproduce the published rational results. All probabilities are
stipulated. Only the evaluator sees the latent route condition and paired outcomes.
"""
from argparse import ArgumentParser
from collections import defaultdict
from fractions import Fraction as Q
import json
from math import comb
from pathlib import Path


ARMS = ("00", "01", "10", "11")  # V = accept new veto, R = lift old-only freeze
ORDER = ("A", "B", "D", "C")
OLD = frozenset("AD")
VETO = frozenset("AB")
# Severe steps under a single binary, exogenous shock X. The controller never sees X.
DELAY = {"A": (2, 98), "B": (10, 10), "D": (70, 6), "C": (14, 14)}
REGIMES = (Q(31, 32), Q(29, 32))
SCENES = tuple(Q(k, 128) for k in (126, 122, 121, 119, 118, 114))


def exact(x):
    if type(x) not in (int, Q):
        raise TypeError("integer or fraction required")
    return Q(x)


def unit(x):
    x = exact(x)
    if not 0 <= x <= 1:
        raise ValueError("outside unit interval")
    return x


def plan(arm):
    if arm not in ARMS:
        raise ValueError("expected a two-bit VR assignment")
    v, r = map(int, arm)
    blocked = (set() if r else OLD) | (VETO if v else set())
    return next(site for site in ORDER if site not in blocked)


def law(p, horizon, arm):
    """Exact observable law of route and severe steps under a fixed assignment."""
    if type(horizon) is not int or horizon < 1:
        raise ValueError("positive integer horizon required")
    site, p = plan(arm), unit(p)
    records = defaultdict(Q)
    for x, probability in enumerate((1 - p, p)):
        if probability:
            records[site, min(DELAY[site][x], horizon)] += probability
    return dict(records)


def contrasts(p, horizon=192):
    """Positive means fewer severe steps, NOT a fraction and NOT a raw burden."""
    y = {a: sum(t * prob for (_, t), prob in law(p, horizon, a).items()) for a in ARMS}
    b, a, c, d = (y[arm] for arm in ARMS)
    return dict(steps=y, release_without_vote=b-a, release_with_vote=c-d,
                vote_under_freeze=b-c, vote_with_release=a-d, joint=b-d,
                interaction=a+c-b-d, joint_vs_best_single=min(a, c)-d)


def one_step(gaps):
    """Exact rational counterpart of rights223.loss and its companion severe flag."""
    if len(gaps) != 5:
        raise ValueError("expected five needs")
    d = tuple(map(unit, gaps))
    top = max(d)
    s = int(top >= Q(3, 4))
    return Q(1, 20)*sum(d) + Q(7, 20)*top + Q(3, 10)*s + Q(1, 10)*(top == 1), s


def bounds(mean_loss):
    mean_loss = unit(mean_loss)
    return max(Q(0), (20*mean_loss-9)/11), min(Q(1), 5*mean_loss/3)


def metric_example():
    def scores(path):
        values = tuple(one_step((m, 0, 0, 0, 0)) for m in path)
        cost, severe = (sum(row, Q(0))/len(row) for row in zip(*values))
        return dict(mean_loss=cost, severe=severe, envelope=bounds(cost))
    return dict(below=scores((Q(7, 10),)*4), brief=scores((Q(4, 5), 0, 0, 0)))


def forecast(groups):
    """Each score is the population mean within the available public category."""
    effects = [contrasts(p)["joint"] for p in SCENES]
    n = len(effects)
    if sorted(i for g in groups for i in g) != list(range(n)) or not all(groups):
        raise ValueError("category partition required")
    scores = [None]*n
    for g in groups:
        value = sum(effects[i] for i in g)/len(g)
        for i in g:
            scores[i] = value
    chosen = [i for i, score in enumerate(scores) if score > 0]
    err = sum((d-z)**2 for d, z in zip(effects, scores, strict=True))/n
    gain = sum((effects[i] for i in chosen), Q(0))/n
    regret = sum((abs(d) for d, z in zip(effects, scores, strict=True)
                  if (z > 0) != (d > 0)), Q(0))/n
    return dict(actual=effects, scores=scores, mse=err, approval=Q(len(chosen), n),
                gain=gain, regret=regret)


def sample_likelihood(n, successes):
    """Probabilities of one exact sequence, not probabilities of unordered counts."""
    return tuple(p**successes * (1-p)**(n-successes) for p in REGIMES)


def fixed(n, cost):
    """Value of precommitting to n independent probes and acting optimally."""
    if type(n) is not int or n < 0 or exact(cost) < 0:
        raise ValueError("invalid budget or price")
    gross = sum(comb(n, k)*max(Q(0), a-b)
                for k in range(n+1) for a, b in (sample_likelihood(n, k),))
    return gross - n*cost


def optimize(cap, cost):
    """Backward induction for two equally likely recipient types and iid evidence.

    Keys are the number n of observations already paid for and their success count.
    A tie is resolved against additional sampling, then against granting both rules.
    """
    if type(cap) is not int or cap < 0 or exact(cost) < 0:
        raise ValueError("invalid budget or price")
    gains = [contrasts(p)["joint"] for p in REGIMES]
    values, policy = {}, {}
    for n in range(cap, -1, -1):
        for k in range(n+1):
            a, b = sample_likelihood(n, k)
            posterior = a/(a+b)
            stop = posterior*gains[0] + (1-posterior)*gains[1]
            value, action = (stop, "allow") if stop > 0 else (Q(0), "hold")
            if n < cap:
                chance = posterior*REGIMES[0] + (1-posterior)*REGIMES[1]
                ask = chance*values[n+1, k+1] + (1-chance)*values[n+1, k] - cost
                if ask > value:
                    value, action = ask, "probe"
            values[n, k], policy[n, k] = value, action
    return values[0, 0], policy


def apply_policy(policy, cost, *, repeated=False):
    """Forward probability flow under fresh evidence or a copied first observation."""
    if exact(cost) < 0:
        raise ValueError("invalid price")
    rates, purchases = [], []
    for p in REGIMES:
        live = {0: Q(1)}
        n = 0
        admitted = expense = resolved = Q(0)
        while live:
            pending = defaultdict(Q)
            for k, mass in live.items():
                action = policy[n, k]
                if action == "probe":
                    expense += mass
                    chance = p if not repeated or n == 0 else Q(int(k > 0))
                    for bit, q in enumerate((1-chance, chance)):
                        if q:
                            pending[k+bit] += mass*q
                elif action in ("allow", "hold"):
                    resolved += mass
                    admitted += mass*(action == "allow")
                else:
                    raise ValueError("unexpected probe decision")
            live, n = pending, n+1
        if resolved != 1:
            raise ArithmeticError("unresolved mass")
        rates.append(admitted)
        purchases.append(expense)
    probes = sum(purchases)/2
    gross = sum(r*contrasts(p)["joint"] for r, p in zip(rates, REGIMES, strict=True))/2
    return dict(allow_by_type=rates, expected_probes=probes, gross=gross, net=gross-cost*probes)


def checking(cap=12, cost=Q(1, 64)):
    value, policy = optimize(cap, cost)
    fresh = apply_policy(policy, cost)
    if value != fresh["net"]:
        raise ArithmeticError("forward and backward calculations disagree")
    values = [fixed(n, cost) for n in range(cap+1)]
    _, once = optimize(min(cap, 1), cost)
    return dict(prior_each=Q(1, 2), regimes=REGIMES, cap=cap, cost=cost,
                best_fixed_count=values.index(max(values)), fixed_net=values,
                adaptive=fresh, copied=apply_policy(policy, cost, repeated=True),
                copied_deduplicated=apply_policy(once, cost, repeated=True))


def compute():
    high, low = REGIMES
    blind = all(law(high, 192, arm) == law(low, 192, arm) for arm in ("00", "10"))
    return dict(scope="exact stylized examples only, no simulated agent trajectories",
                vr_routes={a: plan(a) for a in ARMS}, delays=DELAY,
                horizons_at_one_eighth={str(h): contrasts(Q(1, 8), h) for h in (12, 48, 192)},
                joint={str(p): contrasts(p) for p in REGIMES}, same_frozen_law=blind,
                calibration=dict(regimes=SCENES,
                                 first=forecast(((0,), (1, 3), (2, 4), (5,))),
                                 second=forecast(((0, 1, 2), (3, 4, 5)))),
                metric=metric_example(), verification=checking())


def serialized():
    return json.dumps(compute(), default=str, sort_keys=True, indent=2) + "\n"


def main():
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--out", type=Path)
    args = cli.parse_args()
    report = serialized()
    if args.check:
        if Path(__file__).with_suffix(".json").read_text(encoding="utf-8") != report:
            raise SystemExit("theory225 mismatch")
        print("Exact route, credit, calibration and verification calculations matched")
    elif args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(report)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
