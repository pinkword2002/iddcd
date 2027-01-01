"""Glue for the new controller. Each matched arm must agree beyond the current window."""
from math import fsum, isclose, prod

from check218 import require
from horizon224 import FOLLOW, unpack

sources = ("mind224.py", "rights224.py", "value224.py", "routes224.py")


def actor(stream):
    from mind224 import Individual224
    return Individual224(714, stream=stream, teacher_steps=1024)


def code(index, n):
    require(type(index) is int and 0 <= index < 2**n, "bad class label")
    return "".join(str((index >> j) & 1) for j in range(n))


def external(row):
    return dict(credit=list(row["credit"]), synergy=row.get("synergy"),
                anchor=row["anchor"], origin=row["origin"], mean=row["mean"],
                action=list(row["action"]),
                match=sorted(code(x, len(row["credit"])) for x in row["match"]))


def record(g, tick, at):
    row = g.last_settlement if tick == 12 else g.matured224
    require(row and row["start"] == at+1 and row.get("override") is not True,
            "wrong settlement", tick, at, row)
    return external(row)


def updates(g):
    return [[h, row["start"], external(row)] for h,row in
            ((12,g.last_settlement), (48,g.matured224)) if row is not None]


def congruence(pool):
    """Compare every path, including choices and future credit, ignoring the record mask."""
    economic = {z: [x[:2] for x in unpack(q["log"], FOLLOW)] for z,q in pool.items()}
    for z, row in pool.items():
        require(set(row["credit"]) == {"12", "48"}, "missing credit")
        match = row["credit"]["12"]["match"]
        require(match == row["credit"]["48"]["match"] and z in match and
                set(match) <= pool.keys() and len(set(match)) == len(match), "non-reflexive match")
        flags = row["credit"]["12"]["action"]
        require(flags == row["credit"]["48"]["action"] and len(flags) == len(z),
                "action evidence changed")
        for j, flag in enumerate(flags):
            require(flag in (0,1,None), "unknown witness")
            if flag is None:
                continue
            for member in match:
                alternate = member[:j] + str(1-int(member[j])) + member[j+1:]
                moved = any((x[0]&7)!=(y[0]&7) for x,y in
                            zip(economic[member][:12],economic[alternate][:12],strict=True))
                require(moved == flag, "false action witness", member, alternate, flag)
        for peer in match:
            other = pool[peer]
            require(other["credit"] == row["credit"], "match credit differs", z, peer)
            require(other["updates"] == row["updates"], "later credit diverged", z, peer)
            require(economic[peer] == economic[z] and row["means"] == other["means"],
                    "matched paths changed action, receipt, need or fee", z, peer)
            require(row["events"][1:] == other["events"][1:],
                    "renewed authorization differs", z, peer)


def close(x,y):
    return isclose(x,y,rel_tol=0.,abs_tol=2e-10)


def reconstructed(pool, tick, cost, anchor, pi, ps, i):
    """Integrate over the archived partition directly, without production formulas."""
    saved = {z:q["credit"][str(tick)] for z,q in pool.items()}
    forecast, grouped = {}, {}
    baseline = saved["0"*len(ps)]["anchor"]
    require(0 <= baseline <= 1, "baseline outside outcome scale")
    for z, q in saved.items():
        require(q["anchor"] == baseline and close(q["origin"],anchor)
                and close(q["mean"],cost[z]), "different baseline")
        bucket = q["match"]
        mass = fsum(pi[u] for u in bucket)
        weight = lambda u,j: 1/(ps[j] if u[j]=="1" else ps[j]-1)
        mean = fsum(pi[u]*weight(u,i) for u in bucket)/mass
        forecast[z] = (baseline-cost[z])*weight(z,i)
        grouped[z] = (anchor-cost[z])*mean
        require(close(q["credit"][i],(baseline-cost[z])*mean), "incorrect conditional mean")
        if len(ps)==2:
            w = fsum(pi[u]*prod(weight(u,j) for j in range(2)) for u in bucket)/mass
            require(close(q["synergy"], (baseline-cost[z])*w), "incorrect interaction")
    return dict(forecast=forecast, **{"class":grouped})
