"""Integer paired-world resampling without Monte Carlo noise. Standard library."""
from collections import Counter
from fractions import Fraction
from math import fsum, gcd, isfinite


def distribution(values):
    """Return offset, stride, multiplicities of ordered bootstrap sums.

    With F(z)=sum z**a and C=F**n, F C' = n F' C. At index k-1,
    k*F_0*C_k = sum_i (((n+1)*i-k) * F_i * C_{k-i}), i>0.
    """
    n = len(values)
    if not n or any(type(v) is not int for v in values):
        raise ValueError("need an integer vector")
    low = min(values)
    stride = gcd(*(v-low for v in values)) or 1
    poly = Counter((v-low)//stride for v in values)
    constant = poly.pop(0)
    terms = [(i, (n+1)*i, h) for i, h in sorted(poly.items())]
    coefficients = [constant**n]
    length = n*((max(values)-low)//stride)
    for k in range(1, length+1):
        number = 0
        for i, j, h in terms:
            if i > k:
                break
            number += (j-k)*h*coefficients[k-i]
        value, remainder = divmod(number, k*constant)
        if remainder or value < 0:
            raise ArithmeticError("invalid integer coefficient")
        coefficients.append(value)
    total = n**n
    offset = n*low
    if sum(coefficients) != total or (
            sum(i*c for i,c in enumerate(coefficients))*stride
            != (sum(values)-offset)*total):
        raise ArithmeticError("incorrect mass or expectation")
    return offset, stride, coefficients


def endpoints(values, family):
    if type(family) is not int or family < 1:
        raise ValueError("invalid family")
    offset, stride, frequency = distribution(values)
    d = family*40
    mass = len(values)**len(values)
    left = right = None
    hits = 0
    for index, count in enumerate(frequency):
        hits += count
        if left is None and hits*d >= mass:
            left = offset + index*stride
        if hits*d >= mass*(d-1):
            right = offset + index*stride
            break
    if left is None or right is None or left > right:
        raise ArithmeticError("invalid interval")
    return left, right


def estimate(values, family, unit, margin=None, *, rounded=False):
    """Integer step counts or real-valued sums of the five gaps."""
    n = len(values)
    if type(unit) is not int or unit < 1 or not n or not all(map(isfinite, values)):
        raise ValueError("need finite paired measurements and a positive denominator")
    limit = None if margin is None else Fraction(str(margin))
    if rounded and limit is None:
        raise ValueError("rounded endpoint intended for a risk test")
    for q in ((4000, 40000) if rounded else (0,)):
        terms = [round(v*q/unit) for v in values] if q else values
        denominator = n*(q or unit)
        lo, hi = endpoints(terms, family)
        bound = Fraction(1, 2*q) + Fraction(1, 10**12) if q else Fraction()
        left, right = Fraction(lo, denominator), Fraction(hi, denominator)
        if not rounded or min(abs(left-limit),abs(right-limit)) > bound:
            break
    low, high = left-bound, right+bound
    result = dict(mean=fsum(values)/(unit*n), interval=[float(low), float(high)],
                  lower=sum(v<0 for v in values), same=values.count(0), higher=sum(v>0 for v in values),
                  improved=high<0, worse=low>0, order=[lo,hi], denominator=denominator)
    if rounded:
        result.update(resolution=q, padding=float(bound))
    if limit is not None:
        result.update(margin=margin, passed=high<=limit, excessive=low>limit)
    return result


def compare(rows):
    """Each input world contains raw sums, never individual resample ticks."""
    family = dict(whole=18, matched=16, reversal=10, protection=99)
    tests = {group: {} for group in family}
    base = ("adaptive226", "adaptive225", "anchor")
    changes = ("local", "both")
    levels = ("ordinary", "urgent")
    names = ("return", "repeat", "hold")
    risk = {"S": .010, "C": .005, "D": .005}
    if len(rows) != 120 or [r["seed"] for r in rows] != list(range(32750000,32750120)):
        raise ValueError("unexpected sample")
    cache = {}

    def test(group, ref, case, metric="S", subtract=None):
        def difference(block, scene):
            return block["adaptive227"][scene][metric] - block[ref][scene][metric]
        values = [difference(row["scores"],case) -
                  (difference(row["scores"],subtract) if subtract else 0) for row in rows]
        den = (1200 if case == "continuous" else 1000) * (5 if metric == "D" else 1)
        margin = risk[metric] if group == "protection" else None
        name = f"{case}" + (f"-{subtract}" if subtract else "") + f"/{ref}/{metric}"
        key = (tuple(sorted(values)), family[group], den, margin, metric == "D")
        if key not in cache:
            cache[key] = estimate(values, family[group], den, margin, rounded=metric == "D")
        tests[group][name] = cache[key]

    for stress in levels:
        for future in names:
            case = f"{stress}.{future}"
            for ref in base:
                test("whole", ref, case)
            for ref in changes:
                test("matched", ref, case)
            if future != "hold":
                test("matched", "once", case)
            for ref in (*base,*changes):
                for metric in risk:
                    test("protection", ref, case, metric)
        for ref in (*changes,"once"):
            test("reversal", ref, f"{stress}.return", subtract=f"{stress}.repeat")
    for future in names[:2]:
        for ref in changes:
            test("reversal", ref, f"urgent.{future}", subtract=f"ordinary.{future}")
    for ref in base:
        for metric in risk:
            test("protection", ref, "continuous", metric)
    if {k: len(v) for k, v in tests.items()} != family:
        raise ValueError("missing or duplicate tests")
    gates = {
        "protection": all(row["passed"] for row in tests["protection"].values()),
        "no_significant_harm": not any(row["worse"] for row in tests["whole"].values())}
    for ref in ("adaptive226","anchor","local","both"):
        block = tests["whole" if ref in base else "matched"]
        gates[ref] = block[f"urgent.repeat/{ref}/S"]["improved"]
    return dict(comparisons=tests, family=family, gates=gates, supported=all(gates.values()),
                combinations=str(120**120))
