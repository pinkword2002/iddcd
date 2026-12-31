"""Coupled, four-way single-offer interventions for the frozen 219 target chooser.

Only the evaluator has a second target's outcomes. Replay independently checks
the physical ledger, authorization draws and single-history calibration.
"""
from argparse import ArgumentParser
from collections import deque
from copy import deepcopy
from math import exp, fsum, isclose, isfinite
from pathlib import Path
from random import Random
from statistics import fmean, quantiles
import json

from bench217 import static_checks, check_cost
from check218 import calendar, physical
from data219 import HERE, load_rows, save_rows, save_json, digest
from mind219 import Individual219, SCHEDULE, FADE, STRENGTH, price, chance
from offer219 import INDEX as X, FIELDS
from predict219 import predict, stratum
from prev212 import SITES212
from scenes217 import World217, SCENES


SEEDS = tuple(range(2197500, 2197548))
T, H, B = 1024, 12, 50000
STREAM = "IDDCD/219/targets/streams"
SAMPLE = "IDDCD/219/targets/cluster"
SITE = {site: i for i, site in enumerate(SITES212)}
TAG = "targets219"
TRACE = ("p_change", "raw", "correction", "mass", "gain", "severe", "focus",
         "score", "m0", "m1", "p", "p0", "mid")
PRIMARY = ("M_first", "M_uniform", "G_first", "G_uniform", "V_uniform", "C_bias",
           "G_bias", "C_excess", "G_excess", "V_excess")


def check(test, *message):
    if not test:
        raise AssertionError(message)


def same(x, y):
    check(isclose(x, y, rel_tol=0., abs_tol=2.e-12), "disagreement", x, y)


def jobs():
    rng = Random(STREAM)
    return [(s, world, rng.getrandbits(64)) for s in SEEDS for world in SCENES]


class Observer(Individual219):
    """With no override, return the unmodified parent decision.

    On a copied pre-action state only, reinsert a different candidate with its
    own predictions, deadline, probability and pre-existing feedback stratum.
    Offer enrollment and assignment are inherited unchanged in both cases.
    """
    override = None

    def _select219(self, options):
        winner, original = super()._select219(options)
        proposals = []
        for i, (z, x) in enumerate(options):
            v = self.feedback219.forecast(x, True)
            score = price(v, self.schedule[1])
            p = chance(score, v["p_change"], self.schedule)
            p0 = chance(score-v["correction"], v["p_change"], self.schedule)
            info = .7*z["due_gain"]+.3*z["saved"]/(z["deadline"]-1)
            item = dict(v, start=z["start"], target=z["target"], index=i,
                        count=len(options), score=score, information=info,
                        legacy_prior=z["prior"], options=original["options"], p=p, p0=p0)
            check(all(item[k] == a for k, a in original["options"][i].items()), "proposal")
            proposals.append(item)
        check(original == proposals[winner], "changed natural policy")
        self.record = [[SITE[v["target"]], list(x), [v[k] for k in TRACE]]
                       for v, (_, x) in zip(proposals, options, strict=True)]
        if self.override is None:
            return winner, original
        i, self.override = self.override, None
        check(len(options) == 2 and type(i) is int and i in (0, 1), "bad intervention")
        return i, proposals[i]


def tick(a, w, forced=None):
    o, d, rates, old, before = w.public, w.gaps, w.rates, a.provisional, a.queries215
    act = a.decide(o, d, force217=forced)
    z, v, q = a.last, a._choice219, a._view["offer"]
    static_checks(a, z, act, o, old)
    signal = 0 if not q else 1+int(q["kind"] == "cross")+2*int(q["chosen"])
    check(a.queries215-before == int(signal == 3) and len(a.refs) <= 4, "retrieval")
    idx = target = 0
    if v:
        idx, target = v["index"], SITE[v["target"]]+1
        check(signal in (2, 4) and v["start"] == a.t+1 and v["p"] == q["p"]
              and v["chosen"] == q["chosen"] and v["target"] == a._choice218["target"]
              and v["target"] == a._view["target"] and q["kind"] == "cross"
              and a.record[idx][0] == target-1 and v["count"] == len(a.record)
              and q["p"] == a.feedback219.pending[a.t+1]["p"], "wrong target")
    else:
        check(signal not in (2, 4) and forced is None, "missing offer")
    code = act + (z["tokens"] << 3) + (signal << 12) + (SITE[o.site] << 15)
    code += (target << 20) + (idx << 25)
    packed = [code, q["p"]] if q else code
    receipt = w.step(act, z["tokens"])
    check_cost(o, d, rates, act, z["tokens"], receipt)
    a.receive(receipt)
    check(bool(a._judgment217) == (z["kind"] == "trial" or any(receipt.intake)),
          "closure")
    # Include full public observations and attribution in the in-memory
    # factual equality test, not only the action or total reward.
    return packed, receipt, v, a.feedback219.last, a._view, a._choice218


def fork(a, w, index, authorize, event):
    a.override = index
    trace = [tick(a, w, authorize)]
    v = a._choice219
    check(a.override is None and v["index"] == index and v["chosen"] is authorize
          and a.record == event["cards"] and v["start"] == event["start"]
          and [v[k] for k in TRACE] == event["cards"][index][2], "branch changed bid")
    trace.extend(tick(a, w) for _ in range(H-1))
    label = a.feedback219.last
    check(label and label["start"] == event["start"] and label["stop"] == a.t
          and label["chosen"] is authorize and label["prediction"] == v["gain"],
          "missing 12-step feedback")
    return trace, label["score"]


def snapshot(a, w):
    # The read-only perception table is shared. All mutable policy, world,
    # eligibility and random-stream states are independent copies.
    return deepcopy((a, w), {id(a.port.bank): a.port.bank})


def simulate(job, steps=T):
    seed, scene, stream = job
    a, w = Observer(714, stream=stream), World217(seed, scene)
    history, events, pending, tail = [], [], deque(), deque(maxlen=H)
    for n in range(1, steps+1):
        ready = (n+H-1 <= steps and a._recent217 == (n-1, w.public.site)
                 and w.public.ready and n > a.timing218.until)
        initial = snapshot(a, w) if ready else None
        actual = tick(a, w)
        history.append(actual[0])
        tail.append(actual)
        v = actual[2]
        if v:
            event = dict(start=n, winner=v["index"], buy=v["chosen"], cards=a.record)
            events.append(event)
            if v["count"] == 2 and n+H-1 <= steps:
                check(ready, "missed pre-action snapshot")
                paths, scores = [], []
                for j in range(4):
                    index, authorize = j//2, bool(j%2)
                    clone = snapshot(*initial) if j < 3 else initial
                    trace, score = fork(*clone, index, authorize, event)
                    paths.append([row[0] for row in trace])
                    scores.append(score)
                    if index == v["index"] and authorize == v["chosen"]:
                        pending.append((n, trace))
                event.update(paths=paths, scores=scores)
        if pending and pending[0][0] == n-H+1:
            begin, trace = pending.popleft()
            check(list(tail) == trace, "factual reproduction", seed, scene, begin)
    check(not pending and len(events) == a.progress219()["invited"], "sample coverage")
    return dict(seed=seed, scene=scene, stream=stream, history=history, events=events)


def unpack(record):
    x, p = record if isinstance(record, list) else (record, None)
    act, tok, sig = x & 7, (x >> 3) & 511, (x >> 12) & 7
    s, target, idx = (x >> 15) & 31, ((x >> 20) & 31)-1, x >> 25
    check(0 <= sig <= 4 and 0 <= s < 20 and idx in (0, 1), "code")
    check((p is not None and .1 <= p <= .9) if sig else p is None, "propensity")
    if sig in (2, 4):
        check(0 <= target < 20 and s != target and (sig != 4 or act in (1, 2, 3)),
              "cross-site choice")
    else:
        check(target == -1 and not idx, "spurious site")
    return act, tok, sig, s, target, idx, p


def reconstruct(start, ticks, offset, rows, coins, coin=0, previous=(), force=None):
    """Recompute outcomes independently from command lanes and the world seed."""
    window = deque((x[2] for x in previous[-31:]), maxlen=32)
    state, out = start, []
    for j, row in enumerate(rows):
        cmd, tok, sig, s, target, index, p = unpack(row)
        check(s == state[0], "physical position")
        before = coin
        if sig:
            authorized = coins[coin] < p if j or force is None else force
            coin += 1
            check(authorized == (sig >= 3), "coin or forced response changed")
        if force is not None and not j:
            check(sig in (2, 4), "not a cross-site intervention")
        step = offset+j
        state, gap, high, hit, end, fee, intake, cost = physical(
            state, ticks[step], step, cmd, tok)
        window.append((cmd, sig))
        check(sum(c == 6 for c, _ in window) <= 2 and
              sum(z == 3 for _, z in window) <= 10 and
              sum(z == 4 for _, z in window) <= 4 and
              sum(z in (2, 4) for _, z in list(window)[-6:]) <= 1, "rolling budget")
        out.append((state, gap, (cmd, sig), high, hit, end, before))
    return out


def forecast(card, cells, gaps, options, pos):
    target, x, saved = card
    check(len(x) == len(FIELDS) and all(isfinite(y) for y in x) and
          x[X["second"]] == pos and min(2, x[X["n_checks"]]) == options and
          0 <= target < 20 and x[X["checks_distance"]] in (1, 2), "features")
    same(x[X["mean_gap"]], sum(gaps)/5)
    same(x[X["max_gap"]], max(gaps))
    v = predict(x)
    key = stratum(x)
    mass, error = cells.get(key, (0., 0.))
    u = v["p_change"] * max(-.012, min(.012, error/(mass+STRENGTH)))
    v.update(correction=u, gain=v["raw"]+u, mass=mass,
             m0=v["mid"]-.5*v["raw"], m1=v["mid"]+.5*v["raw"])
    threshold, weight, scale = SCHEDULE
    v["score"] = v["gain"] + weight*(.20*v["severe"]+.10*v["focus"])
    for k, score in (("p", v["score"]), ("p0", v["score"]-u)):
        logit = max(-24., min(24., scale*(score-threshold)))
        v[k] = max(.1, min(.9, .1+.8*v["p_change"]/(1.+exp(-logit))))
    for k, stored in zip(TRACE, saved, strict=True):
        same(v[k], stored)
    return dict(v, key=key, target=target)


def feedback(v, buy, initial, D):
    b = v["m1"] if buy else v["m0"]
    return v["raw"]+(initial-D-b)/(v["p"] if buy else v["p"]-1.)


def result(path, focus):
    return dict(cmd="".join(str(x[2][0]) for x in path), D=fmean(x[1] for x in path),
                S=fmean(x[3] for x in path), F=fmean(x[0][1][focus] for x in path))


def target_value(no, yes, v):
    c = int(no["cmd"][1:] != yes["cmd"][1:])
    g = no["D"]-yes["D"]
    utility = g + SCHEDULE[1]*(.20*(no["S"]-yes["S"])+.10*(no["F"]-yes["F"]))
    mixture = no["D"]-v["p"]*g  # exact tie if both arms are identical
    same(mixture, (1.-v["p"])*no["D"]+v["p"]*yes["D"])
    return dict(site=v["target"], C=c, G=g, V=utility, M=mixture,
                C_hat=v["p_change"], G_hat=v["gain"], V_hat=v["score"],
                C_bias=v["p_change"]-c, G_bias=v["gain"]-g, V_bias=v["score"]-utility,
                C_brier=(v["p_change"]-c)**2, G_mse=(v["gain"]-g)**2,
                G_raw=v["raw"], p=v["p"], p0=v["p0"], pG=v["p"]*g,
                D0=no["D"], D1=yes["D"], no=no["cmd"], yes=yes["cmd"])


def recheck(row, steps=T):
    seed, scene, stream = (row[k] for k in ("seed","scene","stream"))
    rng = Random("IDDCD217/benefit/"+str(stream))
    coins = [rng.random() for _ in range(steps+H)]
    root, ticks = calendar(seed, scene, steps)
    actual = row["history"]
    check(len(actual) == steps, "short history")
    history = reconstruct(root, ticks, 0, actual, coins)
    opportunities = [i+1 for i,x in enumerate(history) if x[2][1] in (2,4)]
    check(opportunities == [e["start"] for e in row["events"]], "incomplete ledger")
    pending, cells, results = deque(), {}, []
    for e in row["events"]:
        n, k, buy = e["start"], e["winner"], e["buy"]
        i = n-1
        check(i > 0 and history[i-1][5] and not history[i-1][4], "no settled miss")
        state = history[i-1][0]
        gaps = state[1]
        initial = sum(gaps)/5
        while pending and pending[0][0] < n:
            _, key, error = pending.popleft()
            mass, total = cells.get(key, (0., 0.))
            cells[key] = (FADE*mass+1., FADE*total+error)
        count = len(e["cards"])
        check(count in (1,2) and type(k) is int and type(buy) is bool, "choices")
        vs = [forecast(card, cells, gaps, count, j) for j,card in enumerate(e["cards"])]
        check(k == max(range(count),key=lambda j:vs[j]["score"]) and
              len({v["target"] for v in vs}) == count, "wrong ranking or duplicate")
        chosen = vs[k]
        _, _, sig, _, dest, selected, p = unpack(actual[i])
        check((sig == 4) == buy and selected == k and dest == chosen["target"], "selected")
        same(p, chosen["p"])
        full = i+H <= steps
        if full:
            D = fmean(x[1] for x in history[i:i+H])
            sc = feedback(chosen, buy, initial, D)
            pending.append((n+H-1, chosen["key"], sc-chosen["raw"]))
        if count < 2 or not full:
            check("paths" not in e and "scores" not in e, "imputed or extra branch")
            continue
        check(len(e["paths"]) == len(e["scores"]) == 4 and
              e["paths"][k*2+int(buy)] == actual[i:i+H], "actual path mismatch")
        anchor = max(range(5),key=gaps.__getitem__)
        answers = []
        for j,v in enumerate(vs):
            pair = []
            for taken in (False, True):
                position = j*2+int(taken)
                path = e["paths"][position]
                check(len(path) == H, "missing future")
                _, _, _, _, target, idx, p = unpack(path[0])
                check(idx == j and target == v["target"], "wrong target")
                same(p, v["p"])
                trace = reconstruct(state,ticks,i,path,coins,history[i][6],history[max(0,i-31):i],taken)
                outcome = result(trace, anchor)
                same(feedback(v,taken,initial,outcome["D"]),e["scores"][position])
                pair.append(outcome)
            q = target_value(*pair,v)
            s0, s1 = e["scores"][j*2:j*2+2]
            same((1.-v["p"])*s0+v["p"]*s1,q["G"])
            check(e["cards"][j][1][X["same_first_move"]] ==
                  int(q["no"][0] == q["yes"][0]), "first move alignment")
            answers.append(q)
        A, B = answers
        check(A["no"][0] == B["no"][0], "target modified immediate skip")
        results.append(dict(seed=seed,scene=scene,start=n,anchor=anchor,k=k,buy=buy,
                            first=A, second=B))
    return results


def contrasts(first, second, winner):
    a, b = first, second
    chosen = (a, b)[winner]
    def excess(field):
        return chosen[field]-(a[field]+b[field])*.5
    values = dict(M_first=a["M"]-chosen["M"], M_uniform=-excess("M"),
                  G_first=chosen["G"]-a["G"], G_uniform=excess("G"), V_uniform=excess("V"),
                  C_bias=chosen["C_bias"], G_bias=chosen["G_bias"],
                  C_excess=excess("C_bias"), G_excess=excess("G_bias"),
                  V_excess=excess("V_bias"))
    check(tuple(values) == PRIMARY, "wrong comparison family")
    values.update(skip_first=a["D0"]-chosen["D0"], active_first=chosen["pG"]-a["pG"],
                  skip_uniform=-excess("D0"), active_uniform=excess("pG"))
    for baseline in ("first", "uniform"):
        same(values["M_"+baseline], values["skip_"+baseline]+values["active_"+baseline])
    return values


def describe(items):
    if not items:
        return {"n": 0}
    out = dict(n=len(items))
    for k in items[0]:
        if k not in ("site","no","yes"):
            out[k] = fmean(r[k] for r in items)
    for k in ("C","G","V"):
        same(out[k+"_bias"],out[k+"_hat"]-out[k])
    same(out["M"], out["D0"]-out["pG"])
    out.update(positive=sum(x["G"]>.01 for x in items),
               negative=sum(x["G"]<-.01 for x in items),
               neutral=sum(abs(x["G"])<=.01 for x in items))
    return out


def groups(rows):
    first = [x["first"] for x in rows]
    second = [x["second"] for x in rows]
    winner = [(x["first"],x["second"])[x["k"]] for x in rows]
    other = [(x["first"],x["second"])[1-x["k"]] for x in rows]
    return dict(first=first, second=second, winner=winner, other=other, uniform=first+second)


def calibration(items):
    # Fixed C bins and four descriptive signed-G bands. The uniform plan
    # averages both target outcomes, not the predictions before squaring.
    cs = [[],[],[],[],[]]
    gs = [[],[],[],[]]
    for item in items:
        cs[min(4,int(5*item["C_hat"]))].append(item)
        gs[sum(item["G_hat"]>=b for b in (-.005,0.,.005))].append(item)
    return dict(C=[describe(group) for group in cs], G=[describe(group) for group in gs])


def tests(clusters, reps=B):
    rng = Random(SAMPLE)
    n = len(clusters)
    draws = [bytes(rng.randrange(n) for _ in range(n)) for _ in range(reps)]
    weights = [len(g) for g in clusters]
    den = [sum(map(weights.__getitem__, ids)) for ids in draws]
    check(min(den) > 0, "empty bootstrap draw")
    report = {}
    for name in PRIMARY:
        sums = [fsum(x[name] for x in g) for g in clusters]
        vals = [fsum(map(sums.__getitem__, ids))/d for ids,d in zip(draws,den,strict=True)]
        q = quantiles(vals,n=40*len(PRIMARY),method="inclusive")
        report[name] = dict(mean=fsum(sums)/sum(weights), interval=[q[0],q[-1]],
                            sign="positive" if q[0]>0 else "negative" if q[-1]<0 else "unclear")
    return report


def summarize(rows):
    counts = dict(worlds=0,invited=0,single=0,double=0,censored=0,complete=0)
    clusters = {k:[] for k in SEEDS}
    records, diffs = [], []
    for row, job in zip(rows, jobs(), strict=True):
        check(tuple(row[k] for k in ("seed","scene","stream")) == job, "job sequence")
        converted = recheck(row)
        for x in converted:
            changes = contrasts(x["first"],x["second"],x["k"])
            clusters[row["seed"]].append(changes)
            diffs.append(changes)
        records.extend(converted)
        counts["worlds"] += 1
        counts["invited"] += len(row["events"])
        counts["complete"] += len(converted)
        for event in row["events"]:
            if len(event["cards"]) == 1:
                counts["single"] += 1
            else:
                counts["double"] += 1
                counts["censored"] += int(event["start"]+H-1 > T)
    check(counts["complete"]+counts["censored"] == counts["double"] and
          counts["single"]+counts["double"] == counts["invited"], "counts")
    counts.update(main_ticks=T*counts["worlds"], branch_ticks=4*H*len(records),
                  chosen_second=sum(x["k"] for x in records),
                  authorized=sum(x["buy"] for x in records),
                  changed_skip_actions=sum(r["first"]["no"] != r["second"]["no"] for r in records),
                  changed_skip_D=sum(abs(r["first"]["D0"]-r["second"]["D0"])>1.e-12 for r in records),
                  changed_active_D=sum(abs(r["first"]["D1"]-r["second"]["D1"])>1.e-12 for r in records),
                  score_ties=sum(r["first"]["V_hat"] == r["second"]["V_hat"] for r in records))
    metrics = tests(list(clusters.values()))
    positive = lambda key: metrics[key]["sign"] == "positive"
    decision = dict(mixture=positive("M_first") and positive("M_uniform"),
                    changed_overestimate=positive("C_bias") and positive("C_excess"),
                    gain_overestimate=positive("G_bias") and positive("G_excess"))
    means = {k:fmean(v[k] for v in diffs) for k in diffs[0]}
    for key in PRIMARY:
        same(metrics[key]["mean"], means[key])
    arms = groups(records)
    table = {k:describe(v) for k,v in arms.items()}
    # Uniform has two candidate rows for each history. No doubling of its
    # sample size in inference.
    same(means["M_uniform"],table["uniform"]["M"]-table["winner"]["M"])
    same(means["M_first"],table["first"]["M"]-table["winner"]["M"])
    examples, wins = {}, {}
    for key, test in (
        ("M_worse", lambda d,r: d["M_first"] < -1.e-12),
        ("M_better", lambda d,r: d["M_first"] > 1.e-12),
        ("skip_difference", lambda d,r: abs(r["first"]["D0"]-r["second"]["D0"])>1.e-12),
        ("second_true_score_loss", lambda d,r: d["V_uniform"]<-.01 and r["k"]==1)):
        found = [(d,r) for d,r in zip(diffs,records,strict=True) if test(d,r)]
        wins[key] = len(found)
        examples[key] = dict(changes=found[0][0], **found[0][1]) if found else None
    by_scene = {}
    for scene in SCENES:
        items = [r for r in records if r["scene"] == scene]
        by_scene[scene] = {k:describe(v) for k,v in groups(items).items()}
    return dict(counts=counts, tests=metrics, decision=decision, means=means, policies=table,
                calibration={k:calibration(v) for k,v in arms.items()}, by_scene=by_scene,
                subgroup_counts=wins, examples=examples,
                settings=dict(world_seeds=list(SEEDS),scenes=list(SCENES), T=T,H=H,B=B,
                              streams=STREAM,bootstrap=SAMPLE,controller_schedule=list(SCHEDULE),
                              plan_sha256=digest(HERE/"targets_plan219.md"),
                              prior_sha256=digest(HERE/"prior219.json")))


def compute(folder):
    from hashlib import sha256
    names = ("targets219.py", "targets_plan219.md", "mind219.py", "prior219.json",
             "predict219.py", "offer219.py", "routing219.py", "mind216.py", "scenes217.py")
    stamp = sha256("".join(digest(HERE/n) for n in names).encode()).hexdigest()[:16]
    cache = folder/".runtime"/TAG/stamp
    cache.mkdir(exist_ok=True,parents=True)
    for k, job in enumerate(jobs(),1):
        name = cache/f"{k:03d}.jsonl.gz"
        if name.exists():
            row, = load_rows(name)
        else:
            row = simulate(job)
            save_rows(name,[row])
        check(tuple(row[n] for n in ("seed","scene","stream")) == job, "wrong checkpoint")
        yield row
        if k % len(SCENES) == 0:
            print(TAG, k, "/", len(jobs()), flush=True)


def main():
    p = ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true",help="recount archived trials with no simulator")
    args = p.parse_args()
    log = args.out/(TAG+".jsonl.gz")
    summary = args.out/(TAG+".json")
    if not args.check:
        if log.exists() or summary.exists():
            p.error("use a fresh output directory or --check")
        save_rows(log, compute(args.out))
    report = summarize(load_rows(log))
    report["raw_sha256"] = digest(log)
    if args.check:
        check(json.loads(summary.read_bytes()) == report, "summary disagreement")
    else:
        save_json(summary, report)
    print(report["counts"])
    print(report["decision"])


if __name__ == "__main__":
    main()
