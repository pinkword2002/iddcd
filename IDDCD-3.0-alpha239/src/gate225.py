"""Compose factual beliefs, fresh proposals and a separate versioned hold.

The masks are computed after nomination. A rule that loses a vote keeps E/A/P.
No code here reads a world, scene, future or unchosen receipt.
"""
from mind221 import Individual221
from rights223 import P, D
from network222 import HORIZON
from value224 import code
from routes224 import preview, confirm


def awake(g, t):
    return bool(g.memory.recent and t-g.memory.recent[-1][0] < HORIZON)


def nominate(g, t, book, lens, d, cut):
    """Use one ballot policy irrespective of the subsequent execution gates."""
    saved = g.variant
    try:
        g.variant = "unshielded223"
        g.prepare(t, book, lens, d, cut)
    finally:
        g.variant = saved


def permissions(g, allowed):
    """Filter *execution* at the current tick, never the stored draw."""
    changes = 0
    for i,p in g.nodes.items():
        if p.source and g.rights[i] & D and i not in allowed:
            g.rights[i] &= ~D
            g.meter["withheld"] += 1
            g.meter["decision_nodes"] -= 1
            changes += 1
    g.trace.update(rights=tuple(g.rights.items()), allowed225=tuple(sorted(allowed)),
                   blocked225=changes, guard=not allowed and g.trace["high"])
    if g.trace["guard"] and awake(g,g.trace["step"]-1):
        g.meter["guarded_steps"] += 1


def certify(actor, o, d, rows, allowed, hold, actual_mask):
    """Condition credit on identical planning inputs. Differing masks are
    kept separate even if they currently produce the same command. A preview
    can certify a difference but cannot merge two different input histories.
    """
    g = actor.network222
    b = g.block
    if b is None or len(b["match"]) <= 1 or not allowed or g.disabled or not rows:
        return None
    i0 = code(b["z"])
    peers = []
    own = []
    for i,p in g.nodes.items():
        if p.source:
            if i in allowed and i in b["ids"] and g.rights[i]&P and g.profile[i]["cap"]&D:
                peers.append((b["ids"].index(i),(max(.01,p.margin),p)))
        elif g.rights[i]&D:
            own.append((max(.01,p.margin),p))
    if not peers:
        return None
    views = {}
    for k in b["match"]:
        ready = own + [e for j,e in peers if k >> j & 1]
        views[k] = tuple(s for s,x in rows if s in hold or g.evaluate(x,ready)[0])
    if views[i0] != actual_mask:
        raise RuntimeError("selected vote view was not reproducible")
    if len(set(views.values())) == 1:
        return None
    stats = g.counts224
    stats["different_views"] += 1
    witnesses = {m:preview(actor,o,d,m) for m in dict.fromkeys(views.values())}
    stats["previews"] += len(witnesses)
    stats["abstained"] += sum(z is None for z in witnesses.values())
    ref = witnesses[actual_mask]
    for k,mask in views.items():
        if mask == actual_mask:
            continue
        other = witnesses[mask]
        if ref is not None and other is not None and ref[0][0] != other[0][0]:
            b["diverged"] |= 1<<k
        else:
            b["unresolved"] |= 1<<k
    b["match"] = tuple(k for k,m in views.items() if m == actual_mask)
    return actual_mask, ref


def present(actor,o,d,lens,hold,allowed):
    """Old records are hidden last. Removing this layer cannot cancel a local veto."""
    t = actor.t
    g = actor.network222
    book = actor.wm.service
    permissions(g,allowed)
    actor._before222 = None
    items, votes, rows, hidden = [], [], [], []
    ready = g.eligible()
    fixed = set(hold)
    if awake(g,t):
        if o.site in book:
            actor._before222 = g.memory.encode(t,book[o.site]), None
        for site,entry in book.items():
            if site in lens or entry[2]+1 >= t:
                continue
            x = g.memory.encode(t,entry)
            rows.append((site,x))
            suspend,voters,margin = g.evaluate(x,ready,True)
            if site == o.site:
                actor._before222 = x, suspend
            if any(voters):
                items.append((site,voters,margin))
            if suspend:
                votes.append(site)
            if suspend or site in fixed:
                hidden.append(site)
    if not fixed.issubset(hidden) or set(hidden).intersection(lens):
        raise RuntimeError("a record was overridden outside the eligible version set")
    mask = tuple(hidden)
    actor._report222 = dict(start=t+1, decisions=tuple(items), mask=mask)
    actor._report225 = dict(hold=tuple(hold), voted=tuple(votes),
                            new=tuple(s for s in mask if s not in votes),
                            high=max(d)>=.75, allowed=tuple(sorted(allowed)))
    actor._book224 = book
    try:
        predicted = certify(actor,o,d,rows,allowed,fixed,mask)
        if hidden:
            g.stats["mask_steps"] += 1
            actor.wm.service = book.copy()
            for s in hidden:
                actor.wm.service[s] = (None,*book[s][1:])
        result = Individual221._navigate(actor,o,d)
        if lens != actor._lens221:
            raise RuntimeError("changed a 221 inference")
        confirm(actor,o,result,predicted)
        return result
    finally:
        actor.wm.service = book
        actor._book224 = None
