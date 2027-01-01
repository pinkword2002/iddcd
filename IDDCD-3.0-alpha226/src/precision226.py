"""Numerical audit of the 9 already registered bridge contrasts.

Given observed integer burdens c_i in n equally weighted worlds, form the
polynomial A with one term per world, shifted by min(c). B=A**n enumerates
the ordered paired bootstrap exactly. From A B' = n A' B, solve one coefficient
of B at a time. This concerns finite resampling noise, not population error.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product
import json

from analysis225 import finalize
from data219 import HERE,digest
from lab225 import require
from horizon224 import unpack
import bridge226 as bridge

FAMILY = 9


def distribution(values):
    n = len(values)
    require(n>0 and all(type(v) is int for v in values),"integer observations")
    lo,hi = min(values),max(values)
    hist = Counter(v-lo for v in values)
    a0 = hist.pop(0)
    terms = [(i,(n+1)*i,h) for i,h in sorted(hist.items())]
    counts = [a0**n]
    for k in range(1,n*(hi-lo)+1):
        val = 0
        for i,offset,h in terms:
            if i>k:
                break
            val += (offset-k)*h*counts[k-i]
        q,r=divmod(val,k*a0)
        require(not r and q>=0,"coefficient",k)
        counts.append(q)
    total = n**n
    mu=sum(values)
    require(sum(counts)==total and counts[-1]==values.count(hi)**n,"mass")
    require(sum(i*c for i,c in enumerate(counts,n*lo))==mu*total,"mean")
    require(n*sum((i-mu)**2*c for i,c in enumerate(counts,n*lo))
            ==(n*sum(v*v for v in values)-mu*mu)*total,"variance")
    return n*lo,counts


def examples():
    for v in ((2,),(-2,1,0,1),(-7,2,5,1,4),(1,2,2,2,1),(0,0),(3,-3)):
        base,numbers=distribution(v)
        truth=Counter(map(sum,product(v,repeat=len(v))))
        require(Counter(dict(enumerate(numbers,base)))==truth,"enumeration",v)


@lru_cache(maxsize=9)
def tails(values):
    base,counts=distribution(values)
    total=sum(counts)
    def quantile(numerator):
        levels = 40*FAMILY
        cum=0
        for v,f in enumerate(counts,base):
            cum+=f
            if levels*cum>=total*numerator:
                return v
        raise AssertionError("insufficient probability")
    return (quantile(1),quantile(40*FAMILY-1),
            sum(f for i,f in enumerate(counts,base) if i<=0),
            sum(f for i,f in enumerate(counts,base) if i>=0),total)


def burden(data):
    """Read actual flags in the archived path, never the rounded S."""
    return {a:sum(bool(flags&16) for _,flags,_ in unpack(row["actions"],bridge.POST))
            for a,row in data["arms"].items()}


def compute():
    from lab225 import readback
    examples()
    seal=bridge.check()
    jobs=bridge.specs()
    main=HERE/"bridge226.json"
    stats=json.loads(main.read_bytes())
    archive=digest(HERE/"bridge226.jsonl.gz")
    require(archive==stats["archive"] and stats["lock"]==seal,"input")
    seq=[burden(q) for q in readback(bridge.NAME,seal,jobs)]
    require(seq==[s["counts"] for s in stats["details"]] and len(seq)==128,"world burdens")
    records={}
    for tag in bridge.CONTRASTS:
        if tag=="X-half":
            values=tuple(2*z["X"]-z["T"]-z["P"] for z in seq)
            factor=2
        else:
            i,j=tag.split("-")
            values=tuple(z[i]-z[j] for z in seq)
            factor=1
        lo,hi,le,ge,total=tails(tuple(sorted(values)))
        den=bridge.POST*len(seq)*factor
        registered=stats["contrasts"][tag]
        require(float(Fraction(sum(values),den))==registered["mean"],"incorrect mean")
        records[tag]=dict(integer_endpoints=[lo,hi],denominator=den,interval=[lo/den,hi/den],
                          nonpositive=str(le),nonnegative=str(ge),total=str(total),
                          p_le_zero=le/total,p_ge_zero=ge/total,
                          distinct=len(set(values)),changed=sum(c!=0 for c in values),
                          agrees=((lo>0)==registered["worse"] and (hi<0)==registered["improved"]))
    require(len(records)==FAMILY,"coverage")
    return dict(archive=archive,lock=seal,primary=digest(main),code=digest(HERE/"precision226.py"),
                contrasts=records,different=[k for k,x in records.items() if not x["agrees"]])


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    finalize("precision226.json",compute(),p.parse_args().write)
