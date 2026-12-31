"""Independent ledger reader. No agent, simulator or project estimator imports."""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
from random import Random
from statistics import fmean
from struct import pack

from audit_check221 import (Calendar, charges, ensure, intervals, matching, run_length,
                            signature, step)

HOME = Path(__file__).resolve().parent
WORLDS = range(42400000, 42400096)
TESTS = ("hold", "flip")
GROUPS = ("full", "mute", "restrict", "previous")
BILL = ("calls", "tokens", "checks", "reads", "paid", "references", "hits", "double",
        "normal", "familiar", "direct")
LIMITS = {"S": .010, "D": .005, "C": .005, "U": .010, "L": 25., "Y": 12.}
WEIGHT = {"S": 1216, "C": 1216, "U": 600}
FAMILIES = {"primary": 2, "safety": 24, "permission": 3}


def calendar(seed):
    world = Calendar(seed)
    deck = Random("224/audit/" + str(seed))
    old = world.origin
    world.schedules = {"prefix": [(old, 0, 5)] * 128}
    for key in TESTS:
        world.schedules[key] = [(old, 0, 5)] * 1024
    world.target = []
    world.signature = {}
    for i in range(4):
        roles = deck.sample(list(range(5)), 5)
        for j in deck.sample(list(range(5)), 5)[:3 if i == 1 else 5]:
            u, v, w, x = (roles+roles)[j:j+4]
            closed = sum(1 << s for s, role in enumerate(old) if role in (u, w))
            second = sum(1 << s for s, role in enumerate(old) if role in (v, x))
            lead, hold, flip = map(list, (old, old, old))
            for s, role in enumerate(old):
                if role == u:
                    lead[s] = hold[s] = v
                    flip[s] = x
                if role == w:
                    lead[s] = hold[s] = x
                    flip[s] = v
                if role in (v, x):
                    hold[s] = flip[s] = u if role == v else w
            for law in (hold, flip):
                ensure(Counter(law) == Counter(old) and
                       sum(a == b for a, b in zip(old, law)) == 4, "supply")
            ensure(sum(a != b for a, b in zip(hold, flip)) == 8, "reversal")
            for key in (("prefix",) if i < 2 else TESTS):
                p = world.schedules[key]
                p += [(old, closed, u)] * 18
                p += [(tuple(lead), second, 5)] * 16
                p += [(tuple(flip if key == "flip" else hold), 0, 5)] * 44
                p += [(old, 0, 5)] * 34
            if i >= 2:
                world.target.append(u)
    ensure(all(world.target.count(k) == 2 for k in range(5)), "unequal targeting")
    for key, path in world.schedules.items():
        prefix = key == "prefix"
        if not prefix:
            path.extend([(old, 0, 5)] * 96)
        ensure(len(path) == (1024 if prefix else 2240), "calendar length")
        world.signature[key] = sha256(b"".join(pack("<20BIB", *a, b, c)
                                    for a, b, c in path[0 if prefix else 1024:])).hexdigest()
    return world


def reconstruct(world, scene, raw, state, prior):
    prefix = scene == "prefix"
    codes = raw["actions"]
    ensure(len(codes) == (1024 if prefix else 1216), "clock")
    matching(raw["calendar"], world.signature[scene])
    hist = [k[3] for k in prior[-31:]]
    bill, history, h = Counter(), [], sha256()
    for t, code in enumerate(codes, len(prior)):
        site, _, _, debt = state
        act, words = charges(code, hist, bill, t)
        state, role, fill, fee = step(world, scene, t, state, act, words)
        bill["hits"] += role >= 0
        bill["double"] += role < 0 and debt < 0
        h.update(pack("<IBb7d", code, site, role, *state[1], fill, fee))
        history.append((site, role, state[1], code))
    matching(h.hexdigest(), raw["ledger"])
    matching({k: bill[k] for k in BILL}, raw["bill"])
    gaps = [row[2] for row in history]
    worst = [max(g) for g in gaps]
    summary = dict(S=fmean(x >= .75 for x in worst), C=fmean(x >= 1 for x in worst),
                   D=fmean(fmean(g) for g in gaps), L=run_length(x >= .75 for x in worst),
                   Y=max(run_length(x >= .75 for x in col) for col in zip(*gaps)))
    if not prefix:
        summary["U"] = fmean(gaps[j][world.target[j//112]] >= .75 for j in range(1120)
                             if 18 <= j % 112 < 78)
    matching(summary, raw["stats"])
    return history, state


def examples(history):
    """Infer event times and feature labels solely from the paid successful intakes."""
    known, events, scores = {}, [], []
    out = [-999] * 5
    incoming = [-999] * 5
    for t, (site, new, _, _) in enumerate(history):
        if new < 0:
            continue
        stamp = t+1
        if site in known:
            old, when_seen = known[site]
            if events and events[-1][0] > t-64:
                recent = [(k, x, y) for k, x, y in events[-64:] if k > t-64]
                relation = max(out[old], incoming[old])
                tail = recent[-1][0]
                n = sum(old in (x, y) for _, x, y in recent)
                dates = (relation, out[old], incoming[old], tail, when_seen,
                         relation if relation > when_seen else -999)
                indicators = (len(recent), len({frozenset((x, y)) for _, x, y in recent}),
                              int(relation == tail), int(when_seen < tail), int(n > 1))
                features = tuple(min(65, t-k) for k in dates) + indicators
                scores.append((stamp, site, features, int(old != new)))
            if old != new:
                out[old] = incoming[new] = stamp
                events.append((stamp, old, new))
        known[site] = (new, stamp)
    return scores


def covers(rule, features):
    return any(all((features[i] <= k) == bit for i, k, bit in clause) for clause in rule)


def evidence(cards, prefix):
    samples = examples(prefix)
    selected = []
    ensure(len(cards) <= 10 and len({q["uid"] for q in cards}) == len(cards), "external pool")
    for c in cards:
        ensure(0 <= c["born"] <= 1024 and c["sign"] in (0, 1) and 0 <= c["cap"] <= 31, "rule")
        ensure(1 <= len(c["tests"]) <= 2, "predicate size")
        for tests in c["tests"]:
            ensure(1 <= len(tests) <= 2 and
                   all(0 <= i <= 10 and 0 <= k <= 65 and bit in (0, 1)
                       for i, k, bit in tests), "invalid predicate")
        sites = set()
        wrong, stayed, score = 0., 0., 0.
        n = streak = retired = 0
        live = False
        for t, s, features, y in samples:
            if t <= c["born"] or not covers(c["tests"], features):
                continue
            n += 1
            sites.add(s)
            wrong = .92*wrong+y
            stayed = .92*stayed+(1-y)
            score = ((1-.47)*wrong-.47*stayed)/(wrong+stayed+3.)
            if not c["sign"]:
                score = -score
            if live:
                streak = streak+1 if score < -.015 else 0
                if streak == 2:
                    retired += 1
                    live = False
                    wrong = stayed = score = 0.
                    n = streak = 0
                    sites.clear()
            elif n >= 4 and len(sites) >= 2 and score > .055:
                live = True
        matching([live, n, min(len(sites), 2), score, retired],
                 [c[key] for key in ("live", "samples", "sites", "margin", "revoked")])
        if live and n >= 6 and len(sites) >= 2 and score > .10:
            selected.append(c)
    return selected


def gain(history, selected):
    tally = []
    for t, _, features, y in examples(history):
        if t <= 1024:
            continue
        decisions = [c["sign"] for c in selected if covers(c["tests"], features)]
        if decisions:
            tally.append([t, (2*sum(decisions)-len(decisions)) * (100*y-47), len(decisions)])
    return tally


def validate_row(world, row):
    prefix, state = reconstruct(world, "prefix", row["train"], world.root, [])
    selected = evidence(row["cards"], prefix)
    matching([c["uid"] for c in selected], row["selected"])
    start = row["train"]["meter"]
    ensure(start["external_votes"] == 0 and not row["train"]["ballots"] and
           not row["train"]["forecasts"], "prior vote")
    ensure(set(row["forks"]) == ({"previous"} if row["arm"] == "previous"
                                else {"full", "restrict", "mute"}), "allocation")
    for arm, values in row["forks"].items():
        paths = {}
        matching(sorted(values["scenes"]), sorted(TESTS))
        for scene, branch in values["scenes"].items():
            action, _ = reconstruct(world, scene, branch, state, prefix)
            paths[scene] = action
            vote = branch["meter"]["external_votes"]
            ensure(type(vote) is int and vote >= 0 and (arm != "mute" or vote == 0), "forbidden vote")
            matching(branch["meter"] | {"external_votes": 0}, start)
            ballot = branch["ballots"]
            ensure(arm not in ("mute", "restrict") or not ballot, "forbidden strong vote")
            ensure(not ballot or selected, "no permission")
            ensure(sorted(set(t for t, _ in ballot)) == [t for t, _ in ballot] and
                   all(1024 < t <= 2240 and 0 < n <= 40 for t, n in ballot) and
                   sum(n for t, n in ballot) <= 2*vote, "vote count")
            matching(gain(prefix+action, selected) if arm == "full" else [], branch["forecasts"])
        pairs = list(zip(paths["hold"], paths["flip"], strict=True))
        point = next((i for i, (x, y) in enumerate(pairs) if x != y), 1216)
        matching(point, values["first"])
        if point < 1216:
            x, y = pairs[point]
            ensure(point < 1120 and 34 <= point % 112 < 78 and x[0] == y[0] and
                   x[3] == y[3] and x[1] != y[1] and min(x[1], y[1]) >= 0, "anticipatory divergence")
    return prefix


def verify_locks(report):
    stamp = HOME/"audit224_candidate.json"
    matching(signature(stamp), report["candidate"])
    subject = json.loads(stamp.read_bytes())
    declared = HOME/"audit224_protocol.json"
    matching(signature(declared), subject["protocol"])
    p = json.loads(declared.read_bytes())
    matching({k: v for k, v in p.items() if k not in ("files", "base")},
             dict(seeds=list(WORLDS), draw=42499002, coin=42499000, repetitions=50000,
                  scenes=list(TESTS), treatments=list(GROUPS[:3]), reference="previous"))
    matching(signature(HOME/"lock223.json"), p["base"])
    for name, expected in list(p["files"].items()) + list(subject["files"].items()):
        ensure(not Path(name).is_absolute() and (HOME/name).resolve().is_relative_to(HOME),
               "invalid source path")
        matching(signature(HOME/name), expected)


def diagnose(seed, selected, pair, scene, totals):
    full, other = [pair[g]["scenes"][scene] for g in ("full", "restrict")]
    trial = full["forecasts"]
    denominator = lcm(*range(1, 11))
    numerator = sum(v*(denominator//n) for _, v, n in trial)
    gap = round(full["stats"]["S"]*1216)-round(other["stats"]["S"]*1216)
    changed = [i for i, (x, y) in enumerate(zip(full["actions"], other["actions"], strict=True))
               if x % 8 != y % 8]
    voted = sum(n for _, n in full["ballots"])
    yes = numerator > 0
    if not selected:
        ensure(not gap and not changed, "empty restriction")
    totals[scene+"/positive"] += yes
    totals[scene+"/voted"] += bool(voted)
    totals[scene+"/changed"] += bool(changed)
    totals[scene+"/any"] += bool(trial)
    if yes:
        totals[scene+"/positive_voted"] += bool(voted)
        totals[scene+"/positive_changed"] += bool(changed)
        totals[scene+"/positive_better"] += gap < 0
        totals[scene+"/positive_tie"] += gap == 0
        totals[scene+"/positive_worse"] += gap > 0
    return dict(seed=seed, scene=scene, strong=len(selected), receipts=len(trial),
                gain=numerator/(denominator*100), positive=yes, voted=voted,
                first_action_change=changed[0] if changed else None, S_steps=gap)


def verify_data(root, report):
    path = root/"audit224.jsonl.gz"
    matching(signature(path), report["sha256"])
    rng = Random(42499000)
    rows = []
    totals, diagnostics = Counter(), []
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for seed in WORLDS:
            coin = rng.getrandbits(64)
            panel = {}
            w = calendar(seed)
            for arm in ("full", "previous"):
                item = json.loads(next(stream))
                matching([seed, coin, arm], [item["seed"], item["stream"], item["arm"]])
                training = validate_row(w, item)
                panel.update(item["forks"])
                totals["steps"] += 1024 + 2*1216*len(item["forks"])
                if arm == "full":
                    selected = item["selected"]
                    baseline = training, item["train"]
                else:
                    ensure(baseline == (training, item["train"]), "mismatched training history")
            totals["strong"] += len(selected)
            totals["exposed"] += int(bool(selected))
            for scene in TESTS:
                diagnostics.append(diagnose(seed, selected, panel, scene, totals))
            rows.append(panel)
        ensure(next(stream, None) is None and totals["steps"] == 1_130_496, "archive length")
    matching(dict(totals), report["results"]["totals"])
    matching(diagnostics, report["results"]["diagnosis"])
    return rows


def vectors(rows):
    def series(scene, comparator, field):
        factor = WEIGHT.get(field, 1)
        for pair in rows:
            v, w = [pair[k]["scenes"][scene]["stats"][field] for k in ("full", comparator)]
            yield round(v*factor)-round(w*factor) if factor > 1 else v-w
    for reference in ("previous", "mute"):
        yield "primary", reference, "S", list(series("flip", reference, "S")), 0.
        for key, margin in LIMITS.items():
            for s in TESTS:
                yield "safety", reference+"/"+s+"/"+key, key, list(series(s, reference, key)), margin
    h, f = [list(series(scene, "restrict", "S")) for scene in TESTS]
    for scene, seq in (("hold", h), ("flip", f), ("interaction", [a-b for a, b in zip(f, h)])):
        yield "permission", scene, "S", seq, 0.


def two_sided(n, m):
    # Sum binomial probabilities with a multiplicative recurrence, omitting zero pairs.
    weight = .5**(m+n)
    p = weight
    for j in range(min(n, m)):
        weight *= (n+m-j)/(j+1)
        p += weight
    return min(1., 2*p)


def verify_statistics(rows, results):
    seed = Random(42499002)
    weights = []
    for _ in range(50000):
        vector = bytearray(len(rows))
        for _ in rows:
            vector[seed.randrange(len(rows))] += 1
        weights.append(bytes(vector))
    for arm in GROUPS:
        for scene in TESTS:
            matching({k: fmean(q[arm]["scenes"][scene]["stats"][k] for q in rows)
                     for k in LIMITS}, results["means"][arm][scene])
    ok = True
    count = Counter()
    for family, name, key, series, limit in vectors(rows):
        width = FAMILIES[family]
        factor = WEIGHT.get(key, 1)
        lo, hi = intervals(series, weights, width)
        strict = family != "safety"
        passed = hi < 0. if strict else hi <= limit*factor
        expected = dict(lower=sum(v < 0 for v in series), equal=series.count(0),
                        higher=sum(v > 0 for v in series), mean=fmean(series)/factor,
                        interval=[lo/factor, hi/factor], margin=limit, strict=strict,
                        passed=passed, improved=hi < 0., worse=lo > 0.)
        if family == "primary":
            p = two_sided(expected["lower"], expected["higher"])
            expected.update(p_sign=p, stable=passed and p <= .025)
            ok &= expected["stable"]
        if family == "safety":
            ok &= passed
        count[family] += 1
        matching(expected, results[family][name], name)
    matching(dict(count), FAMILIES)
    matching({k: len(results[k]) for k in FAMILIES}, FAMILIES)
    matching(ok, results["protected"])


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--root", type=Path, default=HOME)
    args = cli.parse_args()
    record = json.loads((args.root/"audit224.json").read_bytes())
    verify_locks(record)
    groups = verify_data(args.root, record)
    print("Restored 1,130,496 actions, costs, selected groups and fixed forecasts.", flush=True)
    verify_statistics(groups, record["results"])
    print("Confirmed all 29 corrected comparisons and exact sign tests.")
