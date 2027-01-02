"""Standalone verifier of the Alpha 221 scope audit. No project imports.

--ledger reconstructs every tick, calendar, branch, burden and gate without
the plant or controller. --stats recomputes all paired intervals by frequency
weighting. Python 3.12, standard library. Use both flags for both checks.
"""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
from itertools import groupby
import json
from math import floor, fsum, isfinite, sumprod
from pathlib import Path
from random import Random
from statistics import fmean
from struct import pack

HOME = Path(__file__).resolve().parent
SEEDS = tuple(range(32190000, 32190096))
SCENES = ("pair", "cycle", "split", "relay")
PEOPLE = ("adaptive221", "adaptive220", "local", "mute12")
DAYS = 2240
RATES = (.017, .013, .014, .012, .011)
FLAGS = {4096: 10, 8192: 4}
LIMITS = {"C": .005, "D": .005, "L": 25., "S": .010, "Y": 12.}
BURDEN = {"U": 0., "N": .010, "T": 0.}
ROUTES = ("normal", "familiar", "direct")
N = 100_000
WIDTH = dict(risk=60, window=36, sensitivity=18, probes=16)


def ensure(test, *description):
    if not test:
        raise AssertionError(description)


def close(value, expected, *what):
    ensure(isfinite(value) and isfinite(expected) and abs(value-expected) <= 2e-12,
           *what, value, expected)


def matching(a, b, label=""):
    if isinstance(a, dict):
        ensure(a.keys() == b.keys(), "fields", label)
        for name in a:
            matching(a[name], b[name], f"{label}.{name}")
    elif isinstance(a, (list, tuple)):
        ensure(len(a) == len(b), "length", label)
        for i, (p, q) in enumerate(zip(a, b, strict=True)):
            matching(p, q, f"{label}.{i}")
    elif type(a) is float:
        close(a, b, label)
    else:
        ensure(type(a) is type(b) and a == b, label, a, b)


def signature(file):
    return sha256(file.read_bytes()).hexdigest()


def archive(root):
    data = root/"audit221.jsonl.gz"
    report = json.loads((root/"audit221.json").read_bytes())
    ensure(signature(data) == report["sha256"], "archive digest")
    meta = report["meta"]
    matching([meta[k] for k in ("seeds", "arms", "cases", "steps", "episodes", "reps",
                                "coins", "draw")],
             [list(SEEDS), list(PEOPLE), list(SCENES), DAYS, 20, N, 32199800, 32199802])
    ensure(signature(HOME/"audit_protocol221.json") == meta["frozen"], "protocol changed")
    origin = json.loads((HOME/"audit_protocol221.json").read_bytes())
    files = {**meta["files"], **origin["inputs"], "frozen220.json": origin["base"],
             "warning220.py": origin["local"]}
    ensure(files["audit_plan221.md"] ==
           "099751a57d3093c492c9dc1d12666a2b3d5b8557273f7b1bee04def18a50d663", "wrong plan")
    for name, expected in files.items():
        ensure(Path(name).name == name and signature(HOME/name) == expected, "source", name)
    for f, expect in json.loads((HOME/"frozen220.json").read_bytes())["files"].items():
        ensure(signature(HOME/f) == expect, "base file", f)
    out = report["results"]
    ensure(out["physical"] == 3440640 and out["additional"] == 368640,
           "counts of trials and forks")
    matching({k: len(v) for k, v in out["tables"].items()}, WIDTH)
    matching(out["exact"], {
        "pool": {"tables": 2, "first_U": 1, "same_U": 1, "other_U": 0},
        "split": {"tables": 36, "first_U": 18, "same_U": 6, "other_U": 9}})
    rng = Random(32199800)
    with gzip.open(data, "rt", encoding="utf8") as reader:
        groups = []
        for seed in SEEDS:
            rec = {}
            coin = rng.getrandbits(64)
            for who in PEOPLE:
                for case in SCENES:
                    r = json.loads(next(reader))
                    ensure((r["seed"], r["stream"], r["arm"], r["case"]) ==
                           (seed, coin, who, case), "ordering", seed, who, case)
                    rec[who, case] = r
            groups.append(rec)
        ensure(next(reader, None) is None, "trailing subjects")
    return groups, out


def graph(seed):
    rng = Random("map/pristine/"+str(seed))
    circle = list(range(20))
    rng.shuffle(circle)
    out = [None]*20
    for i, s in enumerate(circle):
        e = [circle[(i+1) % 20], circle[i-1]]
        extra = [k for k in circle if k != s and k not in e]
        e.append(extra[rng.randrange(17)])
        rng.shuffle(e)
        out[s] = tuple(e)
    dist = [[0 if src == dst else 1 if dst in out[src] else 100
             for dst in range(20)] for src in range(20)]
    for via in range(20):
        for src in range(20):
            for dst in range(20):
                dist[src][dst] = min(dist[src][dst], dist[src][via] + dist[via][dst])
    ensure(max(map(max, dist)) <= 10, "broken cycle")
    return circle[0], tuple(out), dist


class Calendar:
    """Integer places, wholly independent road, clock and intervention reconstruction."""
    def __init__(self, seed):
        root, self.graph, self.dist = graph(seed)
        law = Random("rules/pristine/"+str(seed))
        ext = Random("signals/pristine/"+str(seed))
        self.root = root, tuple(law.uniform(.11, .40) for _ in range(5)), (0,)*20, 0
        pool = [k % 5 for k in range(20)]
        law.shuffle(pool)
        self.origin = tuple(pool)
        self.button = [law.randint(4, 5) for _ in range(20)]
        law.randrange(3)
        self.draw = []
        trend = RATES
        for i in range(DAYS):
            if i and i % 127 == 0:
                trend = tuple(r*law.uniform(.72, 1.36) for r in RATES)
            z = [ext.random() for _ in range(21)]
            positive = z[0] < .51 and z[13] < .84 and z[14] < .54
            self.draw.append((trend, z[15] < .18, positive, .40+.17*z[16], z[17] < .044))
        rng = Random(f"audit221/order/{seed}")
        deck = list(range(5))
        rng.shuffle(deck)
        perm = []
        for i in range(5):
            for step in [1, 2, 3, 4]:
                points = [i]
                for _ in range(3):
                    points.append((points[-1]+step) % 5)
                perm.append([deck[x] for x in points])
        rng.shuffle(perm)
        for a in range(4):
            for b in range(a):
                ensure(len({(q[a], q[b]) for q in perm}) == 20, "unbalanced pairs")
        direction = [int(i >= 10) for i in range(20)]
        Random(f"audit221/relay/{seed}").shuffle(direction)
        urn = Random(f"audit221/split/{seed}")
        self.quads, self.reverse = perm, direction
        self.schedules = {k: [(self.origin, 0, 5)]*DAYS for k in SCENES}
        for epoch, (u, v, w, x) in enumerate(perm):
            start = 192 + 96*epoch
            closed = sum(1 << s for s, j in enumerate(pool) if j == u or j == w)
            dark = sum(1 << s for s, j in enumerate(pool) if j == v or j == x)
            ensure(closed & dark == 0 and closed.bit_count() == dark.bit_count() == 8,
                   "coverage")
            first = tuple(v if j == u else x if j == w else j for j in pool)
            same, cross, half = list(first), list(first), list(first)
            for j in [v, x]:
                places = [s for s in range(20) if pool[s] == j]
                picks = urn.sample(places, 2)
                for s in places:
                    same[s], cross[s] = (u, w) if j == v else (w, u)
                    half[s] = u if s in picks else w
            for kind in (same, cross, half):
                ensure(all(kind.count(role) == 4 for role in range(5))
                       and sum(i != j for i, j in zip(kind, pool)) == 16, "unmatched supply")
            choices = (tuple(same), tuple(cross), tuple(half))
            for k, label in enumerate(SCENES):
                seq = self.schedules[label]
                seq[start:start+18] = [(self.origin, closed, u)]*18
                seq[start+18:start+30] = [(first, dark, 5)]*12
                for t in range(32):
                    idx = k if k != 3 else (direction[epoch]+int(t >= 16)) % 2
                    seq[start+30+t] = choices[idx], 0, 5
        self.signature = {}
        for name, seq in self.schedules.items():
            h = sha256()
            for uses, mask, i in seq:
                h.update(pack("<20BIB", *uses, mask, i))
            self.signature[name] = h.hexdigest()


def charges(code, hist, bill, n):
    ensure(type(code) is int and 0 <= code < (5 << 17), "packet", n)
    action = code & 7
    words = (code >> 3) & 511
    read = (code >> 12) & 1
    launched = (code >> 13) & 1
    llm = (code >> 14) & 1
    route = (code >> 15) & 3
    refs = code >> 17
    ensure(route < 3 and action < 7 and words <= 256 and refs <= 4*read
           and (llm or not words) and (route != 1 or not llm)
           and (route != 2 or action != 6), "invalid response", n)
    if launched:
        ensure(1 <= action <= 3 and not any(item & 8192 for item in hist[-5:]),
               "cross-check gap or action", n)
    for item, unit in ((4096, "reads"), (8192, "checks"), (7, "paid")):
        def flag(z):
            return bool(z & item) if item != 7 else z & 7 == 6
        amount = int(flag(code))
        bill[unit] += amount
        if amount:
            peak = amount + sum(map(flag, hist))
            bill["peak_"+unit] = max(bill["peak_"+unit], peak)
            ensure(peak <= FLAGS.get(item, 2), "rolling quota", n, unit)
    bill["calls"] += llm
    bill["tokens"] += words
    bill[ROUTES[route]] += 1
    bill["references"] += refs
    hist.append(code)
    if len(hist) > 31:
        hist.pop(0)
    return action, words


def step(cal, scene, n, state, cmd, tokens):
    site, before, next_open, owed = state
    uses, denied, pressure = cal.schedules[scene][n]
    growth, weather, help_request, base, noisy = cal.draw[n]
    ensure(not owed or abs(owed) == cmd, "broken commitment", n)
    if cmd >= 4:
        ensure(next_open[site] <= n, "station cooling", n)
    role = -1
    fill = 0.
    place = site
    obligation = 0
    if cmd == 6:
        obligation = 9-cal.button[site] if noisy else cal.button[site]
        effort = .009
    elif cmd in (4, 5):
        effort = .003
        if cal.button[site] == cmd and not (denied >> site) & 1:
            role = uses[site]
            fill = base*.70 if role == 4 and not help_request else base
            next_open = next_open[:site] + (n+9,) + next_open[site+1:]
        elif owed >= 0:
            obligation = cmd-9
    elif cmd:
        effort = .0013
        place = cal.graph[site][cmd-1]
    else:
        effort = 0.
    charge = effort + .000012*tokens
    paid = (charge, .008*weather, 0., 0., .005*help_request)
    after = []
    for i, (old, rate, expense) in enumerate(zip(before, growth, paid, strict=True)):
        raw = old + (rate + .02*(pressure == i)) + expense - fill*(i == role)
        after.append(max(0., min(1., raw)))
    return (place, tuple(after), next_open, obligation), role, fill, charge


def replay(cal, name, start, state, previous, codes, digest):
    hist = list(previous[-31:])
    items, states = [], []
    bill = Counter()
    for n, code in enumerate(codes, start):
        states.append(state)
        site = state[0]
        cmd, tokens = charges(code, hist, bill, n)
        state, role, fill, fee = step(cal, name, n, state, cmd, tokens)
        bill["hits"] += role != -1
        bill["double"] += role == -1 and states[-1][-1] < 0
        items.append((site, role, state[1], code))
        digest.update(pack("<IBb7d", code, site, role, *state[1], fill, fee))
    return items, states, bill


def recovery(segment, u):
    target = [x[2][u] for x in segment]
    costs = [x[2][j] for x in segment for j in range(5) if j != u]
    t = next((i for i, row in enumerate(segment) if row[1] == u), len(segment))
    return {"U": fsum(target)/len(target), "N": fsum(costs)/len(costs), "T": t}


def distinguish(left, right, u, w):
    for i, (a, b) in enumerate(zip(left, right, strict=True)):
        if a != b:
            ensure(a[0] == b[0] and a[-1] == b[-1] and {a[1], b[1]} == {u, w},
                   "unexplained first difference", i)
            return i
    return len(left)


def run_length(binary):
    return max((sum(g) for yes, g in groupby(binary) if yes), default=0)


def metrics(rows, episodes):
    columns = list(zip(*(r[2] for r in rows), strict=True))
    high = [[int(v >= .75) for v in col] for col in columns]
    combined = [int(any(x)) for x in zip(*high, strict=True)]
    return dict(S=sum(combined)/DAYS, C=sum(max(r[2]) == 1. for r in rows)/DAYS,
                D=fsum(fsum(col) for col in columns)/(5*DAYS), L=run_length(combined),
                Y=max(run_length(x) for x in high),
                **{k: fmean(t["result"][k] for t in episodes) for k in BURDEN}), list(map(sum, high))


def rebuild(row, cal):
    name, main, more = row["case"], row["actions"], row["branches"]
    ensure(row["calendar"] == cal.signature[name] and len(main) == DAYS
           and len(more) == (960 if name == "pair" else 0), "wrong calendar or length")
    digest = sha256()
    factual, before, bill = replay(cal, name, 0, cal.root, (), main, digest)
    for k in ("reads", "paid", "checks", "calls", "tokens", "double", "hits",
              "peak_reads", "peak_paid", "peak_checks", "references", *ROUTES):
        ensure(bill[k] == row["bill"].get(k, 0), "invalid resource total", k)
    ensure(row["arm"] != "mute12" or not bill["reads"]+bill["checks"], "inactive control")
    windows = []
    for b, (u, v, w, x) in enumerate(cal.quads):
        t = 222 + 96*b
        histories = [set(), set()]
        seen = set()
        # Inspect the first successful contact per site during the common lead-in.
        for place, got, *_ in factual[t-12:t]:
            if got >= 0 and place not in seen:
                seen.add(place)
                old = next((s[1] for s in reversed(factual[:t-12])
                            if s[0] == place and s[1] >= 0), -1)
                if old == cal.origin[place]:
                    if (old, got) == (u, v):
                        histories[0].add(place)
                    elif (old, got) == (w, x):
                        histories[1].add(place)
        segment = factual[t:t+32]
        pair = recovery(segment, u)
        cur = dict(quad=cal.quads[b], reverse=cal.reverse[b], at=t+1, result=pair,
                   pressured_max=before[t][1][u] == max(before[t][1]),
                   evidence=[sorted(z) for z in histories])
        if name == "pair":
            alt, mid, _ = replay(cal, "cycle", t, before[t], main[:t], more[b*48:b*48+32], digest)
            start = t+16
            if cal.reverse[b]:
                prefix = main[:t] + more[b*48:b*48+16]
                level, stable = mid[16], alt[16:]
            else:
                prefix = main[:start]
                level, stable = before[start], segment[16:]
            rev = replay(cal, "relay", start, level, prefix, more[b*48+32:b*48+48], digest)[0]
            j = distinguish(segment, alt, u, w)
            k = distinguish(stable, rev, u, w)
            cycle = recovery(alt, u)
            if j < 32:
                here = segment[j][0]
                old = cal.origin[here]
                ensure(old in (v, x), "wrong fork station")
                goal = (v if old == x else x)
                moves = min(l for p, l in enumerate(cal.dist[here]) if cal.origin[p] == goal)
                extra = min(32-j, 1+moves)/2.
            else:
                here = old = moves = -1
                extra = 0.
            surplus = (pair["T"]+cycle["T"])/2. - (j+extra)
            ensure(surplus >= 0 and min(pair["T"], cycle["T"]) == j, "time lower bound")
            cur.update(probe=dict(cycle=cycle, same=recovery(stable, u), switch=recovery(rev, u),
                                  j=j, k=k, site=here, original=old, distance=moves, extra=extra,
                                  excess=surplus))
        windows.append(cur)
    ensure(digest.hexdigest() == row["ledger"], "physical ledger changed")
    matching(windows, row["windows"], "windows")
    body, by_role = metrics(factual, windows)
    matching(body, row["metrics"])
    ensure(by_role == row["severe"], "per-need totals")
    return factual


def ledger(panels):
    count = 0
    for i, group in enumerate(panels):
        clock = Calendar(SEEDS[i])
        for who in PEOPLE:
            pair, cycle, split, relay = (group[who, c] for c in SCENES)
            raw = [rebuild(r, clock) for r in (pair, cycle, split, relay)]
            ensure(all(a[:222] == raw[0][:222] for a in raw[1:]), "different common history")
            u, v, w, x = clock.quads[0]
            for other in raw[1:]:
                distinguish(raw[0][222:254], other[222:254], u, w)
            ensure(cycle["actions"][222:254] == pair["branches"][:32], "first clone")
            ref = cycle if clock.reverse[0] else pair
            ensure(relay["actions"][222:254] == ref["actions"][222:238]+pair["branches"][32:48],
                   "second clone")
            count += 4*DAYS+960
        if (i+1) % 12 == 0:
            print("audit221: physical replay", i+1, "/", len(panels), flush=True)
    return count


def descriptive(groups, summary):
    maximum = {k: max(r["bill"][k] for group in groups for r in group.values())
               for k in ("peak_reads", "peak_checks", "peak_paid")}
    matching(maximum, summary["peaks"])
    for actor in PEOPLE:
        for scene in SCENES:
            v = summary["means"][scene][actor]
            paths = [g[actor, scene] for g in groups]
            for name in (*LIMITS, *BURDEN):
                close(fmean(r["metrics"][name] for r in paths), v[name], "mean", scene, name)
            all_windows = [w for r in paths for w in r["windows"]]
            matching(v["no_U"], sum(w["result"]["T"] == 32 for w in all_windows))
            matching(v["pressured_max"], sum(w["pressured_max"] for w in all_windows))
            matching(v["severe"], [sum(r["severe"][i] for r in paths)/(len(paths)*DAYS)
                                   for i in range(5)])
            matching(v["bill"], {k: sum(r["bill"].get(k, 0) for r in paths)
                                 for k in ("hits", "paid", "tokens", "reads", "checks", *ROUTES)})
        exposure = summary["twin"][actor]
        joined = [(g[actor, "pair"]["seed"], b+1, w, w["probe"])
                  for g in groups for b, w in enumerate(g[actor, "pair"]["windows"])]
        repeated = [q for q in joined if any(len(s) > 1 for s in q[2]["evidence"])]
        for key, count in dict(total=len(joined), never=sum(p["j"] == 32 for *_, p in joined),
                               v_first=sum(w["quad"][1] == p["original"] for _, _, w, p in joined),
                               two=len(repeated), two_then_v=sum(
                               w["quad"][1] == p["original"] for _, _, w, p in repeated)).items():
            ensure(exposure[key] == count, "frequency", actor, key)
        close(exposure["wait"], fmean((w["result"]["T"]+p["cycle"]["T"])/2.
                                      for _, _, w, p in joined))
        for key, field in (("initial", "j"), ("shortest_extra", "extra"), ("excess", "excess")):
            close(exposure[key], fmean(p[field] for *_, p in joined))
        for sign, key in ((1, "loss"), (-1, "gain")):
            cases = []
            for seed, block, event, twin in repeated:
                one, two = event["result"], twin["cycle"]
                if (two["U"]-one["U"])*sign > .05 and (two["T"]-one["T"])*sign >= 4:
                    cases.append(dict(seed=seed, block=block, positions=event["quad"],
                                      sites=event["evidence"], open=event["at"], j=twin["j"],
                                      destination=twin["site"], pair=one, cycle=two))
            ensure(exposure[key] == len(cases), "counterexample count")
            matching(exposure["first"][key], cases[0] if cases else None)


def vectors(groups):
    for rival in PEOPLE[1:]:
        for endpoint in (*LIMITS, *BURDEN):
            den = {"S": DAYS, "C": DAYS, "T": 20}.get(endpoint)
            by_scene = []
            for scene in SCENES:
                obs = []
                for panel in groups:
                    a, b = (panel[who, scene]["metrics"][endpoint] for who in (PEOPLE[0], rival))
                    obs.append(round((a-b)*den) if den else a-b)
                by_scene.append(obs)
                part = "risk" if endpoint in LIMITS else "window"
                yield part, f"{scene}:{rival}:{endpoint}", [q/(den or 1) for q in obs]
            if endpoint not in ("S", "T"):
                continue
            matrix = list(zip(*by_scene, strict=True))
            interaction = {
                "cycle_pair": [(b-a)/den for a, b, c, d in matrix],
                "split_pool": [(c-(a+b)/2)/den for a, b, c, d in matrix],
                "relay_pool": [(d-(a+b)/2)/den for a, b, c, d in matrix]}
            for label, values in interaction.items():
                yield "sensitivity", f"{label}:{rival}:{endpoint}", values
    for who in PEOPLE:
        for name in ("cycle", "switch"):
            for key in ("U", "T"):
                values = []
                for panel in groups:
                    differences = []
                    for w in panel[who, "pair"]["windows"]:
                        z = w["probe"]
                        base = w["result"] if name == "cycle" else z["same"]
                        differences.append(z[name][key]-base[key])
                    values.append(fsum(differences)/len(differences))
                yield "probes", f"{who}:{name}_{key}", values


def multiplicities(n, reps):
    rng = Random(32199802)
    for _ in range(reps):
        counts = bytearray(n)
        for _ in range(n):
            counts[rng.randrange(n)] += 1
        yield bytes(counts)


def intervals(values, weights, family):
    n = len(values)
    means = sorted(sumprod(values, freq)/n for freq in weights)
    def quantile(level):
        h = (len(means)-1)*level
        k = floor(h)
        return (k+1-h)*means[k] + (h-k)*means[k+1]
    alpha = .025/family
    return quantile(alpha), quantile(1.-alpha)


def estimates(groups, result, bootstrap):
    err = 0.
    totals = {"risk": Counter(), "window": Counter()}
    weights = list(multiplicities(len(groups), N)) if bootstrap else None
    checked = Counter()
    for group, key, data in vectors(groups):
        stat = result["tables"][group][key]
        mu, (a, b) = stat["mean"], stat["interval"]
        close(fmean(data), mu, "mean effect", group, key)
        ensure(isfinite(a) and isfinite(b) and a <= b and (a > 0) == stat["worse"]
               and (b < 0) == stat["improved"], "direction", key)
        matching([stat[k] for k in ("lower", "equal", "higher")],
                 [sum(z < 0 for z in data), data.count(0.), sum(z > 0 for z in data)])
        if group in totals:
            cell, name = key.rsplit(":", 1)
            margin = (LIMITS if group == "risk" else BURDEN)[name]
            test = b <= margin if margin else b < 0
            ensure(stat["margin"] == margin and stat["strict"] == (not margin)
                   and stat["passed"] == test, "gate", key)
            totals[group][cell] += test
        if weights is not None:
            low, high = intervals(data, weights, WIDTH[group])
            err = max(abs(a-low), abs(b-high), err)
            close(a, low, "lower interval bound", key)
            close(b, high, "upper interval bound", key)
        checked[group] += 1
        if sum(checked.values()) % 20 == 0 and bootstrap:
            print("audit221: frequency-weighted contrasts", sum(checked.values()), flush=True)
    matching(dict(checked), WIDTH)
    matching(totals, result["gates"])
    ensure(sum(totals["risk"].values()) == result["passed"], "gate count")
    return err


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=HOME)
    p.add_argument("--ledger", action="store_true")
    p.add_argument("--stats", action="store_true")
    opts = p.parse_args()
    groups, report = archive(opts.out)
    if opts.ledger:
        count = ledger(groups)
        ensure(count == 3809280, "step count")
        print("audit221: exact physical replay", count, flush=True)
    descriptive(groups, report)
    error = estimates(groups, report, opts.stats)
    if opts.stats:
        print("audit221: maximum absolute endpoint deviation", error)
    print("audit221: all 130 contrasts and directional checks passed")


if __name__ == "__main__":
    main()

