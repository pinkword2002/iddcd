"""Numerical sensitivity of the registered upper endpoints, never a new gate.

The 58-test risk family resolves each extreme tail with roughly 22 draws in
the original analysis. Reuse the sealed per-world *pairs*, generate 500,000
new paired draws and examine the conditional tail mass at the decision
threshold. A binomial test here measures Monte Carlo uncertainty only.
"""
from argparse import ArgumentParser
from fractions import Fraction
from math import fsum
import json

from cross226 import families, sample_totals, SIZE, GROUPS, CUT, percentile_bounds
from data219 import HERE,digest
from analysis225 import finalize


REPS = 500000
SEEDS = dict(main=32629731,guard=32629732,long=32629733)


def boundaries(n, family, tests):
    """Exact binomial tails at p = 1/(40*family), up to floating roundoff.

    Start at the mode and recurse in both directions. The lower critical
    count is the largest k with P(X<=k)<=alpha/(2*tests), and the upper
    bound analogously uses P(X>=k). Discrete boundary ties are left open.
    """
    den = 40*family
    mode = (n+1)//den
    masses = {mode:1.}
    for k in range(mode,0,-1):
        masses[k-1] = masses[k]*k*(den-1)/(n-k+1)
        if masses[k-1]<1.e-90:
            break
    for k in range(mode,n):
        masses[k+1] = masses[k]*(n-k)/((k+1)*(den-1))
        if masses[k+1]<1.e-90:
            break
    target = fsum(masses.values())/(40*tests)
    def tail(reverse):
        cumul = 0.
        for k in sorted(masses,reverse=reverse):
            cumul += masses[k]
            if cumul>=target:
                return k+(1 if reverse else -1)
        raise AssertionError("missing probability mass")
    return tail(False),tail(True)


def integerize(row, group, metric):
    values = row["delta"]
    if metric=="D":
        terms = [x.as_integer_ratio() for x in values]
        scale = max(b for a,b in terms)
        return [a*(scale//b) for a,b in terms],scale
    steps = GROUPS[group][2]-CUT
    scale = (4 if group=="main" else 1)*(steps if metric in ("S","C") else 1)
    codes = [round(v*scale) for v in values]
    if any(c/scale!=x for c,x in zip(codes,values,strict=True)):
        raise ValueError("bad count encoding")
    return codes,scale


def calculate(report,repeats=REPS):
    specs = list(families())
    critical = {k:list(boundaries(repeats,v,len(specs))) for k,v in SIZE.items()}
    rows,unstable,changed = {},[],[]
    for group,seed in SEEDS.items():
        tests = [r for r in specs if r[2]==group]
        pairs = [report["paired"][family][name] for family,name,*_ in tests]
        if not all(p["seed"]==pairs[0]["seed"] for p in pairs):
            raise ValueError("unpaired")
        encoded = [integerize(q,group,t[-1]) for t,q in zip(tests,pairs,strict=True)]
        batches = sample_totals([x for x,_ in encoded],seed,repeats)
        for spec,(counts,scale),samples in zip(tests,encoded,batches,strict=True):
            family,key = spec[:2]
            tag = family+"/"+key
            base = report["comparisons"][family][key]
            margin = Fraction(str(base["margin"]))
            unit = scale*len(counts)
            threshold = margin*unit
            minimum = (-(-threshold.numerator//threshold.denominator) if base["strict"]
                       else threshold.numerator//threshold.denominator+1)
            hits = sum(v>=minimum for v in samples)
            below,above = critical[family]
            decision = "below" if hits<=below else "above" if hits>=above else "near"
            left,right = percentile_bounds(samples,unit,SIZE[family])
            passed = right<margin if base["strict"] else right<=margin
            if passed!=base["passed"]:
                changed.append(tag)
            if decision=="near" or (decision=="below")!=base["passed"]:
                unstable.append(tag)
            rows[tag]=dict(tail_count=hits,status=decision,initial=base["passed"],replicated=passed,
                           interval=[float(left),float(right)])
    if len(rows)!=sum(SIZE.values()):
        raise ValueError("family coverage")
    return dict(critical=critical,comparisons=rows,review=unstable,flip=changed,reps=repeats,seeds=SEEDS)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    args=p.parse_args()
    raw=HERE/"cross226.json"
    report=json.loads(raw.read_bytes())
    if report["statistics"]!=digest(HERE/"stats226.json"):
        raise ValueError("different comparison vectors")
    result=calculate(report)
    result.update(data=digest(raw),code=digest(HERE/"sensitivity226.py"))
    finalize("sensitivity226.json",result,args.write)
    print("MC-sensitive comparisons",result["review"],"changed",result["flip"])
