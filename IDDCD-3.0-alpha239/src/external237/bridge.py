"""A one-shot data-only channel for an unseen site map."""
from copy import deepcopy
from induce226 import GRAMMAR, Clause226
from joint225 import FORMAT, unpack
from lease227 import RULES, NO
from mind227 import Individual227
from rights223 import E
from rival225 import Rival225
from rival226 import Rival226
from rival227 import Rival227
from .plan import CUT

EMPTY = {"format":FORMAT, "rules":[], "links":[]}


def validate(payload):
    def reject():
        raise ValueError("invalid transfer packet")
    if type(payload) is not dict or set(payload)!={"graph","timer","except"}:
        reject()
    if len(unpack(payload["graph"]))>2:
        reject()
    expr,exception = payload["timer"],payload["except"]
    if expr is not None and (type(expr) is not list or not all(type(i) is int for i in expr)
                             or tuple(expr) not in GRAMMAR):
        reject()
    if (type(exception) is not list or tuple(map(type,exception))!=(str,int,bool)
            or tuple(exception) not in RULES or (expr is None and tuple(exception)!=NO)):
        reject()
    return payload


def export(a):
    p = a.network222.program
    if a.teacher222 is not None or not p.sealed or a.t<CUT:
        raise RuntimeError("source history incomplete")
    # A qualified expression may be tested in another context regardless of current vote.
    expr = list(p.chosen.expr) if p.chosen and p.valid>=.70 and p.holdout>=4 else None
    rule = p.known_rule if expr and p.exception_valid else NO
    return validate(dict(graph=a.select225("joint"),timer=expr,**{"except":list(rule)}))


def admit(a,packet,kind):
    """No source value, score, address, raw observation, elapsed time or permission."""
    if kind=="fixed":
        # Public Teacher222 24/6 timer plus Anchor226 modal 12-step exception.
        # It requires no source history or network. Recheck it locally like any other prior.
        packet = {"graph":EMPTY,"timer":[2,0,24,6],"except":["mode",12,False]}
    data = validate(deepcopy(packet))
    if kind in ("reset","clock"):
        data["graph"] = deepcopy(EMPTY)
    expr = data["timer"]
    if kind in ("reset","graph"):
        expr = None
    if expr and kind=="shift":
        # Deliberately change the duration. Keep the grammar valid for every tail.
        expr[2] = (48 if expr[2]<48 else 16)
    p = a.network222.program
    if not p.sealed or p.chosen is not None or p.rights or p.exception_valid:
        raise RuntimeError("receiver not fresh")
    a.start225(data["graph"])
    if expr:
        if tuple(expr) not in GRAMMAR:
            raise RuntimeError("invalid duration change")
        p.chosen = Clause226(tuple(expr))
        p.rights = E
        p.known_rule = tuple(data["except"])
        p.exception_valid = p.known_rule!=NO
        p.local_rights = E if p.exception_valid else 0
    if (p.checked or p.tests or p.live or p.exception_live or p.sites or p.anchors.previous
            or p.n or p.y or p.valid or p.fit or a.wm.service or a.t or a.teacher222
            or p.rights&~E or p.local_rights&~E):
        raise RuntimeError("authority or state leaked across tasks")


def actor(name,stream,packet,*,dev=False):
    cls = {"witness":Rival227,"anchor":Rival226,"plain":Rival225}.get(name)
    if cls:
        return cls(714,stream=stream,teacher_steps=0,rule=name)
    cut = CUT if name=="source" else 0
    if name in ("adaptive227","rule227") or dev:
        mode = "adaptive227" if name=="adaptive227" else "rule227"
        a = Individual227(714,mode,stream=stream,teacher_steps=cut)
    else:
        from mind239 import Individual239
        a = Individual239(714,stream=stream,teacher_steps=cut)
    if not cut:
        admit(a,packet,name)
    return a
