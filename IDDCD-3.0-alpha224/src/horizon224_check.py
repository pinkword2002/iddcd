"""External replay: integer-site physics, support and expectation checks.

Reading the saved archive does not construct a policy or a Habitat. Primary
uncertainty is clustered by world. No individual time step is a replicate.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations, zip_longest
import json
from math import fsum, isclose, isfinite, prod, sqrt
from random import Random
from statistics import fmean

from calibrate221 import calendar
from check218 import physical, require
from data219 import HERE, digest, load_rows, save_json
import horizon224 as h
from stats220 import paired, resamples

DRAWS, REPS = 62407654, 50_000
EPS = 1e-10
CUTS = (12, 48, 192)


def burden(d):
    return sum(d)/20 + .35*max(d) + .3*(max(d)>=.75) + .1*(max(d)>=1.)


def close(x, y):
    return type(y) in (int, float) and isclose(x, y, rel_tol=0, abs_tol=2e-11)


def physics(log, state, ticks, at, prefix):
    """Replay action codes, cooldowns, commitment, charges and rolling budgets."""
    require((at == 0 and not prefix) or (at >= 31 and len(prefix) == 31), "prefix")
    history = []
    previous = -10
    states, costs = [state], []
    for j, (raw, flags, mask) in enumerate(prefix+log):
        cmd = raw & 7
        reads = (raw >> 12) & 7
        launch = raw >> 15
        event = flags & 7
        require(cmd <= 6 and 0 <= mask < 2**20 and flags < 64 and event <= 4 and
                launch == (event == 4) and reads == (event == 3) and
                (not launch or cmd in (1,2,3)) and (not flags & 8 or event in (2,4)),
                "invalid event", j)
        if event in (2,4):
            require(j-previous >= 6, "duplicated check")
            previous = j
        history.append((cmd == 6, reads, launch))
        if j < len(prefix):
            continue
        for z, limit in enumerate((2,10,4)):
            require(sum(entry[z] for entry in history[-32:]) <= limit, "rolling budget")
        t = at+j-len(prefix)
        state, _, high, hit, *_ = physical(state, ticks[t], t, cmd, (raw >> 3) & 511)
        require((flags >> 4) == high+2*hit, "bad intake or high-need marker", t)
        states.append(state)
        costs.append(burden(state[1]))
    return states, costs


def draws(stream, skip=0):
    r = Random("IDDCD223/rights/"+str(stream))
    for _ in range(skip):
        r.random()
    return r


def verify(path, anchor, ticks, stream, start=0, preceding=None, consumed=0):
    n = h.FOLLOW if start else h.STEPS
    log = h.unpack(path["log"], n)
    states, costs = physics(log, anchor, ticks, start, preceding or [])
    cuts = CUTS if start else (h.STEPS,)
    require(len(path["means"]) == len(cuts) and all(
        close(fmean(costs[:m]),v) for m,v in zip(cuts,path["means"])), "loss precision")
    last = max(h.CUT, start)
    rng = draws(stream, consumed)
    for i, (at, ids, probs, z, tape) in enumerate(path["events"]):
        require(last <= at < start+n and max(states[at-start][1]) < .75 and
                len(ids) in (1,2) and len(ids) == len(set(ids)) == len(probs) == len(z) == len(tape)
                and all(type(j) is int and j > 0 for j in ids), "unsafe or ineligible opening")
        for p, bit, value in zip(probs,z,tape,strict=True):
            require(0 < p < 1 and 0 <= value < 1 and bit in ("0","1") and
                    (value < p) == (bit == "1"), "support")
            raw = rng.random()
            if start and i == 0 and (raw < p) != (bit == "1"):
                raw = p * (raw-p)/(1-p) if raw >= p else p+(1-p)*raw/p
            require(close(raw,value), "rng stream mismatch", at)
        last = at+12
    return log, states, costs


def probabilities(ps):
    pi = {z: prod(p if x=="1" else 1-p for x,p in zip(z,ps,strict=True))
          for z in h.arms(len(ps))}
    require(min(pi.values()) > 0 and close(1., fsum(pi.values())), "complete support")
    return pi


def change(cost, i, ps):
    effect = 0.
    for z in cost:
        if z[i] == "1":
            continue
        r = prod(p if v=="1" else 1-p for j,(v,p) in enumerate(zip(z,ps,strict=True)) if j != i)
        on = z[:i]+"1"+z[i+1:]
        effect += r*(cost[z] - cost[on])
    return effect


def error(term, pi, truth):
    expected = fsum(pi[z]*v for z,v in term.items())
    return dict(max_error=abs(expected-truth),
                mse=fsum(pi[z]*(v-truth)**2 for z,v in term.items()))


def estimate(cost, ps, anchor, pool, tick, version):
    pi = probabilities(ps)
    require(set(cost) == set(pool) == set(pi), "missing counterfactual")
    output = []
    for i,p in enumerate(ps):
        delta = change(cost,i,ps)
        raw = {z:(anchor-c)/(p if z[i]=="1" else p-1) for z,c in cost.items()}
        ht = error(raw, pi, delta)
        require(ht["max_error"] <= EPS, "raw HT identity")
        item = dict(truth=delta, ht=ht)
        if tick == 12 or (version == 224 and tick == 48):
            rec = {}
            for z,v in pool.items():
                m = v["credit"][str(tick)]["credit"]
                require(len(m) == len(ps) and all(isfinite(q) for q in m), "unusable estimate")
                rec[z] = m[i]
                if version == 223:
                    require(close(raw[z], m[i]), "223 credit")
            item["policy"] = error(rec, pi, delta)
            if version == 224:
                from horizon224_v224 import reconstructed
                variants = reconstructed(pool, tick, cost, anchor, pi, ps, i)
                for name, values in variants.items():
                    item[name] = error(values, pi, delta)
        output.append(item)
    interaction = None
    if len(ps) == 2:
        interaction = cost["10"]+cost["01"]-cost["11"]-cost["00"]
    return dict(nodes=output, interaction=interaction)


def examine(pool, event, at, prefix, states, ticks, stream, count, version):
    _, ids, ps, z, _ = event
    pi = probabilities(ps)
    require(pool.keys() == pi.keys(), "incomplete intervention")
    logs, costs = {}, {m:{} for m in CUTS}
    for arm, path in pool.items():
        open0 = path["events"][0]
        require(open0[:3] == event[:3] and open0[3] == arm, "slate changed")
        log, _, losses = verify(path, states[at], ticks, stream, at, prefix[at-31:at], count)
        logs[arm] = log
        for m in CUTS:
            costs[m][arm] = fmean(losses[:m])
    require(logs[z] == prefix[at:at+h.FOLLOW], "changed factual arm")
    anchor = burden(states[at][1])
    effects = {m:estimate(costs[m],ps,anchor,pool,m,version) for m in CUTS}
    freq = Counter()
    if version == 224:
        from horizon224_v224 import congruence
        congruence(pool)
    for a,b in combinations(sorted(pool), 2):
        freq["arm_pairs"] += 1
        same = [logs[a][j][:2] == logs[b][j][:2] for j in range(h.FOLLOW)]
        if all(same[:12]):
            freq["same_short"] += 1
            if not all(same):
                freq["later_diverge"] += 1
        if version == 224 and b in pool[a]["credit"]["12"]["match"]:
            freq["grouped"] += 1
            freq["different_mask"] += int(logs[a] != logs[b])
    if len(ids) == 2:
        masks = {k:v[0][2] for k,v in logs.items()}
        for unit in ("01","10"):
            partner = unit[::-1]
            if masks[unit] == masks["00"] and masks["11"] != masks[partner]:
                freq["veto"] += 1
                delta = costs[192][partner] - costs[192]["11"]
                freq["veto_help" if delta > EPS else "veto_harm" if delta < -EPS else "veto_tie"] += 1
    return dict(contrast=effects, counter=freq, ids=ids, at=at,
                action={m:len({tuple(v[0] & 7 for v in x[:m]) for x in logs.values()}) > 1
                        for m in CUTS})


def row_checks(row, spec, version):
    seed, scene, stream = spec
    require((row["seed"],row["scene"],row["stream"],row["version"]) == (*spec, version),
            "world assignment")
    state, ticks, *_ = calendar(seed,scene,h.STEPS)
    known, states, _ = verify(row["path"], state, ticks, stream)
    events = row["path"]["events"]
    expected = {}
    seen = set()
    offsets = {}
    count = 0
    for event in events:
        t = event[0]
        offsets[t] = event,count
        count += len(event[1])
        if t+192 > 2240:
            continue
        for category in ("first", "pair"):
            flag = t < 1536, category
            if flag not in seen and (category == "first" or len(event[1]) == 2):
                expected.setdefault(t, []).append(category)
                seen.add(flag)
    require(list(expected.items()) == [(q["at"],q["tags"]) for q in row["forks"]],
            "outcome-dependent selection")
    paths, measured = 0, []
    for f in row["forks"]:
        at = f["at"]
        e, used = offsets[at]
        pool = f["paths"]
        require(pool[e[3]]["events"] == [u for u in events if at <= u[0] < at+192],
                "realized future policy changed")
        paths += len(pool)
        item = examine(pool, e, at, known, states, ticks, stream, used, version)
        item.update(seed=seed, scene=scene, tags=f["tags"])
        measured.append(item)
    routes = row["routes"]
    require(sum(routes.get(z,0) for z in ("normal","direct","familiar")) == 2*h.STEPS+paths*192,
            "missing consciousness paths")
    return measured, paths, count


def transitions(items, left, right, tol=EPS):
    counts = dict(same=0, reversed=0, delayed=0, vanished=0, null=0)
    first = {}
    for key,a,b in items:
        s = int(a>tol)-int(a< -tol)
        t = int(b>tol)-int(b< -tol)
        flag = ("reversed" if s*t<0 else "same" if s*t>0 else
                "delayed" if t else "vanished" if s else "null")
        counts[flag] += 1
        if flag in ("reversed","delayed"):
            first.setdefault(flag,dict(origin=key,short=a,long=b))
    return dict(n=sum(counts.values()), left=left,right=right,tolerance=tol,
                counts=counts, examples=first)


def timing(records, joint=False):
    def pairs(a,b):
        for v in records:
            key = [v["seed"],v["scene"],v["at"]+1]
            left, right = v["contrast"][a],v["contrast"][b]
            if joint:
                yield key+v["ids"],left["interaction"],right["interaction"]
            else:
                for node,x,y in zip(v["ids"],left["nodes"],right["nodes"],strict=True):
                    yield key+[node],x["truth"],y["truth"]
    return {f"{a}-{b}": [transitions(pairs(a,b),a,b,tol) for tol in (EPS,.005)]
            for a,b in combinations(CUTS,2)}


def precision(records, version):
    """One average per independent world. Subjects with no eligible history are reported."""
    by_seed = {}
    for row in records:
        by_seed.setdefault(row["seed"], []).append(row)
    summary = {}
    for tick in ([12] if version == 223 else [12,48]):
        htm, actual, bias = [], [], []
        for group in by_seed.values():
            windows = [n["contrast"][tick]["nodes"] for n in group]
            for key, output in (("ht",htm),("policy",actual)):
                output.append(fmean(fmean(item[key]["mse"] for item in r) for r in windows))
            bias.extend(item["policy"]["max_error"] for r in windows for item in r)
        require(len(htm) >= 2, "too few worlds")
        result = dict(n=len(htm), ht_rmse=sqrt(fmean(htm)), policy_rmse=sqrt(fmean(actual)),
                      max_abs_conditional_error=max(bias), above_tolerance=sum(b>EPS for b in bias))
        if version == 224:
            for variant in ("forecast", "class"):
                result[variant+"_rmse"] = sqrt(fmean(fmean(fmean(
                    item[variant]["mse"] for item in r["contrast"][tick]["nodes"])
                    for r in group) for group in by_seed.values()))
            x = [a-b for a,b in zip(actual,htm,strict=True)]
            result["mse_delta"] = paired(x, resamples(len(x),DRAWS,REPS), 2, strict=True)
        summary[str(tick)] = result
    return summary


def analyze(version):
    lock = h.check(version)
    path = h.archive(version)
    records = []
    paths = slots = 0
    for spec,row in zip_longest(h.specs(),load_rows(path)):
        require(spec and row and row["lock"] == lock, "missing or changed data")
        q,n,k = row_checks(row,spec,version)
        records.extend(q)
        paths += n
        slots += k
    main = [x for x in records if "first" in x["tags"]]
    interaction = [x for x in records if "pair" in x["tags"]]
    freq = Counter()
    for r in records:
        freq.update(r["counter"])
    return dict(lock=lock, archive=digest(path), version=version, seeds=h.N, scenes=len(h.CASES),
                factual_steps=h.N*len(h.CASES)*h.STEPS, ballot_slots=slots, openings=len(records),
                paths=paths, branch_steps=paths*h.FOLLOW, first=len(main), pair=len(interaction),
                first_marginal=timing(main), pair_interaction=timing(interaction,True),
                precision=precision(main,version), contrasts=dict(freq),
                first_action_changes={str(m):sum(v["action"][m] for v in main) for m in CUTS})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("version", type=int, choices=h.VERSIONS)
    opts = cli.add_mutually_exclusive_group()
    opts.add_argument("--write", action="store_true")
    opts.add_argument("--test", action="store_true")
    arg = cli.parse_args()
    if arg.test:
        for j,scene in enumerate(h.CASES):
            row, = load_rows(h.BASE / f"dev{arg.version}-{j}.gz")
            q,n,k = row_checks(row, (62409910+j, scene, 735+j), arg.version)
            print(j,len(q),n,k)
    else:
        report = HERE / f"horizon224_v{arg.version}.json"
        result = analyze(arg.version)
        if arg.write:
            save_json(report,result)
        else:
            require(result == json.loads(report.read_bytes()), "report mismatch")
        print(digest(report),result["precision"])
