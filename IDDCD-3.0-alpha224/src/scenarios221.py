"""Private paired calendars. An individual cannot import this module.

Each complete 3,200-tick period balances the ordered pair of needs, not the
choices made by the subject. The old constants here allow exact bridge tests.
"""
from itertools import permutations
from random import Random
from hashlib import sha256
from struct import Struct
from dataclasses import dataclass

from audit219 import Shock, settle
from prev212 import Habitat212, SITES212
from scenes217 import SCENES, World217

SITE = {s:i for i,s in enumerate(SITES212)}
TYPES = ("single","near","split","wide")
SPAN = (12,48)
FACTOR = tuple(f"{name}{h}" for name in TYPES for h in SPAN)
EXTRA = ("stable","near96","pulses")
CASES = FACTOR+EXTRA
MIXED = ("mixed","unmarked","renewal")
BLOCK = 3_200
STEPS = 10_000
CLEAR = Shock()
PACK = Struct("<20BIB")

@dataclass(frozen=True,slots=True)
class Segment:
    count: int
    law: dict
    shock: Shock = CLEAR
    opening: tuple | None = None
    scope: str = "stable"
    age: int = 0

def phases(seed, rounds=3):
    """Same original pairs and rests as transfer220 for a given integer seed."""
    r = Random('transfer220/calendar/'+str(seed))
    for epoch in range(rounds):
        pairs = list(permutations(range(5),2))
        tail = [24]*10 + [56]*10
        r.shuffle(pairs)
        r.shuffle(tail)
        for (u,v),rest in zip(pairs,tail,strict=True):
            yield u,v,rest

def zones(seed,rooms,orig):
    """Closest two of each role, or nearest plus farthest from the same centre.

    Only the evaluator observes this geographic ordering. The station tuple
    and the learned movement graph do not reveal the ring directly.
    """
    centre = Random("transfer220/district/"+str(seed)).randrange(len(rooms))
    def key(s):
        x=(rooms.index(s)-centre)%len(rooms)
        return min(x,len(rooms)-x),x
    zone={k:set() for k in TYPES}
    for j in range(5):
        group=sorted((s for s in rooms if orig[s][0]==j),key=key)
        assert len(group)==4
        zone['single'].add(group[0])
        zone['near'].update(group[:2])
        zone['split'].update([group[0],group[-1]])
        zone['wide'].update(group)
    return zone

def swap(orig,affected,u,v):
    return {s: (v if j==u and s in affected else u if j==v and s in affected else j,key)
            for s,(j,key) in orig.items()}

def profiles(seed,case,rounds=3):
    if case not in CASES+MIXED:
        raise ValueError('unknown calendar')
    cycle=Random("221/varied/"+str(seed))
    for u,v,rest in phases(seed,rounds):
        if case=='stable':
            kind,width='single',0
        elif case=='pulses':
            kind,width='wide',12
        elif case in MIXED:
            kind=cycle.choice(TYPES)
            width=cycle.choice((0,7,19,33,59,77,96))
        else:
            kind=case.rstrip("0123456789")
            width=int(case[len(kind):])
        yield u,v,rest,kind,width

def schedule(w,seed,case,steps=STEPS):
    if steps==100_000:
        rounds,margin=31,400
    elif steps==10_000:
        rounds,margin=3,200
    elif steps==3600:
        rounds,margin=1,200
    else:
        raise ValueError("need a full number of matched periods")
    orig=w.law.copy()
    parts=[Segment(margin,orig)]
    regions=zones(seed,w.rooms,orig)
    movable=Random('221/movable/'+str(seed))
    for i,(u,v,rest,kind,width) in enumerate(profiles(seed,case,rounds)):
        if case=='renewal' and i and i%20==0:
            regions=zones(movable.randrange(1<<32),w.rooms,orig)
        impact=frozenset(k for k,(role,_) in orig.items() if role in (u,v))
        assert len(impact)==8
        shock=CLEAR if case=='unmarked' else Shock(impact,u)
        parts.append(Segment(24,orig,shock))
        changed=swap(orig,regions[kind],u,v)
        if case=='pulses':
            for n in range(4):
                parts.append(Segment(12,changed,CLEAR,(u,v) if not n else None,kind,24*n))
                parts.append(Segment(12,orig,CLEAR,None,'stable',24*n+12))
        elif not width:
            parts.append(Segment(96,orig,CLEAR,(u,v)))
        else:
            parts.append(Segment(width,changed,CLEAR,(u,v),kind))
            if width<96:
                parts.append(Segment(96-width,orig,CLEAR,None,'stable',width))
        parts.append(Segment(rest,orig))
    parts.append(Segment(margin,orig))
    if sum(x.count for x in parts)!=steps:
        raise ValueError("calendar length drift")
    return parts

def signature(parts):
    h=sha256()
    for x in parts:
        blocked=sum(1<<SITE[s] for s in x.shock.blocked)
        role=5 if x.shock.pressure is None else x.shock.pressure
        h.update(PACK.pack(*(x.law[s][0] for s in SITES212),blocked,role)*x.count)
    return h.hexdigest()

def setup(seed,case,steps):
    if case in SCENES:
        return World217(seed,case),[Segment(steps,{})]
    w=Habitat212(seed,"pristine")
    return w,schedule(w,seed,case,steps)

def enter(w,part):
    if part.law:
        w.law=part.law

def advance(w,cmd,tokens,part):
    return settle(w,cmd,tokens,part.shock)[0] if part.law else w.step(cmd,tokens)

