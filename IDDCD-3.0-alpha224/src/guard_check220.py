#!/usr/bin/env python3
"""Independent, read-only audit of the two Alpha 220 warning studies.

Only Python's standard library is used. Rebuild each trajectory from its
recorded packets, not by running any decision policy. Statistics use integer
resampled totals and rational percentile interpolation. No extra simulations.

python3 -B guard_check220.py [--study confirm|warning|both] [--out DIR] [--details]
"""
from argparse import ArgumentParser
from collections import Counter, deque
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from random import Random
from struct import Struct

HERE = Path(__file__).resolve().parent
BASE = "adaptive220"
STEPS, REPS = 1920, 50_000
SITES, NEEDS = range(20), range(5)
DRIFT = (.017, .013, .014, .012, .011)
PACK = Struct("<5d")
UNITS = dict(D=5*STEPS, S=STEPS, Y=1, T=20, U=20*32, N=20*32*4)
SPEC = {
    "confirm": (2207600, 96, 2209525, 2209925, 81,
                "0b2e373474d685668b1170c1183e8706586423c0e408063e171cede750a041f2"),
    "warning": (2207500, 64, 2209524, 2209924, 51,
                "ea01c52406f7acd82a1ab72ad360d61e8d77f34a403dd33cda37a3ed4d62505d"),
}


def check(ok, *why):
    if not ok:
        raise AssertionError(why)


def roads(order, rng):
    result = [None] * 20
    for i, site in enumerate(order):
        links = [order[(i+1) % len(order)], order[i-1]]
        links.append(rng.choice([s for s in order if s != site and s not in links]))
        rng.shuffle(links)
        result[site] = tuple(links)
    return result


def faults(seed):
    rng = Random(f"patch217/{seed}")
    while True:
        a = rng.sample(SITES, rng.randint(4, 14))
        b = rng.sample(SITES, rng.randint(3, 12))
        cycle = [(a, 21, 111), (SITES, 5, 42), (b, 12, 68), ((), 23, 94)]
        rng.shuffle(cycle)
        for sites, low, high in cycle:
            yield from [frozenset(sites)] * rng.randint(low, high)


def clock(seed, patch):
    """Derive the two different background calendars using numeric site ids."""
    theme = "stress" if patch else "pristine"
    net, rule, noise = (Random(f"{tag}/{theme}/{seed}") for tag in ("map", "rules", "signals"))
    sites = list(SITES)
    net.shuffle(sites)
    state = sites[0], tuple(rule.uniform(.11, .40) for _ in NEEDS)
    roles = list(NEEDS) * 4
    rule.shuffle(roles)
    keys = [rule.choice((4, 5)) for _ in SITES]
    partner = rule.randint(1, 3)
    active = sites[:10] if patch else sites
    graph = roads(active, net)
    rates, blocked, ticks = DRIFT, faults(seed), []
    for i in range(STEPS):
        if i and patch:
            if i == 143:
                active, graph = sites, roads(sites, net)
            elif i % 137 == 0:
                for s in net.sample(active, 8):
                    x, y = net.sample(range(3), 2)
                    routes = list(graph[s])
                    routes[x], routes[y] = routes[y], routes[x]
                    graph[s] = tuple(routes)
            if i % 77 == 0:
                for s in rule.sample(SITES, 3):
                    keys[s] = 9 - keys[s]
                    if rule.random() < (.14 if i//702 % 2 else .86):
                        other = 5 * ((s//5) ^ partner) + s%5
                        keys[other] = 9 - keys[other]
            if i % 359 == 0:
                pool = rule.sample(SITES, 10)
                values = [roles[s] for s in pool]
                for s, value in zip(pool[1:] + pool[:1], values):
                    roles[s] = value
        if i and i % 127 == 0:
            rates = tuple(x * rule.uniform(.72, 1.8 if patch else 1.36) for x in DRIFT)
        z = [noise.random() for _ in range(21)]
        helping = z[0] < .51 and z[13] < .84 and z[14] < .54
        ticks.append((tuple(graph), tuple(keys), tuple(roles), next(blocked) if patch else (),
                      rates, z[15] < .18, helping, .40+.17*z[16], z[17] < (.136 if patch else .044)))
    return state, ticks


def schedules(seed, confirm):
    state, original = clock(seed, False)
    roles = original[0][2]
    groups = [[s for s in SITES if roles[s] == j] for j in NEEDS]
    check(all(len(x) == 4 for x in groups), "unbalanced roles")
    pairs = [(u, v) for u in NEEDS for v in NEEDS if u != v]
    Random(f"IDDCD/independent220/{seed}").shuffle(pairs)
    cases = ["stable", "isolated", "exchange", "cycle"] + (["mixed"] if confirm else [])
    tables = {name: original.copy() for name in cases}
    if confirm:
        rng = Random(f"confirm220/{seed}")
        widths = list(NEEDS)*4
        rng.shuffle(widths)
    for phase, (u, v) in enumerate(pairs):
        start = 192 + 80*phase
        down = frozenset(groups[u] + groups[v])
        for t in range(start, start+24):
            tick = original[t]
            boosted = list(tick[4])
            boosted[u] += .02
            for table in tables.values():
                table[t] = (*tick[:3], down, tuple(boosted), *tick[5:])
        r = Random(f"warning220/{seed}/{phase}")
        w = r.choice([n for n in NEEDS if n != u and n != v])
        single = {r.choice(groups[u]): v, r.choice(groups[v]): u}
        revised = {"isolated": single,
                   "exchange": {s: u+v-roles[s] for s in down},
                   "cycle": {s: dest for a, dest in ((u,v), (v,w), (w,u)) for s in groups[a]}}
        expected = {"isolated": 2, "exchange": 8, "cycle": 12}
        if confirm:
            expected["mixed"] = 2*widths[phase]
            revised["mixed"] = {s: dest for a, dest in ((u,v), (v,u))
                                for s in rng.sample(groups[a], widths[phase])}
        for case, updates in revised.items():
            moved = tuple(updates.get(s, roles[s]) for s in SITES)
            check(len(updates) == expected[case] and sorted(moved) == sorted(roles), "rotation")
            for t in range(start+24, start+56):
                tick = original[t]
                tables[case][t] = (*tick[:2], moved, *tick[3:])
    for case in cases:
        yield case, state, tables[case], pairs
    yield "patch", *clock(seed, True), None


class Visibility:
    """Construct active sets once per trigger and erase each site at its next receipt."""
    def __init__(self, arm):
        self.arm = arm
        self.role = [-1]*20
        self.before = [-1]*20
        self.last = [-100]*20
        self.expires = [-1]*5
        self.bits = [0]*5
        self.changed = self.confirmed = self.masked = self.entries = 0

    def verify(self, i, logged):
        expected = 0
        for j in NEEDS:
            if self.expires[j] >= i:
                expected |= self.bits[j]
        check(type(logged) is int and logged == expected, "mask", self.arm, i, logged, expected)
        self.masked += bool(expected)
        self.entries += expected.bit_count()

    def success(self, i, s, new):
        old = self.role[s]
        self.before[s], self.role[s], self.last[s] = old, new, i
        if old < 0:
            return
        self.bits[old] &= ~(1 << s)
        if old == new:
            return
        self.changed += 1
        if self.arm == BASE:
            return
        cut = i
        if self.arm == "confirm":
            cut = max((self.last[k] for k in SITES if k != s and self.before[k] == old
                       and self.role[k] == new), default=-100)
            if i-cut > 12:
                return
            self.confirmed += 1
        for j in (NEEDS if self.arm == "global" else (old, new)):
            self.expires[j] = i+12
            self.bits[j] = sum(1 << k for k in SITES if self.role[k] == j and self.last[k] < cut)


def replay(record, arm, state, ticks, pairs, confirm):
    """Return raw numerators. D and N are summed over coordinates, not per-tick averages."""
    actions, masks = record["actions"], record["masks"]
    check(len(actions) == len(masks) == STEPS, "truncated path")
    view = Visibility(arm)
    site, initial = state
    gaps = list(initial)
    cool = [0]*20
    last_low = [-1]*5
    required = high = longest = 0
    fees, reads, checks = (deque([-32]*n, maxlen=n) for n in (2,10,4))
    digest = sha256()
    last_offer, missed = -6, False
    original = ticks[0][2]
    first_change = STEPS
    values, urgent, rest, lag = [], [], [], [32]*20
    for i, (packed, mask, tick) in enumerate(zip(actions, masks, ticks, strict=True)):
        view.verify(i, mask)
        graph, keys, roles, blocked, growth, weather, helping, amount, wrong = tick
        check(type(packed) is int and packed >= 0, "packet", i)
        grant, code = divmod(packed, 4096)
        tokens, cmd = divmod(code, 8)
        check(grant <= 4 and tokens <= 256 and cmd <= 6 and abs(required) in (0,cmd),
              "illegal command", i)
        if grant in (2,4):
            check(missed and i-last_offer >= 6 and (grant != 4 or cmd in (1,2,3)),
                  "cross-check offer", i)
            last_offer = i
        for queue, charged in ((fees,cmd == 6), (reads,grant == 3), (checks,grant == 4)):
            if charged:
                check(i-queue[0] >= 32, "budget exceeded", i)
                queue.append(i)
        check(cmd < 4 or i >= cool[site], "closed station", i)
        move = cmd in (1,2,3)
        press = cmd in (4,5)
        hit = press and keys[site] == cmd and site not in blocked
        missed = press and not hit and required < 0
        required = 0
        delivered = -1
        if hit:
            delivered = roles[site]
            if delivered == 4 and not helping:
                amount *= .70
            if delivered != original[site]:
                first_change = min(first_change, i+1)
            view.success(i, site, delivered)
            cool[site] = i+9
        elif press and not missed:
            required = -(9-cmd)
        elif cmd == 6:
            required = 9-keys[site] if wrong else keys[site]
        if move:
            site = graph[site][cmd-1]
        effort = (.0013 if move else .003 if press else .009 if cmd == 6 else 0.) + .000012*tokens
        expense = effort, .008*weather, 0., 0., .005*helping
        for j in NEEDS:
            current = gaps[j] + growth[j] + expense[j]
            if delivered == j:
                current -= amount
            gaps[j] = min(1., max(0., current))
            if gaps[j] < .75:
                last_low[j] = i
        streak = i - min(last_low)
        longest = max(longest, streak)
        high += int(streak > 0)
        values.extend(gaps)
        digest.update(PACK.pack(*gaps))
        if pairs and 192 <= i < 1792:
            block, offset = divmod(i-192, 80)
            if 24 <= offset < 56:
                u = pairs[block][0]
                urgent.append(gaps[u])
                rest.extend(gaps[:u] + gaps[u+1:])
                if delivered == u and lag[block] == 32:
                    lag[block] = offset-24
    check(digest.hexdigest() == record["sha256"], "physical checksum", arm)
    result = dict(D=fsum(values), S=high, masked_ticks=view.masked)
    if confirm:
        result.update(Y=longest, changes=view.changed, confirmed=view.confirmed, entries=view.entries)
    else:
        result.update(surprises=view.changed, masked_roles=view.entries)
    if pairs:
        check(len(urgent) == 640 and len(rest) == 2560, "reopening windows")
        result.update(U=fsum(urgent), N=fsum(rest), T=sum(lag))
    return result, first_change


def subject(row, seed, stream, confirm):
    check((row["seed"], row["stream"]) == (seed, stream), "seed order", seed)
    arms = (BASE, "local", "confirm" if confirm else "global")
    groups = row["cases"]
    scores = {}
    for case, state, ticks, pairs in schedules(seed, confirm):
        table = scores[case] = {}
        group = groups[case]
        check(set(group) == set(arms), "missing arm", seed, case)
        for arm in arms:
            rec = group[arm]
            stats, first = replay(rec, arm, state, ticks, pairs, confirm)
            table[arm] = stats
            # Stronger than equality until a trigger. An alert with no affected
            # entries should have no effect either.
            visible = next((i for i, bits in enumerate(rec["masks"]) if bits), STEPS)
            check(rec["actions"][:visible] == group[BASE]["actions"][:visible],
                  "different before any active mask", seed, case, arm)
            if case == "stable":
                check(rec == group[BASE] and not stats["masked_ticks"]
                      and not stats.get("changes", stats.get("surprises")), "stable", seed, arm)
            if pairs:
                check(rec["actions"][:first] == groups["stable"][BASE]["actions"][:first],
                      "different before first changed service", seed, case, arm)
    check(groups.keys() == scores.keys(), "scenario set")
    return scores


def interval(left, right, divisor, draws, tests):
    """Lift paired numerators to their common power-of-two denominator.

    Each resample sum is an integer. Interpolate the two symmetric order
    statistics at exact tail probability 1/(40 * tests) using rational weights.
    """
    ratios = [x.as_integer_ratio() for x in left + right]
    scale = max(den for _, den in ratios)
    scaled = [num*(scale//den) for num, den in ratios]
    n = len(left)
    delta = [a-b for a,b in zip(scaled[:n], scaled[n:], strict=True)]
    sums = sorted(sum(map(delta.__getitem__, pick)) for pick in draws)
    size = 40*tests
    k, extra = divmod(len(sums)-1, size)
    den = n*scale*divisor
    def between(a, b):
        return Fraction((size-extra)*a + extra*b, size*den)
    lo = between(sums[k], sums[k+1])
    hi = between(sums[-k-1], sums[-k-2])
    signs = (sum(x < 0 for x in delta), delta.count(0), sum(x > 0 for x in delta))
    return Fraction(sum(delta), den), lo, hi, signs


def rules(upper, confirm):
    """Study acceptance margins differ from strict superiority of each contrast."""
    gates, failures = {}, []
    for case, hi in upper.items():
        limits = ({"D": 0, "S": 0, "U": 0, "T": 0, "N": Fraction(1,100)}
                  if case == "exchange" else {"D": Fraction(1,200), "S": Fraction(1,100)})
        if confirm:
            limits["Y"] = 12
        failed = [case+"."+field for field, cap in limits.items()
                  if hi[field] > cap or cap == hi[field] == 0]
        gates[case] = not failed
        failures.extend(failed)
    return gates, failures


def audit(folder, study, details=False):
    confirm = study == "confirm"
    start, n, auth, boot, count, plan = SPEC[study]
    a, b = ("confirm", "local") if confirm else ("local", "global")
    pairs = ((a, BASE), (a,b), (b,BASE))
    tag = study+"220"
    raw = folder/(tag+".jsonl.gz")
    report = json.loads((folder/(tag+".json")).read_bytes())
    check(sha256(raw.read_bytes()).hexdigest() == report["archive"], "archive fingerprint")
    check(sha256((HERE/(study+"_plan220.md")).read_bytes()).hexdigest() == plan and
          (not confirm or report["plan"] == plan), "protocol fingerprint")
    steps = n * (6 if confirm else 5) * 3 * STEPS
    check((report["seeds"],report["family"],report["actions"],report["reps"]) ==
          (n,count,steps,REPS), "design")
    rng = Random(auth)
    subjects = []
    with gzip.open(raw, "rt", encoding="utf-8") as source:
        for seed, line in zip(range(start,start+n),source,strict=True):
            subjects.append(subject(json.loads(line), seed, rng.getrandbits(64), confirm))
    print(tag, n, "subjects", steps, "actions. Physics, masks, prefixes and budgets matched.",
          flush=True)
    rng = Random(boot)
    draws = [bytes(rng.randint(1,n)-1 for _ in range(n)) for _ in range(REPS)]
    means, tests = report["means"], report["comparisons"]
    check(means.keys() == subjects[0].keys() and set(tests) == set(means)-{"stable"}, "scenes")
    errors, upper, counts = [], {}, Counter()
    def compare(x, y, *where):
        difference = abs(float(x)-y)
        check(difference <= 2e-12, "numeric discrepancy", where, x, y)
        errors.append((difference, where, float(x), y))
    for case, group in subjects[0].items():
        check(group.keys() == means[case].keys(), "mean arms", case)
        for arm, fields in group.items():
            target = means[case][arm]
            check(fields.keys() == target.keys(), "mean fields", case, arm)
            for f in fields:
                value = fsum(r[case][arm][f] for r in subjects)/(n*UNITS.get(f,1))
                compare(value, target[f], case, arm, f)
        if case == "stable":
            continue
        upper[case] = {}
        metrics = "DS" + ("Y" if confirm else "") + ("UNT" if case != "patch" else "")
        check(set(tests[case]) == {u+"_minus_"+v for u, v in pairs}, "pair list")
        for x, y in pairs:
            name = x+"_minus_"+y
            saved = tests[case][name]
            check(set(saved) == set(metrics), "metrics", case, name)
            for f in metrics:
                left, right = ([r[case][arm][f] for r in subjects] for arm in (x,y))
                mean, lo, hi, signs = interval(left, right, UNITS[f], draws, count)
                item = saved[f]
                for key, estimate, given in zip(("mean","low","high"), (mean,lo,hi),
                                                (item["mean"],*item["interval"]), strict=True):
                    compare(estimate, given, case, name, f, key)
                check(signs == tuple(item[k] for k in ("lower","equal","higher")),
                      "signs", case, name, f, signs)
                check(item["strict"] is True and item["margin"] == 0 and
                      item["improved"] == item["passed"] == (hi < 0) and
                      item["worse"] == (lo > 0), "direction", case, name, f)
                counts["lower" if hi < 0 else "higher" if lo > 0 else "unclear"] += 1
                if (x, y) == (a, BASE):
                    upper[case][f] = hi
                if details:
                    print(case, name, f, *(f"{float(z):+.8f}" for z in (mean,lo,hi)), signs)
    gates, failures = rules(upper, confirm)
    check(sum(counts.values()) == count and all(gates.values()) == report["candidate"]
          and (not confirm or gates == report["conditions"]), "study decision", gates)
    size, where, rebuilt, saved = max(errors)
    print(tag, count, "contrasts", dict(counts), "largest absolute difference", size,
          "at", ".".join(where), "reconstructed", rebuilt, "published", saved)
    print(tag, "conditions", gates, "failed bounds", failures, "candidate", all(gates.values()),
          flush=True)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--study", choices=("confirm", "warning", "both"), default="both")
    cli.add_argument("--out", type=Path, default=HERE, help="folder with both data files per study")
    cli.add_argument("--details", action="store_true", help="show contrasts, intervals and signs")
    args = cli.parse_args()
    for name in (("confirm", "warning") if args.study == "both" else (args.study,)):
        audit(args.out, name, args.details)
