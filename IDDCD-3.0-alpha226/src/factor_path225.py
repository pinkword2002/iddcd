"""Post-hoc path isolation. One process. Counterfactual draws never enter feedback."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose, prod
from time import monotonic, process_time
from unittest.mock import patch

import factor225 as primary
from factor_verify225 import ARMS, EDGES, Reader, decode, SEAL, DATA
from calibrate221 import calendar, world
from check218 import require
from data219 import HERE, digest, jsonline, load_rows, save_json
from expiry225 import Quarantine225
from horizon224 import pack
from lab225 import bind, bitmask, clone, monitored, receipt
from mind224 import Individual224
from rights224 import Rights224
from scenarios221 import SITE

NAME = "factor_path225"
ROWS = HERE / (NAME + "_rows.json")
OUT = HERE / (NAME + ".json")
SOURCE = "f728a6d6624082741e195222b3f5a174966d12885ad3fe5a5ad1c56b1ba843eb"
MODES = ("original", "pin")
VOTE = (("H1", "H0"), ("R1", "R0"))
GROUPS = ("rejected", "admitted")
WIDTH, END = 12, 192


def lock(freeze=False):
    require(primary.check() == SEAL and digest(DATA) == SOURCE, "wrong primary archive")
    names = (NAME+".py", NAME+"_plan.md", "factor_verify225.py", "value224.py")
    return bind(NAME, dict(lock=SEAL, archive=SOURCE, files={f:digest(HERE/f) for f in names}),
                freeze)


def sample():
    quota = Counter()
    for row in sorted(load_rows(DATA), key=lambda x:x["spec"][0]):
        require(row["seal"] == SEAL, "primary seal")
        spec, result = row["spec"], row["result"]
        if spec[3] != "proposal" or result["start"] is None:
            continue
        if any(result["arms"]["H0"]["offer"]["z"]):
            quota[spec[1]] += 1
            if quota[spec[1]] > 4:
                continue
            group = "admitted"
        else:
            group = "rejected"
        yield group, spec, result


def commands(rows):
    return [r[0] & 7 for r in rows]


def targets(original):
    for x,y in VOTE:
        a,b = (original[i] for i in (x,y))
        if a[:WIDTH] == b[:WIDTH] and commands(a[WIDTH:]) != commands(b[WIDTH:]):
            yield x,y


def binary(bits):
    return sum(int(b)<<j for j,b in enumerate(bits))


def snapshot(*state):
    # These projections contain primitives, lists, tuples and ordered dictionaries only.
    raw = repr(state)
    require(" object at " not in raw, "unstable projection")
    return sha256(raw.encode()).hexdigest()


def score_projection(g):
    return snapshot(g.scores,g.future,g.choices,g.complements,g.profile,tuple(g.delayed),
                    g.rng.getstate(),g.selector.getstate())


def outcome(b, t, n):
    require(b and b["start"] == t+1 and b["n"] == n and not b["override"], "window alignment")
    keys = ("credit","synergy","action","support_set","mass","mean","anchor")
    return {k:b[k] for k in keys}


def intervention(a, w, timer, fixed, line, tools, arm, mode, archived):
    actor, env = clone(a,w)
    actor.__class__ = primary.Intervention
    actor.timer,actor.fixed,actor.at = deepcopy(timer),deepcopy(fixed),a.t
    actor.vote,actor.protect = arm[1]=="1", arm[0]=="H"
    g = actor.network222
    ticks = []
    interventions = []
    state = {}
    old_open,old_finish = Rights224._open, Rights224._finish

    def opened(net,t,gaps,offers):
        old_open(net,t,gaps,offers)
        if mode=="pin" and t==a.t:
            net.block["match"] = (binary(net.block["z"]),)
            interventions.append("pin")

    def finish(net,b,t,late):
        if mode!="numeric" or b["start"]!=a.t+1:
            return old_finish(net,b,t,late)
        before = net.policy224
        try:
            # Only the support fed to _finish changes. contrasts(b) retains the
            # complete pre-intervention preview evidence in this sensitivity run.
            net.policy224 = "raw224"
            interventions.append("late" if late else "early")
            return old_finish(net,b,t,late)
        finally:
            net.policy224 = before

    length = WIDTH if mode=="original" else END
    with patch.object(Rights224,"_open",opened),patch.object(Rights224,"_finish",finish):
        for j in range(length):
            if j<WIDTH:
                old = actor.timer.held(actor.t,actor.wm.service,actor.planning_view(),actor.fixed)
                high = int(max(env.gaps)>=.75)
            row,event = receipt(actor,env,line[actor.t],tools)
            ticks.append(row)
            if j<WIDTH:
                r = actor._report225
                observed = [high,bitmask(old),bitmask(r["hold"]),bitmask(r["voted"]),
                            bitmask(actor._lens221),len(r["allowed"])]
                require(observed==list(archived["early"][j]),"changed early exposure",arm,j)
                actor.timer.observe(actor.t,actor.wm.service,event)
            if j==0:
                draw = {k:g.opened[k] for k in ("ids","p","draws","z","diff")}
                require(jsonline(draw)==jsonline(archived["offer"]), "different lottery",arm)
                state["input"] = snapshot(g.opened)
                state["late_anchor"] = g.opened["late"]
            elif j==11:
                state["first"] = outcome(g.last_settlement,a.t,12)
                state["learning"] = score_projection(g)
            elif j==47:
                state["mature"] = outcome(g.matured224,a.t,48)
    require(interventions=={"pin":["pin"],"numeric":["early","late"],"original":[]}[mode],
            "wrong exposure",mode)
    require(ticks[:WIDTH]==decode(archived["path"],END)[:WIDTH], "changed first actions",arm)
    if mode!="original":
        state["path"] = pack(ticks)
    return state


def simulate(group,spec,result):
    seed,scene,stream,cohort = spec
    a = Individual224(714,stream=stream)
    q = Quarantine225()
    prior, start = [], result["start"]
    arms = result["arms"]
    original = {k:decode(v["path"],END) for k,v in arms.items()}
    sensitivity = {k for pair in targets(original) for k in pair}
    out = dict(group=group,spec=list(spec),start=start)
    with monitored() as tools:
        w,parts = world(seed,scene,2240)
        line = [p for p in parts for _ in range(p.count)]
        for t in range(start):
            mark,event = receipt(a,w,line[t],tools)
            q.observe(a.t,a.wm.service,event)
            prior.append(mark)
        require(pack(prior)==result["prior"],"prefix mismatch",seed)
        fixed = primary.chosen(a,w,q,cohort)
        versions = [(SITE[s],role,at,begin,due,SITE[origin],old,new)
                    for (s,role,at),(begin,due,origin,old,new) in fixed.items()]
        require(jsonline(versions)==jsonline(result["versions"]),"version mismatch",seed)
        for mode in (*MODES,"numeric"):
            out[mode] = {k:intervention(a,w,q,fixed,line,tools,k,mode,arms[k])
                         for k in ARMS if mode!="numeric" or k in sensitivity}
    return json.loads(jsonline(out))


def check_credit(b, offer, losses, raw):
    """Independently average ordinary inverse-probability contrasts over support."""
    p,z = offer["p"],offer["z"]
    n = len(z)
    support = b["support_set"]
    require(binary(z) in support and sorted(set(support))==support and
            all(0<=m<2**n for m in support), "support")
    require(not raw or support==[binary(z)], "not an ordinary draw")
    require(len(b["action"])==len(b["credit"])==n, "settlement width")
    require(isclose(b["mean"],sum(losses)/len(losses),abs_tol=1e-12), "return mismatch")
    denominator = 0.
    credits = [0.]*(n+int(n==2))
    for mask in support:
        ps = [q if mask>>j&1 else 1.-q for j,q in enumerate(p)]
        weights = [(1 if mask>>j&1 else -1)/q for j,q in enumerate(ps)]
        mass = prod(ps)
        denominator += mass
        if n==2:
            weights.append(prod(weights))
        for j,w in enumerate(weights):
            credits[j] += mass*w*(b["anchor"]-b["mean"])
    require(isclose(b["mass"],denominator,abs_tol=1e-12),"bad mass")
    actual = b["credit"] + ([b["synergy"]] if n==2 else [])
    require((b["synergy"] is None)==(n==1) and all(isclose(x/denominator,y,abs_tol=1e-12)
            for x,y in zip(credits,actual,strict=True)), "wrong inverse-probability credit")


def audit(spec, result, row):
    initial,ticks,*_ = calendar(spec[0],spec[1],2240)
    root = Reader(initial)
    for t,r in enumerate(decode(result["prior"],result["start"])):
        root.advance(r,ticks[t])
    paths = {}
    original = {k:decode(v["path"],END) for k,v in result["arms"].items()}
    sensitivity = {k for xy in targets(original) for k in xy}
    offer = result["arms"]["H0"]["offer"]
    for mode in (*MODES,"numeric"):
        require(set(row[mode])==(sensitivity if mode=="numeric" else set(ARMS)), "bad arms")
        paths[mode] = {}
        for k,b in row[mode].items():
            path = original[k] if mode=="original" else decode(b["path"],END)
            require(path[:WIDTH]==original[k][:WIDTH] and
                    b["input"]==row["original"][k]["input"] and
                    b["late_anchor"]==row["original"][k]["late_anchor"] and
                    b["first"]["anchor"]==row["original"][k]["first"]["anchor"], "changed input")
            reader = deepcopy(root)
            losses = []
            for j,r in enumerate(path):
                reader.advance(r,ticks[root.time+j])
                if j<48:
                    gaps = reader.state[1]
                    top = max(gaps)
                    losses.append(.05*sum(gaps)+.35*top+.30*(top>=.75)+.10*(top>=1.))
            check_credit(b["first"],offer,losses[:WIDTH],mode!="original")
            if mode!="original":
                check_credit(b["mature"],offer,losses,True)
                require(b["mature"]["anchor"]==b["late_anchor"] and
                        b["mature"]["action"]==b["first"]["action"], "maturity")
            if mode=="numeric":
                require(b["first"]["action"]==row["original"][k]["first"]["action"],
                        "lost action evidence")
            elif mode=="pin":
                require(not any(x!=0 for x in b["first"]["action"]), "pin should disable contrasts")
            paths[mode][k] = path
    return paths


def edge_count(a,b,x,y):
    f,g = a["first"],b["first"]
    sc = sum(int(bool(m[1]&16))-int(bool(n[1]&16)) for m,n in zip(x,y,strict=True))
    same = x[:WIDTH]==y[:WIDTH]
    later = commands(x[WIDTH:])!=commands(y[WIDTH:])
    mask = [r[2] for r in x[:WIDTH]] == [r[2] for r in y[:WIDTH]]
    act = commands(x[:WIDTH])==commands(y[:WIDTH])
    numeric = (f["credit"],f["synergy"])==(g["credit"],g["synergy"])
    labels = f["action"]==g["action"]
    learn = same and a["input"]==b["input"] and a["learning"]==b["learning"] and f==g
    return dict(worlds=1,common_mask=int(mask),common_action=int(act),same_package=int(same),
        same_package_different_support=int(same and f["support_set"]!=g["support_set"]),
        same_package_different_numeric=int(same and not numeric),
        same_package_different_labels=int(same and not labels),
        same_package_different_later_command=int(same and later),
        same_package_different_later_trajectory=int(same and x[WIDTH:]!=y[WIDTH:]),
        same_package_different_S=int(same and sc!=0),
        same_package_and_learning=int(learn),
        same_learning_different_later_command=int(learn and later),
        same_learning_different_later_trajectory=int(learn and x[WIDTH:]!=y[WIDTH:]),
        same_learning_different_S=int(learn and sc!=0),
        signed_S_steps=sc,absolute_S_steps=abs(sc),different_S=int(sc!=0))


def summarize(rows,seal):
    stats = {g:{m:{a+"-"+b:Counter() for a,b in (EDGES if m!="numeric" else VOTE)}
                    for m in (*MODES,"numeric")} for g in GROUPS}
    worlds = {g:Counter() for g in GROUPS}
    inspected = Counter()
    cases = {m:[] for m in (*MODES,"numeric")}
    for (group,spec,result),r in zip(sample(),rows,strict=True):
        require(r["spec"]==spec and r["group"]==group and r["start"]==result["start"],
                "wrong subject")
        worlds[group][spec[1]] += 1
        paths = audit(spec,result,r)
        inspected["prefix"] += result["start"]
        for mode,arms in paths.items():
            inspected[mode] += END*len(arms)
            for i,j in (VOTE if mode=="numeric" else EDGES):
                if i not in arms:
                    continue
                key = i+"-"+j
                c = edge_count(r[mode][i],r[mode][j],arms[i],arms[j])
                stats[group][mode][key].update(c)
                if c["same_package_different_later_command"]:
                    first = next(t+1 for t,(x,y) in enumerate(zip(commands(arms[i]),commands(arms[j]),
                                 strict=True)) if x!=y)
                    cases[mode].append([spec[0],group,key,first,c["signed_S_steps"]])
    return dict(seal=seal,rows=digest(ROWS),worlds=worlds,physical_steps=inspected,
                edges=stats,late_command_cases=cases)


def run():
    parser = argparse.ArgumentParser()
    opt = parser.add_mutually_exclusive_group(required=True)
    for op in ("freeze","write","check","pilot"):
        opt.add_argument("--"+op,action="store_true")
    args = parser.parse_args()
    if args.pilot:
        spec = (32500022,"cycle",221,"proposal")
        result = json.loads(jsonline(primary.simulate(spec)))
        row = simulate("admitted",spec,result)
        audit(spec,result,row)
        print("pilot passes")
        return
    seal = lock(args.freeze)
    if args.freeze:
        print(seal)
        return
    if args.write:
        start,cpu = monotonic(),process_time()
        rows = []
        for n,(group,spec,result) in enumerate(sample(),1):
            rows.append(simulate(group,spec,result))
            if n%8==0:
                print(n,round(monotonic()-start,2),round(process_time()-cpu,2),flush=True)
        save_json(ROWS,dict(seal=seal,rows=rows))
    data = json.loads(ROWS.read_bytes())
    require(data["seal"]==seal,"wrong row seal")
    results = summarize(data["rows"],seal)
    if args.write:
        save_json(OUT,results)
    require(results==json.loads(OUT.read_bytes()),"summary mismatch")
    print(results["worlds"],results["physical_steps"])
    for m,cases in results["late_command_cases"].items():
        print(m,len(cases))


if __name__=="__main__":
    run()
