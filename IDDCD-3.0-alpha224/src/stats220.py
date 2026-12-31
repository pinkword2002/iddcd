"""Paired inference. Never count time steps, scenes, ties or windows as independent subjects."""
from functools import lru_cache
from math import fsum
from random import Random
from statistics import fmean
from bench216 import pct

REPS=50_000

@lru_cache(maxsize=3)
def resamples(size,seed,reps=REPS):
    # Byte vectors save memory. The same indices are used for the whole family.
    if not 1<=size<=256:
        raise ValueError("unsupported bootstrap cohort")
    rng=Random(seed)
    return tuple(bytes(rng.randrange(size) for _ in range(size)) for _ in range(reps))


def paired(delta,draws,family,allow=0.,*,strict=False):
    """One scalar contrast per paired seed. Negative means less burden."""
    x=list(delta)
    n=len(x)
    if not draws or n!=len(draws[0]) or family<1:
        raise ValueError("invalid paired resampling")
    v=sorted(fsum(map(x.__getitem__,ix))/n for ix in draws)
    lo,hi=pct(v,.025/family),pct(v,1.-.025/family)
    return dict(mean=fmean(x),interval=[lo,hi],margin=allow,strict=strict,
                passed=hi<allow if strict else hi<=allow,
                improved=hi<0.,worse=lo>0.,
                lower=sum(d<0 for d in x),equal=x.count(0),higher=sum(d>0 for d in x))


def prematch(rows,arms,scene_count):
    if not rows or len(rows)%scene_count:
        raise ValueError("incomplete blocks")
    out=[]
    for i in range(0,len(rows),scene_count):
        block=rows[i:i+scene_count]
        if len({x["seed"] for x in block})!=1 or len({x["scene"] for x in block})!=scene_count:
            raise ValueError("bad seed/scene pairing")
        out.append({m:[row["arms"][m] for row in block] for m in arms})
    return out


def difference(blocks,first,second,read):
    return [fmean(read(a)-read(b) for a,b in zip(q[first],q[second],strict=True)) for q in blocks]
