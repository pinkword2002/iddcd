"""Exact timing counterexamples. No simulator, learner, fitted inputs or RNG.

A window type is announced before each independent window. Its natural arrival
is hidden. While waiting, all that can be learned is whether it has arrived.
Time t counts completed waits. Checking commits all remaining work until the
check returns, consumes one credit and cannot be interrupted by a natural hit.
"""
from dataclasses import dataclass, replace
from fractions import Fraction as Q
from functools import cache
from itertools import product
import json

H = 4
NEVER = None


@dataclass(frozen=True)
class Window:
    weights: tuple  # event at step 1,...,4, or no event by step 4
    lag: int = 1
    fee: Q = Q(1, 2)
    lost_per_tick: Q = Q(1)

    def __post_init__(self):
        if (not isinstance(self.weights, tuple) or len(self.weights) != H+1
                or any(type(w) is not int or w < 0 for w in self.weights)
                or not sum(self.weights)):
            raise ValueError("invalid arrival distribution")
        if type(self.lag) is not int or not 1 <= self.lag <= H:
            raise ValueError("invalid check lag")
        for amount in (self.fee, self.lost_per_tick):
            if type(amount) not in (int, Q) or amount < 0:
                raise ValueError("expected a nonnegative exact cost")

    @property
    def cost(self):
        return self.fee + self.lag * self.lost_per_tick

    @property
    def delays(self):
        return (NEVER, *range(H+1-self.lag))


A = Window((2, 0, 0, 1, 1))
B = Window((0, 3, 0, 0, 1))
C = Window((0, 0, 0, 2, 2))


def validate(stages, credits):
    if (type(credits) is not int or credits < 0 or
            any(not menu or not all(isinstance(w, Window) for w in menu)
                for menu in stages)):
        raise ValueError("invalid menu or initial budget")


def bellman(stages, credits):
    """Conditional recursion. Only the current type and absence so far are observed."""
    validate(stages, credits)

    @cache
    def entry(i, b):
        if i == len(stages):
            return Q(0)
        menu = stages[i]
        return sum(decide(i, b, w, 0) for w in menu) / len(menu)

    @cache
    def decide(i, b, w, t):
        future = entry(i+1, b)
        if t == H:
            return future
        p = Q(w.weights[t], sum(w.weights[t:]))
        wait = p * (H-t + future)
        if p < 1:
            wait += (1-p) * decide(i, b, w, t+1)
        if b == 0 or t+w.lag > H:
            return wait
        use = H+1-t-w.lag - w.cost + entry(i+1, b-1)
        return max(wait, use)

    return entry(0, credits)


def enumerate_plans(stages, credits):
    """Check by pure plans and complete paths, with no Bellman recursion.

    An unresolved type has a single possible history up to each waiting time.
    Thus a deterministic strategy picks a first delay (or never) per stage,
    announced type and remaining budget. Earlier windows are independent.
    """
    validate(stages, credits)
    states = [(i, j, b)
              for i, menu in enumerate(stages) for j in range(len(menu))
              for b in range(max(1, credits-i), credits+1)]
    choices = [stages[i][j].delays for i, j, _ in states]
    outcomes = [[(j, arrival, w, Q(m, len(menu)*sum(w.weights)))
                 for j, w in enumerate(menu)
                 for arrival, m in enumerate(w.weights, 1) if m]
                for menu in stages]
    paths = tuple(product(*outcomes))

    def score(plan):
        expected = Q(0)
        for path in paths:
            p, gain, b = Q(1), Q(0), credits
            for i, (j, arrival, w, mass) in enumerate(path):
                p *= mass
                d = plan[i, j, b] if b else NEVER
                if d is not NEVER and d < arrival:
                    gain += H+1-(d+w.lag)-w.fee-w.lag*w.lost_per_tick
                    b -= 1
                elif arrival <= H:
                    gain += H+1-arrival
            expected += p * gain
        return expected

    controls = {}
    for d in (NEVER, *range(H)):
        if all(d in values for values in choices):
            controls["never" if d is NEVER else str(d)] = score(dict.fromkeys(states, d))
    best, n = None, 0
    for plan in product(*choices):
        v = score(dict(zip(states, plan, strict=True)))
        n += 1
        if best is None or v > best:
            best = v
    return dict(paths=len(paths), plans=n, dynamic=best, fixed=controls)


def gain(w, delay, shadow=Q(0)):
    """Ex ante incremental value over no check. Shadow is paid only on use."""
    if type(shadow) not in (int, Q) or shadow < 0:
        raise ValueError("expected a nonnegative exact shadow price")
    if delay is not NEVER and (type(delay) is not int or delay not in w.delays):
        raise ValueError("the check would miss the deadline")
    if delay is NEVER:
        return Q(0)
    return sum(Q(m, sum(w.weights)) * (t - delay - w.lag - w.cost - shadow)
               for t, m in enumerate(w.weights, 1) if t > delay)


def case(stages, credits):
    row = enumerate_plans(stages, credits)
    if row["dynamic"] != bellman(stages, credits):
        raise ArithmeticError("path enumeration and Bellman recursion disagree")
    row["credits"] = credits
    row["best_fixed_gap"] = row["dynamic"] - max(row["fixed"].values())
    if credits and stages:
        future = bellman(stages[1:], credits)
        shadow = future - bellman(stages[1:], credits-1)
        row["next_credit_value"] = shadow
        row["first_delays"] = []
        check = Q(0)
        for w in stages[0]:
            baseline = sum(Q(m*(H+1-t), sum(w.weights))
                           for t, m in enumerate(w.weights, 1))
            scores = {d: gain(w, d, shadow) for d in w.delays}
            best = max(scores.values())
            row["first_delays"].append([d for d, v in scores.items() if v == best])
            check += future + baseline + best
        if check / len(stages[0]) != row["dynamic"]:
            raise ArithmeticError("shadow price formula disagrees")
    return row


def grid():
    """All 70 laws with four equal atoms over five outcomes, two lags and three costs."""
    rows, plans = 0, 0
    for weights in product(range(5), repeat=H+1):
        if sum(weights) != 4:
            continue
        for lag, cost in product((1, 2), (Q(0), Q(1), Q(2))):
            w = Window(weights, lag=lag, lost_per_tick=cost)
            r = case(((w,),), 1)
            if r["best_fixed_gap"] != 0:
                raise ArithmeticError("without type variation a fixed delay must suffice")
            rows += 1
            plans += r["plans"]
    return dict(single_windows=rows, plans=plans)


def report():
    mixture = Window(tuple(x+y for x, y in zip(A.weights, B.weights, strict=True)))
    variants = dict(A=A, B=B, C=C, hidden_A_or_B=mixture,
                    B_slow_same_total=replace(B, lag=2, lost_per_tick=Q(1, 2)),
                    B_dear=replace(B, lost_per_tick=Q(2)))
    parameters = {}
    cases = {}
    for name, w in variants.items():
        hits = sum(w.weights[:-1])
        parameters[name] = dict(weights=w.weights, lag=w.lag, fee=w.fee,
                                lost_per_tick=w.lost_per_tick, cost=w.cost,
                                by_deadline=Q(hits, sum(w.weights)),
                                mean_if_arrived=Q(sum(t*m for t, m in
                                    enumerate(w.weights[:-1], 1)), hits))
        cases[name] = case(((w,),), 1)
    cases["announced_A_or_B"] = case(((A, B),), 1)
    for credits in (0, 1, 2):
        cases["B_then_C_"+str(credits)] = case(((B,), (C,)), credits)
    cases["announced_AB_then_BC"] = case(((A, B), (B, C)), 1)
    if cases["hidden_A_or_B"]["dynamic"] != max(cases["announced_A_or_B"]["fixed"].values()):
        raise ArithmeticError("the type-blind mixture should recover the fixed bound")
    prices = {str(s): {"never" if d is NEVER else str(d): gain(B, d, s)
                       for d in B.delays}
              for s in (Q(0), Q(1, 6), Q(1, 3), Q(1, 2), Q(2))}
    return dict(horizon=H, parameters=parameters, cases=cases, exhaustive=grid(),
                B_upside_over_waiting_by_shadow_price=prices,
                format="Fractions as exact strings. Delays count waits. null means never.")


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True, default=str))
