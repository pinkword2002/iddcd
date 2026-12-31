"""Opt-in helpers for manual experiments outside the frozen journal and primary study.

These functions narrow interventions. They do not sandbox arbitrary Python code.
Use on a stand-alone Individual223, never by editing a running kernel's agent.
"""
from mind223 import Individual223
from network222 import validate_packet
from rights223 import E,A,P,D,ALL


def boundary(a):
    if type(a) is not Individual223:
        raise TypeError("expected a stand-alone 223 subject")
    a._available()
    if a.network222.block is not None:
        raise RuntimeError("finish the current 12-step window first")


def tighten223(a,uid,keep):
    """Drop rights or retain their current ceiling. Never restore a dropped bit."""
    boundary(a)
    if type(uid) is not int or type(keep) is not int or not 0<=keep<=ALL:
        raise ValueError("invalid node or permission mask")
    g=a.network222
    node=g.nodes[uid]
    bound=keep & g.profile[uid]["cap"]
    if not bound&E:
        bound=0
    if not bound&A:
        bound &= ~(P|D)
    if not bound&P or (a.mode223=="child223" and node.source and not node.parents):
        bound &= ~D
    a.ceiling223(uid,bound)
    return bound


def install223(a,packet):
    """Allow one cold, explicitly detached adaptive recipient with no prior learning."""
    boundary(a)
    if (a.mode223!="adaptive223" or a.t!=0 or a.teacher_steps!=0 or a.teacher222 is not None
        or a.network222.serial or a.network222.nodes or a.network222.disabled):
        raise RuntimeError("create a new adaptive223 recipient with teacher_steps=0")
    predicates=validate_packet(packet)
    if len(predicates)!=len(set(predicates)):
        raise ValueError("repeated expression")
    a.import222(packet)
    return a.report222()["imported"]


def measured223(a):
    """Further restrict a selected packet to rules with a currently retained action score.

    One measurement can be noisy. A retained score is neither evidence of a
    nonzero true effect nor a guarantee of beneficial transfer.
    """
    boundary(a)
    g=a.network222
    keep=a.selective223()
    eligible=[p for p in g.nodes.values() if p.live and p.source]
    records=g.packet()["rules"]
    allowed=[v for p,v in zip(eligible,records,strict=True) if ("id",p.uid) in g.scores]
    keep["rules"]=[item for item in keep["rules"] if item in allowed]
    return keep
