"""Independent paired analysis of the Alpha 226 main archive, CPython 3.12+.

Only the standard library is used. Regenerate each need trajectory from its
seed and command log. Combine scenes within worlds before any resampling.
Check stats226.json only after forming the independent estimates and decisions.
"""
from argparse import ArgumentParser
from base64 import b64decode
from fractions import Fraction
import gzip
from hashlib import file_digest
from itertools import permutations
import json
from math import fsum, isclose, isfinite
from pathlib import Path
from random import Random
from struct import Struct


HOME = Path(__file__).resolve().parent
LOCK = "8a30909bcb422a939f6b8864aebb81609c2f96fbf129a18c492263d4aecdf61d"
CUT, REPEATS = 1024, 50_000
FULL, OLD = "adaptive226", "adaptive225"
MAIN = (OLD, "adaptive224", "native226", "timer", "anchor", "local", "plain")
ABLATE = ("noopen226", "mute226", "unrated226", "prior226", "nocue226",
          "nonempty226", "ungraded226", "sham226")
LONG = (OLD, "timer", "anchor", "noopen226", "mute226", "prior226")
CASES = ("pair", "cycle", "split", "relay")
GUARDS = ("stable", "single12", "wide48", "pulses")
# First world, world count, total steps, scenes, controllers, prefix copies.
GROUPS = {
    "main": (32620000, 192, 2240, CASES, (FULL, *MAIN, *ABLATE), 5),
    "guard": (32621000, 48, 3600, GUARDS, (FULL, OLD, "timer", "anchor", "noopen226"), 3),
    "long": (32622000, 64, 11200, CASES, (FULL, *LONG), 3)}
DRAWS = dict(main=32629890, guard=32629891, long=32629892)
LIMIT = dict(S=.010, C=.005, D=.005, L=25, Y=12)
SIZE = dict(primary=7, mechanism=8, longterm=6, protection=58)
ACTION = Struct("<HBI")
GROWTH = (.017, .013, .014, .012, .011)
COST = (0., .0013, .0013, .0013, .003, .003, .009)


def require(ok, *why):
    if not ok:
        raise ValueError(*why)


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def compare(actual, expected, path="", *, subset=False):
    """Require exact discrete decisions and extrema identities, including ties."""
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and
                (expected.keys() <= actual.keys() if subset else actual.keys() == expected.keys()),
                "field mismatch", path)
        for key, x in expected.items():
            compare(actual[key], x, f"{path}.{key}", subset=subset)
    elif isinstance(expected, (list, tuple)):
        require(isinstance(actual, (list, tuple)) and len(actual) == len(expected), "size", path)
        for i, x in enumerate(expected):
            compare(actual[i], x, f"{path}[{i}]", subset=subset)
    elif type(expected) is float:
        require(type(actual) in (float, int) and isfinite(actual) and
                isclose(actual, expected, abs_tol=2e-13, rel_tol=0), "number", path, actual, expected)
    else:
        require(type(actual) is type(expected) and actual == expected, "value", path, actual, expected)


def counts():
    size = {}
    for name, (_, worlds, steps, cases, arms, prefixes) in GROUPS.items():
        n = worlds if name == "long" else worlds*len(cases)
        size[name] = dict(worlds=worlds, rows=n, arms=len(arms), trajectories=n*len(arms),
                          logical=n*steps*len(arms), executed=n*(prefixes*CUT+(steps-CUT)*len(arms)))
    return size


def protocol(root):
    lock = root/"trials226_lock.json"
    require(digest(lock) == LOCK, "changed protocol")
    design = json.loads(lock.read_bytes())["design"]
    compare(design["groups"], {name: row[:-1] for name, row in GROUPS.items()}, "design")
    compare(design["counts"], counts(), "counts")
    require((design["cut"], design["draw"], design["reps"]) == (CUT, DRAWS["main"], REPEATS),
            "bootstrap or study design")


def assignments():
    tape = Random("226/whole-paired/C")
    for group, (start, n, total, scenes, _, _) in GROUPS.items():
        for k in range(n):
            stream = tape.getrandbits(64)
            for case in ((scenes[k % 4],) if group == "long" else scenes):
                yield [start+k, case, stream, total, group]


def archive(path):
    with gzip.open(path, "rt", encoding="utf-8") as records:
        for spec, line in zip(assignments(), records, strict=True):
            item = json.loads(line)
            compare(item["spec"], spec, "row identity")
            require(item["seal"] == LOCK, "unexpected lock", spec)
            yield spec, item["result"]


# A schedule entry gives the effective service at every site (-1 when blocked)
# and the role receiving extra pressure. No controller, action or teacher input.
def _relation(seed, case, roles):
    neutral = (roles, -1)
    schedule = [neutral]*2240
    order = Random(f"audit221/order/{seed}")
    labels = list(range(5))
    order.shuffle(labels)
    groups = [tuple(labels[(i+j*d) % 5] for j in range(4)) for i in range(5) for d in range(1,5)]
    order.shuffle(groups)
    start = [0]*10 + [1]*10
    Random(f"audit221/relay/{seed}").shuffle(start)
    half = Random(f"audit221/split/{seed}")
    for i, (a,b,c,d) in enumerate(groups):
        cursor = 192+96*i
        closed = tuple(-1 if r in (a,c) else r for r in roles)
        lead = tuple({a:b, c:d, b:-1, d:-1}.get(r, r) for r in roles)
        schedule[cursor:cursor+18] = [(closed, a)]*18
        schedule[cursor+18:cursor+30] = [(lead, -1)]*12
        subset = {s for r in (b,d) for s in half.sample([j for j,v in enumerate(roles) if v==r], 2)}
        for part in (0, 1):
            kind = CASES[part ^ start[i]] if case == "relay" else case
            services = list(lead)
            for j, r in enumerate(roles):
                if r in (b,d):
                    to_a = j in subset if kind == "split" else (r == b) == (kind == "pair")
                    services[j] = a if to_a else c
            pos = cursor+30+16*part
            schedule[pos:pos+16] = [(tuple(services), -1)]*16
    return schedule


def _guard(seed, case, roles, road):
    rng = Random(f"transfer220/calendar/{seed}")
    pairs = list(permutations(range(5), 2))
    rng.shuffle(pairs)
    breaks = [24]*10 + [56]*10
    rng.shuffle(breaks)
    center = Random(f"transfer220/district/{seed}").randrange(20)
    first = {}
    for k in sorted(range(20), key=lambda k: min(k, 20-k)):
        s = road[(center+k) % 20]
        first.setdefault(roles[s], s)
    schedule = [(roles, -1)]*3600
    cursor = 200
    for (a,b), rest in zip(pairs, breaks, strict=True):
        off = tuple(-1 if r in (a,b) else r for r in roles)
        schedule[cursor:cursor+24] = [(off, a)]*24
        swap = tuple(a+b-r if r in (a,b) and (case != "single12" or j == first[r])
                     else r for j,r in enumerate(roles))
        length = {"stable":0, "single12":12, "wide48":48, "pulses":12}[case]
        for pos in range(cursor+24, cursor+120, 24 if case=="pulses" else 96):
            schedule[pos:pos+length] = [(swap, -1)]*length
        cursor += 120+rest
    require(cursor == 3400, "guard calendar")
    return schedule


def environment(seed, case, total):
    roads, rules, shocks = (Random(f"{part}/pristine/{seed}") for part in ("map","rules","signals"))
    road = list(range(20))
    roads.shuffle(road)
    exits = [None]*20
    for i, s in enumerate(road):
        row = [road[(i+1)%20], road[i-1]]
        row.append(roads.choice([v for v in road if v not in row and v != s]))
        roads.shuffle(row)
        exits[s] = row
    root = road[0], tuple(rules.uniform(.11, .40) for _ in range(5))
    pool = list(range(5))*4
    rules.shuffle(pool)
    roles = tuple(pool)
    buttons = [rules.randint(4, 5) for _ in road]
    rules.randrange(3)
    if case in GUARDS:
        phases = _guard(seed, case, roles, road)
    else:
        begin = CASES.index(case)
        phases = [frame for k in range(total//2240)
                  for frame in _relation(seed, CASES[(begin+k) % 4], roles)]
    require(len(phases) == total, "invalid duration")
    clock = []
    drift = GROWTH
    for i, (places, extra) in enumerate(phases):
        if i and i % 127 == 0:
            drift = tuple(rate*rules.uniform(.72, 1.36) for rate in GROWTH)
        values = [shocks.random() for _ in range(21)]
        aid = values[0] < .51 and values[13] < .84 and values[14] < .54
        trend = drift if extra == -1 else tuple(v + .02*(j==extra) for j,v in enumerate(drift))
        clock.append((places, trend, .008*(values[15]<.18), .005*aid, .40+.17*values[16]))
    return root, exits, buttons, clock


def replay(encoded, env, start, length, state):
    """Keep physical state at withdrawal. Reset both run counters there."""
    raw = b64decode(encoded, validate=True)
    require(len(raw) == length*ACTION.size, "record length")
    _, exits, buttons, clock = env
    site, initial = state
    gaps = list(initial)
    severe = cap = longest = any_run = same = 0
    by_need = [0]*5
    total = []
    for index, (packed, flags, _) in enumerate(ACTION.iter_unpack(raw), start):
        cmd, tokens = packed & 7, (packed >> 3) & 511
        places, trend, weather, aid, volume = clock[index]
        role = places[site] if cmd == buttons[site] else -1
        cost = (COST[cmd]+.000012*tokens, weather, 0., 0., aid)
        if role == 4 and not aid:
            volume *= .7
        if 1 <= cmd <= 3:
            site = exits[site][cmd-1]
        for k in range(5):
            x = gaps[k] + trend[k] + cost[k] - (volume if k == role else 0.)
            gaps[k] = 0. if x < 0 else 1. if x > 1 else x
            by_need[k] = by_need[k]+1 if x >= .75 else 0
        top = max(gaps)
        high = top >= .75
        require(flags >> 4 == high + 2*(role >= 0), "outcome flag", index)
        severe += high
        cap += top == 1.
        any_run = any_run+1 if high else 0
        longest = max(longest, any_run)
        same = max(same, max(by_need))
        total.append(sum(gaps))
    return (site, tuple(gaps)), dict(S=severe, C=cap, L=longest, Y=same,
                                     D=sum(total)/(length*5))


def rates(metrics, n):
    return dict(metrics, S=metrics["S"]/n, C=metrics["C"]/n)


def measure(spec, row):
    seed, scene, _, steps, group = spec
    require(row["arms"].keys() == set(GROUPS[group][4]), "wrong controllers", spec)
    env = environment(seed, scene, steps)
    state, _ = replay(row["prefix"], env, 0, CUT, env[0])
    scores, cache = {}, {}
    for name, arm in row["arms"].items():
        tape = arm["actions"]
        if tape not in cache:
            cache[tape] = replay(tape, env, CUT, steps-CUT, state)[1]
        scores[name] = cache[tape]
        expected = rates(scores[name], steps-CUT)
        compare(arm["metrics"], expected, f"{seed}/{scene}/{name}", subset=True)
        # Sign counts for D must use identical at-rest values even if a platform
        # uses a different final summation convention. Check first, then preserve.
        scores[name] = dict(scores[name], D=arm["metrics"]["D"])
    return scores


def observe(records):
    """Store only restored scores, keyed by group, world and scene."""
    matrix = {g:{} for g in GROUPS}
    for spec, row in records:
        seed, case, _, _, group = spec
        block = matrix[group].setdefault(seed, {})
        require(case not in block, "duplicate world/scene", spec)
        block[case] = measure(spec, row)
    for g, (start, n, _, names, _, _) in GROUPS.items():
        require(set(matrix[g]) == set(range(start, start+n)), "world coverage", g)
        for seed, block in matrix[g].items():
            expected = {names[(seed-start) % 4]} if g == "long" else set(names)
            require(block.keys() == expected, "scene coverage", g, seed)
    return matrix


def descriptive(matrix):
    report = {}
    for group, worlds in matrix.items():
        length = GROUPS[group][2]-CUT
        rows = [(scene, data) for cases in worlds.values() for scene, data in cases.items()]
        def means(arm, scene=None):
            values = [rates(scores[arm], length) for s, scores in rows if scene in (None, s)]
            return {m:fsum(v[m] for v in values)/len(values) for m in LIMIT}
        report[group] = {}
        for arm in GROUPS[group][4]:
            base = dict(paths=len(rows), post_steps=len(rows)*length, metrics=means(arm))
            if group != "long":
                base["scenes"] = {s:means(arm, s) for s in GROUPS[group][3]}
            report[group][arm] = base
    return report


def families():
    for family, group, targets in (("primary", "main", MAIN), ("mechanism", "main", ABLATE),
                                   ("longterm", "long", LONG)):
        for opponent in targets:
            yield family, opponent, group, None, opponent, "S"
    for block in ("main", *GUARDS, "long"):
        group, scene = ("guard", block) if block in GUARDS else (block, None)
        for endpoint in ("CDLY" if block == "main" else "SCDLY"):
            for opponent in (OLD, "timer"):
                yield "protection", f"{opponent}.{block}.{endpoint}", group, scene, opponent, endpoint


def paired(worlds, size, scene, opponent, endpoint):
    """One paired column. Keep integer counts for all endpoints except D.

    For D encode the rounded per-world mean difference as an exact dyadic
    rational. Subtract within each scene before averaging to preserve tiny ties.
    """
    seeds = sorted(worlds)
    require(seeds and all(worlds.values()), "empty world")
    width = len(worlds[seeds[0]]) if scene is None else 1
    denom = width * (size if endpoint in ("S", "C") else 1)
    full, ref, diff = [], [], []
    for seed in seeds:
        block = worlds[seed]
        if scene is not None:
            require(scene in block, "absent guard", seed, scene)
            cases = [block[scene]]
        else:
            cases = list(block.values())
        require(len(cases) == width, "unpaired data", seed)
        a = [q[FULL][endpoint] for q in cases]
        b = [q[opponent][endpoint] for q in cases]
        full.append(fsum(a)/denom)
        ref.append(fsum(b)/denom)
        if endpoint == "D":
            diff.append(fsum(x-y for x,y in zip(a,b,strict=True))/width)
        else:
            require(all(type(k) is int for k in a+b), "expected integer observations")
            diff.append(sum(a)-sum(b))
    if endpoint == "D":
        terms = [d.as_integer_ratio() for d in diff]
        denom = max(z for _, z in terms)
        diff = [v*(denom//z) for v,z in terms]
    paired_values = dict(seed=seeds, adaptive226=full, comparator=ref, delta=[d/denom for d in diff])
    return diff, denom, paired_values


def sample_totals(columns, seed, repeats):
    """Draw the same world in every contrast. Pack shifted nonnegative columns
    into disjoint integer fields wide enough for n times each column's range.

    Return the simulated sums by column, not a matrix of simulated individuals.
    Explicit rejection sampling reproduces the registered CPython index stream.
    """
    n = len(columns[0])
    require(n > 0 and repeats > 1 and all(len(c)==n for c in columns), "unequal sample sizes")
    code = [0]*n
    decoding = []
    shift = 0
    for c in columns:
        base = min(c)
        width = (n*(max(c)-base)).bit_length()
        decoding.append((shift, (1<<width)-1, n*base))
        for j, x in enumerate(c):
            code[j] |= (x-base) << shift
        shift += width
    rand = Random(seed).getrandbits
    bits = n.bit_length()
    draws = []
    for _ in range(repeats):
        value = 0
        for _ in range(n):
            i = rand(bits)
            while i >= n:
                i = rand(bits)
            value += code[i]
        draws.append(value)
    for start, mask, offset in decoding:
        yield [offset+((z>>start) & mask) for z in draws]


def percentile_bounds(totals, denominator, count):
    """Two-sided 95%, Bonferroni within a family, inclusive linear interpolation."""
    ordered = sorted(totals)
    width = 40*count
    rank, rest = divmod(len(ordered)-1, width)
    def blend(a,b):
        return Fraction(a*(width-rest) + b*rest, denominator*width)
    return (blend(ordered[rank], ordered[rank+1]),
            blend(ordered[-1-rank], ordered[-2-rank]))


def evaluate(spec, pair, totals):
    family, _, group, _, opponent, metric = spec
    x, scale, by_world = pair
    n = len(x)
    guarded = family == "protection"
    margin = LIMIT[metric] if guarded else 0.
    below, above = percentile_bounds(totals, scale*n, SIZE[family])
    best = min(x)
    worst = max(x)
    step = dict(metric=metric, comparator=opponent, group=group, family=SIZE[family], n=n,
                mean=float(Fraction(sum(x), scale*n)), interval=[float(below), float(above)],
                margin=margin, strict=not guarded, improved=above < 0, worse=below > 0,
                passed=above <= Fraction(str(margin)) if guarded else above < 0,
                lower=sum(v<0 for v in x), equal=x.count(0), higher=sum(v>0 for v in x),
                min=best/scale, max=worst/scale, best_seed=by_world["seed"][x.index(best)],
                worst_seed=by_world["seed"][x.index(worst)])
    if metric == "S":
        step.update(over_point=sum(100*v > scale for v in x),
                    below_point=sum(100*v < -scale for v in x))
    return step


def decisions(rows):
    success = {family:[k for k,v in tests.items() if v["passed"]]
               for family, tests in rows.items() if family != "protection"}
    failed = [k for k, v in rows["protection"].items() if not v["passed"]]
    targets = {OLD, "timer", "anchor"}
    return dict(all_main=len(success["primary"]) == SIZE["primary"],
                guard_passed=SIZE["protection"]-len(failed), unresolved=failed, passed=success,
                promotion_discussion=not failed and targets <= set(success["primary"]) and
                targets <= set(success["longterm"]))


def analyze(matrix, repeats=REPEATS, draws=DRAWS):
    tests = list(families())
    values = {f:{} for f in SIZE}
    rows = {f:{} for f in SIZE}
    for group, cohort in matrix.items():
        selected = [s for s in tests if s[2] == group]
        pairs = [paired(cohort, GROUPS[group][2]-CUT, scene, opponent, key)
                 for _, _, _, scene, opponent, key in selected]
        batches = sample_totals([x[0] for x in pairs], draws[group], repeats)
        for spec, pair, batch in zip(selected, pairs, batches, strict=True):
            family, name = spec[:2]
            values[family][name] = pair[2]
            rows[family][name] = evaluate(spec, pair, batch)
    require({k:len(x) for k,x in rows.items()} == SIZE, "wrong number of contrasts")
    return dict(estimates=descriptive(matrix), comparisons=rows, decision=decisions(rows),
                paired=values)


def verify(report, expected):
    for key in ("lock", "archive", "size", "comparisons", "decision"):
        compare(expected[key], report[key], key)
    compare(expected["estimates"], report["estimates"], "estimates", subset=True)


def run(root, write=False):
    protocol(root)
    path = root/"trials226.jsonl.gz"
    matrix = observe(archive(path))
    report = analyze(matrix)
    report.update(lock=LOCK, archive=digest(path), size=counts())
    original = root/"stats226.json"
    verify(report, json.loads(original.read_bytes()))
    report.update(statistics=digest(original), direction=FULL+" - comparator",
                  bootstrap_replicates=REPEATS, draws=DRAWS)
    if write:
        payload = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",",":"),
                             allow_nan=False) + "\n"
        (root/"cross226.json").write_text(payload, encoding="utf-8")
    return report


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HOME)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    output = run(args.root, args.write)
    print("Matched", sum(SIZE.values()), "registered contrasts", SIZE)
    print(json.dumps(output["decision"], sort_keys=True))
