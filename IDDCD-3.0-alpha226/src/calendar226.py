"""Prospective synthetic duration challenge. Never imported by the actor.

Every test block has a washout or an explicit carry-over into the next
outage. The learner sees neither block boundaries nor the assigned speed.
"""
from collections import Counter
from random import Random
from hashlib import sha256
from struct import Struct
from unittest.mock import patch
from audit219 import Shock
import audit_check221 as physical
from prev212 import Habitat212, SITES212
from scenarios221 import Segment, CLEAR, signature
from check218 import require

CUT = 1024
FAMILIES = ("whole", "stagger", "partial", "local", "relapse", "extended")
SHORT = (5, 11, 17)
LONG = (43, 71, 101)
PHASE = ("SS", "SL", "LS", "LL")
BLOCK = 224
OUTAGE = 18
POST = BLOCK - OUTAGE
EPOCHS = 2*len(FAMILIES)
END = CUT + BLOCK*EPOCHS
N = END + 192
FRAME = Struct("<20BIB")


def factors(seed):
    """Exogenous trial design. Paired transpositions preserve the five totals."""
    pace = PHASE[seed % 4]
    deck = Random(f"226/family/{seed}")
    lengths = Random(f"226/speed/{seed}")
    order = Random(f"226/role/{seed}")
    rows = []
    for phase in pace:
        names = list(FAMILIES)
        deck.shuffle(names)
        span = list((SHORT if phase=="S" else LONG)*2)
        lengths.shuffle(span)
        for kind, h in zip(names, span, strict=True):
            roles = order.sample(range(5),4)
            rows.append((kind,h,roles))
    return rows


def indexed(seed, choices, names):
    rng = Random(f"226/individual/{seed}")
    pins = []
    for kind,h,roles in choices:
        pins.append(tuple(rng.choice([i for i,k in enumerate(names) if k==r]) for r in roles))
    return pins


def episodes(seed, initial):
    warm = Random(f"226/demonstration/{seed}")
    choices = factors(seed)
    pins = indexed(seed, choices, [initial[s][0] for s in SITES212])
    schedule = [Segment(128,initial)]

    def swap(roles, keep=None):
        change = {r:roles[i^1] for i,r in enumerate(roles)}
        new = {s:(change.get(k,k) if keep is None or s in keep else k, button)
               for s,(k,button) in initial.items()}
        require(Counter(v[0] for v in new.values())=={k:4 for k in range(5)},"imbalance")
        return new

    def closed(roles):
        off = frozenset(s for s,(k,_) in initial.items() if k in roles[:2])
        return Segment(18, initial, Shock(off,roles[0]))

    for _ in range(8):
        pair = warm.sample(range(5),2)
        schedule.extend((closed(pair), Segment(48,swap(pair)),Segment(46,initial)))
    require(sum(z.count for z in schedule)==CUT,"incorrect teaching horizon")
    for (kind,h,roles),pin in zip(choices,pins,strict=True):
        schedule.append(closed(roles))
        both = swap(roles)
        later = swap(roles[2:])
        if kind=="extended":
            phase = [(165,both)]
        elif kind=="local":
            phase = [(h,swap(roles,{SITES212[j] for j in pin}))]
        elif kind=="relapse":
            phase = [(h,both),(9,initial),(31,both)]
        elif kind=="partial":
            phase = [(h,both),(POST-h,later)]
        elif kind=="stagger":
            phase = [(h,both),(27,later)]
        else:
            require(kind=="whole","kind")
            phase = [(h,both)]
        rest = POST-sum(n for n,_ in phase)
        require(rest>=0,"trial longer than block")
        if rest:
            phase.append((rest,initial))
        schedule.extend(Segment(n,law) for n,law in phase)
    schedule.append(Segment(192,initial))
    require(sum(z.count for z in schedule)==N,"incorrect duration calendar")
    return schedule


def world(seed):
    w = Habitat212(seed,"pristine")
    schedule = episodes(seed,w.law.copy())
    return w, [q for q in schedule for _ in range(q.count)], signature(schedule)


def numeric(seed):
    """Second calendar in integer sites. No scenario segments or map mutation."""
    with patch.object(physical,"DAYS",N):
        env = physical.Calendar(seed)
    base = env.origin
    warm = Random(f"226/demonstration/{seed}")
    demos = [warm.sample(range(5),2) for _ in range(8)]
    choices = factors(seed)
    pins = indexed(seed, choices, base)
    h = sha256()
    ticks = []
    for step,(growth,weather,helping,capacity,bad) in enumerate(env.draw):
        role, off, extra = base, frozenset(), 5
        if 128<=step<END:
            if step<CUT:
                j,age = divmod(step-128,112)
                targets = demos[j]
                kind, width = "demo",48
            else:
                j,age = divmod(step-CUT,BLOCK)
                kind,width,targets = choices[j]
            a = age - OUTAGE
            if a<0:
                off = frozenset(i for i,y in enumerate(base) if y in targets[:2])
                extra = targets[0]
            else:
                active = [a < (165 if kind=="extended" else width)]*2
                if kind=="stagger":
                    active[1] = a < width+27
                if kind=="partial":
                    active[1] = True
                if kind=="relapse" and width+9<=a<width+40:
                    active = [True]*2
                new = list(base)
                for site,z in enumerate(base):
                    if z in targets and (kind!="local" or site in pins[j]):
                        ix = targets.index(z)
                        if active[ix//2]:
                            new[site] = targets[ix + (1 if ix%2==0 else -1)]
                role = tuple(new)
        h.update(FRAME.pack(*role,sum(1<<i for i in off),extra))
        drift = tuple(x+.02 if j==extra else x for j,x in enumerate(growth))
        ticks.append((env.graph,env.button,role,off,drift,weather,helping,capacity,bad))
    return env.root,ticks,h.hexdigest(),base
