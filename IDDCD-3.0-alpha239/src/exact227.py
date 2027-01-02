"""Paired bootstrap with deterministic integer quantiles or outward rounding.

The coefficient recurrence is shared with the independent stress audit. It
counts ordered resamples under the empirical distribution. No normality or
independence of steps within a world is assumed. Coverage in a population
is approximate even when the finite empirical distribution is counted exactly.
"""
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import fsum, isfinite
from audit227_exact import endpoints


@lru_cache(maxsize=320)
def limits(xs,family):
    return endpoints(xs, family)


def paired(values, unit, family, *, margin=0, strict=True, resolution=None):
    """Each item is a single paired world's *sum*, divided by unit."""
    if not (type(unit) is int and unit>0 and values and all(isfinite(x) for x in values)):
        raise ValueError("invalid measurements")
    n=len(values)
    cap=Fraction(str(margin))
    if not resolution and any(type(x) is not int for x in values):
        raise ValueError("non-integer outcome requires an explicit outward bound")
    for q in ((resolution,4*resolution) if resolution else (0,)):
        ix=tuple(sorted(round(v*q/unit) if q else v for v in values))
        denom=n*(q or unit)
        lo,hi=limits(ix,family)
        pad=Fraction(1,2*q)+Fraction(1,10**12) if q else Fraction(0)
        l,u=Fraction(lo,denom),Fraction(hi,denom)
        if not q or min(abs(l-cap),abs(u-cap),abs(l),abs(u))>pad or not any(values):
            break
    low,high=(l-pad,u+pad) if any(values) else (Fraction(0),Fraction(0))
    return dict(n=n,family=family,lower=sum(x<0 for x in values),equal=values.count(0),
           higher=sum(x>0 for x in values),unit=unit,margin=margin,strict=strict,
           mean=fsum(values)/(n*unit),interval=[float(low),float(high)],
           order=[lo,hi],denominator=denom,resolution=q,padding=float(pad),
           passed=(high<cap if strict else high<=cap),improved=high<0,worse=low>0,
           excess=low>cap)


def selfcheck():
    for x in ([0],[1,1,1],[-2,0,-2,1,3],[1,2,3,4,2,4],[0,10,-3,-4]):
        for family in (1,3,116):
            values=sorted(map(sum,product(x,repeat=len(x))))
            left=(len(values)-1)//(40*family)
            right=(len(values)*(40*family-1)-1)//(40*family)
            a=paired(x,1,family)
            assert a["order"]==[values[left],values[right]]
            b=paired([v/11 for v in x],1,family,resolution=400)
            assert b["interval"][0]<=values[left]/(11*len(x))
            assert b["interval"][1]>=values[right]/(11*len(x))
    assert paired([2,2,2],400,2,margin=.005,strict=False)["passed"]
    assert not paired([2,2,2],400,2,margin=.005)["passed"]
    assert not paired([0,0,0],1,1)["improved"]


if __name__=="__main__":
    selfcheck()
    print("bootstrap enumeration and boundary checks passed")
