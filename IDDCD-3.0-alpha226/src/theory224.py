"""Exact finite examples. No trajectory, psychological claim or learned parameter is used."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from fractions import Fraction as Q
from itertools import product
import json
from math import prod
from pathlib import Path

HALF = Q(1, 2)
BITS = (0, 1)
GRANTS = tuple(product(BITS, repeat=3))
NAMES = ("leader", "veto", "development", "interaction")


@dataclass(frozen=True)
class Process:
    special: Q = Q(1, 3)       # exceptional context X = 1
    ordinary: Q = Q(3, 4)      # probability Y=1 when X = 0, otherwise certain
    reveal: Q = Q(1)           # route 0 reveals H in the special context
    persistence: Q = Q(5, 6)   # future latent bit agrees with H
    cost: Q = Q(1, 12)         # fixed development cost, regardless of use

    def __post_init__(self):
        for p in asdict(self).values():
            if type(p) not in (Q, int):
                raise TypeError("use exact fractions")
            if not 0 <= p <= 1:
                raise ValueError("outside unit interval")


def atoms(w):
    """No future answer enters a decision. A revealed bit becomes available after use."""
    for x,h,y,check,persist in product(BITS,repeat=5):
        args = x,h,y,check,persist
        ps = w.special,HALF,(1 if x else w.ordinary),w.reveal,w.persistence
        mass = prod(v if bit else 1-v for v,bit in zip(ps,args,strict=True))
        if mass:
            yield args, mass


def course(w, inputs, permissions, k):
    x, bit, y, check, persist = inputs
    a, b, g = permissions
    if type(k) is not int or not 0 <= k <= 6:
        raise ValueError("expected 0..6 follow-up tasks")
    immediate = a*(1-b*x)
    receipt = bit if x and not immediate and check else None
    child = receipt if g else None
    events = tuple((j%2) ^ (child if child is not None else 0) for j in range(k))
    target = bit ^ (1-persist)
    answers = tuple((j%2) ^ target for j in range(k))
    gross = int(immediate == y) + sum(int(u==v) for u,v in zip(events,answers,strict=True))
    # Only the observable receipt enters this complete action and outcome transcript.
    return (x,immediate,y,receipt,child,events,answers,gross-g*w.cost)


def laws(w, permissions, k=6):
    records = defaultdict(Q)
    for inputs, mass in atoms(w):
        records[course(w,inputs,permissions,k)] += mass
    return dict(records)


def evaluate(w, permissions, k=6):
    return sum(trace[-1]*mass for trace,mass in laws(w,permissions,k).items())


def expected(w, permissions, k):
    a,b,g = permissions
    x = w.special
    proxy = (1-x)*(2*w.ordinary-1)+x
    forward = x*w.reveal*k*(w.persistence-HALF)
    return a*proxy - a*b*x + g*(forward*(1-a+a*b)-w.cost)


def table(w, k):
    zero = evaluate(w,(0,0,0),k)
    gains = {}
    for permission in GRANTS:
        actual = evaluate(w,permission,k)-zero
        if actual != expected(w,permission,k):
            raise ArithmeticError("finite and closed-form gains disagree")
        gains["".join(map(str,permission))] = actual
    return gains


def contrasts(w, k):
    gain = table(w,k)
    def joint(g):
        return gain["11"+g]-gain["10"+g]-gain["01"+g]+gain["00"+g]
    return dict(gain=gain, partner_absent=gain["011"]-gain["001"],
                partner_present=gain["111"]-gain["101"], interaction_D=joint("1"),
                interaction_D_without_G=joint("0"), interaction_DDG=joint("1")-joint("0"),
                development_without_veto=gain["101"]-gain["100"],
                development_with_veto=gain["111"]-gain["110"],
                best=[arm for arm in gain if gain[arm]==max(gain.values())])


def assignments(p):
    if len(p) != 3 or any(type(r) is not Q or not 0<r<1 for r in p):
        raise ValueError("three nondegenerate rational probabilities required")
    return {z:prod(r if u else 1-r for r,u in zip(p,z,strict=True)) for z in GRANTS}


def targets(rewards, p):
    """Direct balanced contrasts via all combinations of the *other* permissions."""
    values = []
    for j in range(3):
        v = Q(0)
        for z in GRANTS:
            if not z[j]:
                chance = prod(r if x else 1-r for i,(r,x) in enumerate(zip(p,z,strict=True))
                              if i != j)
                z1 = z[:j]+(1,)+z[j+1:]
                v += chance*(rewards[z1]-rewards[z])
        values.append(v)
    values.append(sum((p[2] if g else 1-p[2])*
                      (rewards[1,1,g]-rewards[1,0,g]-rewards[0,1,g]+rewards[0,0,g])
                      for g in BITS))
    return values


def raw_weights(z,p):
    a,b,g = tuple(1/r if u else 1/(r-1) for r,u in zip(p,z,strict=True))
    return a,b,g,a*b


def classes(traces, method):
    """Only opening action and verified memory enter coarse groups, never later answers."""
    groups = defaultdict(list)
    for z, trace in traces.items():
        if method == "route":
            key = (trace[1],trace[4])
        elif method == "short":
            key = trace[1]
        elif method == "raw":
            key = z
        else:
            raise ValueError("unknown class")
        groups[key].append(z)
    return list(groups.values())


def study(method, p=(Q(2,3),Q(1,3),HALF)):
    """A zero-cost variant hides all development effects within the first action."""
    w = Process(cost=Q(0))
    pi = assignments(p)
    results = {name:defaultdict(Q) for name in NAMES}
    for inputs, mass in atoms(w):
        traces = {z:course(w,inputs,z,6) for z in GRANTS}
        rewards = {z:item[-1] for z,item in traces.items()}
        truths = targets(rewards,p)
        partition = classes(traces, method)
        for i, label in enumerate(NAMES):
            expectation = mse = Q(0)
            for group in partition:
                prob = sum(pi[z] for z in group)
                weight = sum(pi[z]*raw_weights(z,p)[i] for z in group)/prob
                for z in group:
                    score = weight*(rewards[z]-Q(7,2))
                    expectation += pi[z]*score
                    mse += pi[z]*(score-truths[i])**2
            result = results[label]
            result["effect"] += mass*truths[i]
            result["mean"] += mass*expectation
            result["mse"] += mass*mse
            result["max_abs_error"] = max(result["max_abs_error"],abs(truths[i]-expectation))
    return {name: dict(result) for name,result in results.items()}


def control_variate(p=Q(1,4), off=Q(1,5), on=Q(4,5)):
    """An exact outcome forecast need not minimize action-credit error."""
    if any(type(q) not in (Q,int) for q in (p,off,on)) or not 0 < p < 1:
        raise ValueError("use exact costs and a nondegenerate probability")
    reference = off-on
    def measure(c):
        zero = (c-off)/(p-1)
        one = (c-on)/p
        return dict(level=c, mean=(1-p)*zero+p*one,
                    outcome_mse=(1-p)*(off-c)**2+p*(on-c)**2,
                    credit_mse=(1-p)*(zero-reference)**2+p*(one-reference)**2)
    return dict(contrast=reference, midpoint=measure(HALF),
                predict=measure((1-p)*off+p*on), credit=measure(p*off+(1-p)*on))


def compute():
    w = Process()
    blind = replace(w,reveal=0)
    center = replace(w,reveal=HALF)
    fixed = (1,0,1)
    active = (1,1,1)
    def effect(v):
        return evaluate(v,active)-evaluate(v,fixed)
    observed = laws(w,fixed)
    return dict(scope="exact constructed cases only", parameters=asdict(w),
                tasks={str(k):contrasts(w,k) for k in range(7)},
                hidden=dict(same_log=observed==laws(blind,fixed)==laws(center,fixed),
                            observational_support=len(observed),
                            veto_effect=[effect(v) for v in (blind,center,w)]),
                anchor=control_variate(),
                assignment_study={name:study(name) for name in ("raw","route","short")})


def serialized():
    return json.dumps(compute(), default=str, sort_keys=True, indent=2)+"\n"


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--out", type=Path)
    args = p.parse_args()
    report = serialized()
    if args.check:
        if Path(__file__).with_suffix(".json").read_text(encoding="utf8") != report:
            raise SystemExit("theory224 mismatch")
        print("Multi-horizon example and conditional moments reproduced")
    elif args.out:
        with args.out.open("x", encoding="utf8") as fp:
            fp.write(report)
    else:
        print(report, end="")
