"""Conservative action equivalence at the public planning boundary.

A preview uses no sensor, simulator, unchosen outcome, recall, tool or random
assignment. An ambiguous path stays distinct unless the complete input masks
were identical. Counters of read-only planning operations are reported separately.
"""
from copy import copy
from mind221 import Individual221
from rights223 import P, D
from value224 import code


class _Abstain(Exception):
    pass


def _stop(*args, **kwargs):
    raise _Abstain


class _NoDraw:
    choice = random = staticmethod(_stop)


def preview(actor, obs, gaps, mask):
    """Replay the deterministic planning prefix only, without committing it.

    216 writes drive, strategy counts and the expiring quota. 217 prunes old
    cross-check entries, 220 rewrites a local map and 221 records diagnostics.
    All such writes are private to this pass. No 217 assignment is consumed:
    a request to start one, even a declined one, stops the certificate.
    """
    if actor._commit217 is not None or actor._forced217 is not None:
        return None
    a = copy(actor)
    a.reg = copy(actor.reg)
    a.reg.by_strategy = actor.reg.by_strategy.copy()
    a.reg.costs = actor.reg.costs.copy()
    a.goals = copy(actor.goals)
    a.goals.drive = copy(actor.goals.drive)
    a.wm = copy(actor.wm)
    a.wm.service = actor.wm.service.copy()
    for s in mask:
        a.wm.service[s] = (None, *a.wm.service[s][1:])
    a.near220 = actor.near220.copy()
    a.hold = actor.hold.copy()
    a.benefit = copy(actor.benefit)
    a.benefit.cross_ticks = actor.benefit.cross_ticks.copy()
    a.benefit.assign = _stop
    a.rng = a.reg.rng = _NoDraw()
    a.counts221 = actor.counts221.copy()
    a._lookup = _stop
    a.port = None
    try:
        result = Individual221._navigate(a,obs,gaps)
    except _Abstain:
        return None
    # A local key is resolved only *after* the verified book is restored.
    # Differences in destination or learned neighbourhood are not discarded.
    return result, a.destination, a.near220.get(obs.site)


def alternatives(actor, b):
    """Re-form the logical view each subset would present at this public state."""
    g = actor.network222
    own, other = [], []
    for i,p in g.nodes.items():
        if p.source:
            if i in b["ids"] and g.rights[i]&P and g.profile[i]["cap"]&D:
                other.append((b["ids"].index(i), (max(.01,p.margin),p)))
        elif g.rights[i]&D:
            own.append((max(.01,p.margin),p))
    lens = actor.planning_view()
    samples = [(s,g.memory.encode(actor.t,v)) for s,v in actor.wm.service.items()
               if v[2]+1 < actor.t and s not in lens]
    result = {}
    for k in b["match"]:
        ready = own + [z for j,z in other if k & (1<<j)]
        result[k] = tuple(s for s,x in samples if g.evaluate(x,ready)[0])
    return result


def refine(actor, obs, gaps):
    """A partition of possible draws, not a judgment from the observed reward."""
    g = actor.network222
    b = g.block
    if (b is None or len(b["match"]) <= 1 or g.trace["guard"] or g.disabled
            or not any(g.rights.get(i,0)&P for i in b["ids"])):
        return None
    views = alternatives(actor,b)
    actual = code(b["z"])
    masks = tuple(dict.fromkeys(views.values()))
    if len(masks) == 1:
        return views[actual], None
    stats = g.counts224
    stats["different_views"] += 1
    certificates = {mask:preview(actor,obs,gaps,mask) for mask in masks}
    stats["previews"] += len(certificates)
    stats["abstained"] += sum(x is None for x in certificates.values())
    ref = certificates[views[actual]]
    kept = []
    for k,view in views.items():
        alt = certificates[view]
        if view == views[actual] or ref is not None and ref == alt:
            kept.append(k)
            if view != views[actual]:
                stats["joined_views"] += 1
        elif ref is not None and alt is not None and ref[0][0] != alt[0][0]:
            # None is a local action (key or interrogation). Every other
            # result is rest or movement. The two sets of commands are disjoint.
            b["diverged"] |= 1 << k
        else:
            b["unresolved"] |= 1 << k
    b["match"] = tuple(kept)
    if actual not in kept:
        raise RuntimeError("lost executed path")
    return views[actual], ref


def confirm(actor, obs, result, predicted):
    if predicted is None:
        return
    mask, ref = predicted
    if mask != actor._report222["mask"]:
        raise RuntimeError("unexpected authorization mask")
    if ref is not None and (result,actor.destination,actor.near220.get(obs.site)) != ref:
        raise RuntimeError("planner prefix changed")


def contrasts(b):
    """For each bit, require that every matched history has a witnessed
    one-bit contrast. Unknown covers a changed memory, destination or a blocked
    preview. None never becomes an assumed zero effect.
    """
    out = []
    for j in range(len(b["ids"])):
        neighbours = sum(1 << (k ^ (1<<j)) for k in b["match"])
        if neighbours & b["diverged"] == neighbours:
            out.append(1)
        elif neighbours & (b["unresolved"] | b["diverged"]):
            out.append(None)
        else:
            out.append(0)
    return tuple(out)
