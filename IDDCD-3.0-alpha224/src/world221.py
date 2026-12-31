"""Independent integer-calendar implementation for the local demo and ledger audit.

No controller imports this file. Calendar, ring and hidden variables stay
in the simulated world. Live221 receives public packets only.
"""
from dataclasses import replace
from functools import lru_cache
from random import Random

from prev212 import Habitat212,SITES212

EXPERIMENTS = ("stable","single12","single48","near12","near48","split12","split48",
               "wide12","wide48","near96","pulses","mixed","unmarked","renewal")
INDEX={s:i for i,s in enumerate(SITES212)}


def partition(k,order,roles):
    centre=Random(f"transfer220/district/{k}").randrange(20)
    # Visit clockwise before anticlockwise in ties, from the centre out.
    index=[centre]
    for radius in range(1,10):
        index.extend([(centre+radius)%20,(centre-radius)%20])
    index.append((centre+10)%20)
    groups=[[] for _ in range(5)]
    for i in index:
        s=order[i]
        groups[roles[s]].append(s)
    return tuple(tuple(row) for row in groups)


def intervals(seed,case,order,roles,total):
    """Yield length, law indices, blocked set, extra drift, window focus or -1."""
    if case not in EXPERIMENTS:
        raise ValueError("unknown world")
    periods,lead={3600:(1,200),10000:(3,200),100000:(31,400)}[total]
    empty=frozenset()
    yield lead,roles,empty,-1,-1
    mix=Random(f"221/varied/{seed}")
    moves=Random(f"221/movable/{seed}")
    days=Random(f"transfer220/calendar/{seed}")
    geo=partition(seed,order,roles)
    for epoch in range(periods):
        if epoch and case=="renewal":
            geo=partition(moves.randrange(2**32),order,roles)
        pair=[(a,b) for a in range(5) for b in range(5) if a!=b]
        pause=[24 if t<10 else 56 for t in range(20)]
        days.shuffle(pair)
        days.shuffle(pause)
        for (a,b),rest in zip(pair,pause,strict=True):
            blocked=frozenset(geo[a]+geo[b])
            if case=="unmarked":
                yield 24,roles,empty,-1,-1
            else:
                yield 24,roles,blocked,a,-1
            if case in ("renewal","mixed","unmarked"):
                base=mix.choice(("single","near","split","wide"))
                duration=mix.choice((0,7,19,33,59,77,96))
            elif case=='pulses':
                base,duration="wide",12
            elif case=='stable':
                base,duration="single",0
            else:
                base,duration=case[:-2],int(case[-2:])
            subset={'single':(0,),'near':(0,1),'split':(0,3),'wide':(0,1,2,3)}[base]
            swap=list(roles)
            for p in subset:
                swap[geo[a][p]]=b
                swap[geo[b][p]]=a
            turns=4 if case=='pulses' else 1
            for t in range(turns):
                if duration:
                    yield duration,tuple(swap),empty,-1,a if not t else -1
                back=96//turns-duration
                if back:
                    yield back,roles,empty,-1,a if not duration else -1
            yield rest,roles,empty,-1,-1
    yield lead,roles,empty,-1,-1


@lru_cache(maxsize=4)
def _clock(seed,case,window,order,roles):
    # For continuing use after the first 10,000 ticks a fresh clock is drawn.
    k=seed if not window else Random(f"221/continued/{seed}/{window}").getrandbits(64)
    values=[]
    for width,labels,blocked,drift,_ in intervals(k,case,order,roles,10000):
        values.extend([(labels,blocked,drift)]*width)
    if len(values)!=10000:
        raise RuntimeError("broken calendar")
    return tuple(values)


class World221(Habitat212):
    def __init__(self,seed,case):
        if case not in EXPERIMENTS:
            raise ValueError("unknown 221 experiment")
        super().__init__(seed,"pristine")
        self.schedule=case
        self.order=tuple(INDEX[s] for s in self.rooms)
        self.original=tuple(self.law[s][0] for s in SITES212)

    def step(self,a,tokens=0):
        n,self_ix=divmod(self.t,10000)
        current,blocked,j=_clock(self.seed,self.schedule,n,self.order,self.original)[self_ix]
        if a in (4,5):
            s=self.public.site
            i=INDEX[s]
            if i in blocked:
                self.public=replace(self.public,ready=False)
            # The private law is queried only at the point of actual payment.
            self.law[s]=(current[i],self.law[s][1])
        rates=self.rates
        if j>=0:
            self.rates=tuple(x+.02*(i==j) for i,x in enumerate(rates))
        r=super().step(a,tokens)
        if self.t%127:
            self.rates=rates
        return r

