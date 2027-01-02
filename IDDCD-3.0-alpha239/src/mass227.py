"""A second proof of the two resampling ranks, standard library only.

No coefficient recurrence or simulation.  Each integer vector is a list of
world sums before division by the fixed denominator.  All polynomial powers
are products in a decimal radix large enough to exclude carry.  After each
product, probabilities are rounded DOWN to a lattice.  A lower bound for
every mass plus the total discarded mass bounds every CDF value.  A certificate
is returned only when these bounds determine both requested quantiles.
"""
from collections import Counter
from decimal import Decimal, Inexact, localcontext, MAX_EMAX, MIN_EMIN
from math import gcd


def product(a,b,w):
    # Both inputs sum to at most 10**w. Each unscaled coefficient in the
    # product is at most 10**(2*w), strictly smaller than the radix.
    size=2*w+1
    length=len(a)+len(b)-1
    if size*length>140_000_000:
        raise ValueError("polynomial would exceed the local memory budget")
    mask="{:0"+str(size)+"d}"
    with localcontext() as ctx:
        ctx.prec=size*length+2
        ctx.Emax=MAX_EMAX
        ctx.Emin=MIN_EMIN
        ctx.traps[Inexact]=True
        first=Decimal("".join(map(mask.format,a)))
        second=first if b is a else Decimal("".join(map(mask.format,b)))
        digits=format(first*second,"f").zfill(length*size)
    if len(digits)!=length*size:
        raise ArithmeticError("carry across cells")
    # Most significant coefficient first. Drop the last w decimal digits.
    return [int(digits[j:j+w+1]) for j in range(0,len(digits),size)]


def raise_lower(mass,exponent,w):
    if exponent==1:
        return 0,mass
    offset,half=raise_lower(mass,exponent//2,w)
    out=product(half,half,w)
    if exponent%2:
        out=product(out,mass,w)
    i=0
    while i<len(out) and not out[i]:
        i+=1
    if i==len(out):
        raise ArithmeticError("excessive downward rounding")
    while not out[-1]:
        out.pop()
    return (offset*2+i,out[i:])


def locate(values,family,w):
    n=len(values)
    low=min(values)
    stride=gcd(*(x-low for x in values)) or 1
    hist=Counter((x-low)//stride for x in values)
    scale=10**w
    initial=[hist[k]*scale//n for k in range(max(hist)+1)]
    skip,mass=raise_lower(initial,n,w)
    loss=scale-sum(mass)
    if not 0<=loss<scale:
        raise ArithmeticError("probability bound invalid")
    denominator=40*family
    points=[]
    index=-1
    cumulative=0
    gap=scale*denominator
    for numerator in (1,denominator-1):
        objective=scale*numerator
        while cumulative*denominator<objective:
            index+=1
            if index==len(mass):
                return
            cumulative+=mass[index]
        before=cumulative-mass[index]
        if (before+loss)*denominator>=objective:
            return
        gap=min(gap,objective-(before+loss)*denominator,cumulative*denominator-objective)
        points.append(n*low+stride*(index+skip))
    return dict(order=points,places=w,missing=loss,slack=gap,divisor=scale*denominator)


def ranks(values,family):
    if not values or any(type(x) is not int for x in values) or type(family) is not int or family<1:
        raise ValueError("integer world scores and positive family size required")
    for w in (20,34,60):
        proof=locate(values,family,w)
        if proof is not None:
            return proof
    # A CDF can equal the target exactly.  Only for that rare case, omit
    # downward rounding altogether and encode integer multiplicities.
    n=len(values)
    total=n**n
    low=min(values)
    stride=gcd(*(x-low for x in values)) or 1
    f=Counter((x-low)//stride for x in values)
    size=len(str(total))
    length=(n*max(f)+1)*size
    if length>140_000_000:
        raise ArithmeticError("no bounded-size certificate for this exact tie")
    with localcontext() as ctx:
        ctx.prec=length+2
        ctx.Emax=MAX_EMAX
        ctx.traps[Inexact]=True
        expr=Decimal("".join(str(f[j]).zfill(size) for j in range(1+max(f))))
        digits=format(expr**n,"f").zfill(length)
    if len(digits)!=length:
        raise ArithmeticError("carry in exact power")
    count=0
    d=40*family
    points=[]
    for j in range(length//size):
        count+=int(digits[j*size:(j+1)*size])
        while len(points)<2 and count*d>=total*(1 if not points else d-1):
            points.append(n*low+j*stride)
    if count!=total or len(points)!=2:
        raise ArithmeticError("incomplete polynomial power")
    return dict(order=points,places=0,missing=0,slack=0,divisor=total*d)


if __name__=="__main__":
    from random import Random
    from time import process_time
    rng=Random(227)
    v=[rng.randrange(-980,1030) for _ in range(224)]
    start=process_time()
    print(ranks(v,116),"CPU seconds",round(process_time()-start,3))
