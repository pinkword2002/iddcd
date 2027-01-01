"""Transfer inert rules and at most one candidate relationship, never authority."""
from itertools import combinations
from network222 import VERSION,validate_packet
from rights223 import D,P
from rights224 import neighbourhood,risk_reason

FORMAT = "iddcd-225-links.1"


def unpack(packet):
    if (type(packet) is not dict or set(packet)!={"format","rules","links"}
            or packet["format"] != FORMAT or type(packet["links"]) is not list
            or len(packet["links"])>1):
        raise ValueError("invalid 225 transfer")
    expressions = validate_packet(dict(format=VERSION,rules=packet["rules"]))
    if len(set(expressions))!=len(expressions):
        raise ValueError("duplicate expressions")
    for link in packet["links"]:
        if (type(link) is not list or len(link)!=2 or any(type(i) is not int for i in link)
                or not 0<=link[0]<link[1]<len(expressions)):
            raise ValueError("invalid relationship")
    return expressions


def slate(g,t,book,lens,regular,high):
    """Track joint *opportunities* on public observations before permission draws.

    Each member must alter a mask, either singly or conditionally. An exception
    can be invisible by itself, yet oppose a broader suspension when paired.
    A link carries a proposal for a joint test. It cannot bestow any right.
    """
    if not regular:
        return regular
    active,own = [],[]
    for i,p in g.nodes.items():
        if not (g.rights[i]&P and g.profile[i]["cap"]&D):
            continue
        if p.source and risk_reason(p,g.profile[i],t):
            continue
        (active if p.source else own).append((max(.01,p.margin),p))
    if len(active)<2:
        return regular
    probes = [g.memory.encode(t,e) for s,e in book.items() if s not in lens and e[2]+1<t]
    base,single,pair = neighbourhood(active,own,probes)
    use = None
    for (_,a),(_,b) in combinations(active,2):
        i,j = sorted((a.uid,b.uid))
        if a.sign == b.sign:
            combined = (single[i]|single[j]) if a.sign else (single[i]&single[j])
        else:
            combined = pair[i,j]
        if (single[i]==single[j] or (single[i]==base and combined==single[j])
                or (single[j]==base and combined==single[i])):
            continue
        trials,last,opposed = g.possibilities.get((i,j),(0,-1000,0))
        if t-last>=12:
            g.possibilities[i,j] = (trials+1,t,opposed+int(a.sign!=b.sign))
        if (i,j) in g.links:
            # A foreign link may affect the slate only after both rules are
            # locally validated, not sleeping, and independently allowed D.
            use = sorted([(g._merit(p,high),-p.uid,single[p.uid]^base) for p in (a,b)],
                         key=lambda z:(bool(z[2]),z[0],z[1]),reverse=True)
    if use and g.policy225!="unlink225":
        g.extra["joined"] += 1
        if {x[1] for x in regular}=={x[1] for x in use}:
            return regular
        g.extra["changed_pair"] += 1
        # A deterministic test of the link is not a random shortlist trial.
        g.shortlist = None
        return use
    return regular


def export(actor,style):
    actor._available()
    if actor.teacher222 is not None:
        raise RuntimeError("teacher still attached")
    if style not in ("joint","flat","single","all","positive","blank"):
        raise ValueError("transfer format")
    g = actor.network222
    entries = g.packet()["rules"]
    units = [p for p in g.nodes.values() if p.live and p.source]
    by_id = {p.uid:e for p,e in zip(units,entries,strict=True)}
    rank = {p.uid:g._merit(p,False) for p in units}
    ordered = sorted(rank,key=lambda i:(-rank[i],i))
    selected,links = ordered[:2],[]
    if style=="blank":
        selected=[]
    elif style=="all":
        selected=ordered
    elif style=="positive":
        return dict(format=FORMAT,rules=actor.select224("positive")["rules"],links=[])
    elif style in ("joint","flat"):
        pairs = [(min(n,4),int(opposed>0),rank[i]+rank[j],-i,-j)
                for (i,j),(n,_,opposed) in g.possibilities.items() if i in rank and j in rank]
        if pairs:
            _,_,_,x,y = max(pairs)
            selected = sorted([-x,-y])
            if style=="joint":
                links=[[0,1]]
    # Canonical expression order. Rank and origin identifiers stay private.
    payload = dict(format=FORMAT,rules=sorted(by_id[i] for i in selected),links=links)
    unpack(payload)
    return payload
