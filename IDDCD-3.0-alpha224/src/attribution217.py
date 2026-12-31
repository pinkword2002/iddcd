"""Matched observations, independent assignment and scoring for Alpha 217.

Only the adapter in replay() is allowed to talk to the scope estimator.
The schedule and hidden target stay in the evaluator. Sequence numbers count
settled opportunities, not navigation actions or individual key presses.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import json
from math import comb, floor, isfinite
from pathlib import Path
from random import Random
from statistics import fmean

HERE = Path(__file__).resolve().parent
SEEDS = tuple(range(2177000, 2177128))
B = 12000
BOOT_SEED = 2177400
SITES = tuple((bool(h), side, n) for h in range(2) for side in range(2) for n in range(1, 6))
SIZES = (1, 10, 19)
DIRECTIONS = ("local", "global")
ARMS = ("same", "repeat", "different")
LABELS = ("local", "global", "clear", "unknown")
KEYS = ("one_other_minus_origin", "four_others_minus_origin",
        "four_others_minus_repeat", "update_minus_stale")
OPPOSITE = {"global": "local", "local": "global"}


def require(ok, *message):
    if not ok:
        raise AssertionError(message)


def layout(seed):
    """The size-m local subset is nested and independent of probe order given A."""
    rng = Random(seed)
    order = list(range(len(SITES)))
    rng.shuffle(order)
    other = order[1:]
    rng.shuffle(other)
    return order, other


def sequence(order, other, arm, size=None, first=None):
    """A short event ends right after the first failure. The slow one flips once."""
    require(arm in ARMS, "arm", arm)
    a, b = order[:2]
    probes = {"same": [a]*4, "repeat": [b]*4, "different": order[1:5]}[arm]
    start = [(s, False) for s in order[:8]] + [(a, True)]
    if first is None:
        require(size is None, "short event has no further hidden label")
        return start + [(s, False) for s in probes]
    require(first in DIRECTIONS and size in SIZES, "assignment", first, size)
    local = {a, *other[:size-1]}
    def responses(venues, cause):
        return [(s, cause == "global" or s in local) for s in venues]
    return (start + responses(probes, first)
            + responses(order[5:9], OPPOSITE[first]) + [(s, False) for s in order[:4]])


def answer(scope, t, origin):
    r = scope.report(t, origin)
    label, p = r["label"], r["p_global"]
    require(label in LABELS and type(p) in (int, float) and isfinite(p) and 0 <= p <= 1,
            "invalid scope report", t, label, p)
    return [label, p]


def replay(factory, stream):
    """Test the read path by giving one twin an extra report on every occasion."""
    one, two = factory(), factory()
    origin = SITES[stream[0][0]]
    rows = []
    for t, (idx, failed) in enumerate(stream, start=1):
        require(type(failed) is bool, "not an observed binary outcome", t)
        for scope in (one, two):
            scope.observe(t, SITES[idx], failed)
        extra = answer(two, t, origin)
        if t >= 9:
            actual = answer(one, t, origin)
            require(extra == actual == answer(two, t, origin), "extra query altered result", t)
            rows.append(actual)
    return rows


def check_trial(record):
    """Every identical public prefix must give the same answer across hidden worlds."""
    order, other = layout(record["seed"])
    require((order, other) == (record["order"], record["other"]), "schedule mismatch")
    known = {}
    def verify(stream, rows):
        require(len(rows) == len(stream)-8, "missing outcomes")
        for t, (label, p) in enumerate(rows, start=9):
            require(label in LABELS and type(p) in (int, float) and 0 <= p <= 1,
                    "invalid record")
            key = tuple(stream[:t])
            require(known.setdefault(key, (label, p)) == (label, p),
                    "different answers without new information", record["seed"], t)
    for arm in ARMS:
        verify(sequence(order, other, arm), record["short"][arm])
    for size in SIZES:
        for arm in ARMS:
            for first in DIRECTIONS:
                stream = sequence(order, other, arm, size, first)
                rows = record["long"][str(size)][arm][first]
                verify(stream, rows)
    return len(known)


def trial(factory, seed):
    order, other = layout(seed)
    short = {arm: replay(factory, sequence(order, other, arm)) for arm in ARMS}
    long = {str(size): {
        arm: {first: replay(factory, sequence(order, other, arm, size, first))
              for first in DIRECTIONS} for arm in ARMS} for size in SIZES}
    result = dict(seed=seed, order=order, other=other, short=short, long=long)
    check_trial(result)
    return result


def loss(row, true_label):
    require(true_label in DIRECTIONS, "scope scores only apply to active events")
    return (row[1] - int(true_label == "global"))**2


def score(data):
    """Do not drop abstentions. The four label rates are mutually exclusive."""
    n = len(data)
    correct = opposite = strong_error = strong = 0
    counts = Counter()
    for (label, p), hidden in data:
        counts[label] += 1
        correct += label == hidden
        opposite += label == OPPOSITE[hidden]
        strong += (p >= .8 or p <= .2)
        strong_error += (p >= .8 if hidden == "local" else p <= .2)
    return dict(n=n, mse=fmean(loss(row, hidden) for row, hidden in data),
                correct=correct, opposite=opposite, clear=counts["clear"],
                unknown=counts["unknown"], strong=strong, strong_error=strong_error,
                mean_global_given_local=fmean(s[1] for s,h in data if h == "local"),
                mean_global_given_global=fmean(s[1] for s,h in data if h == "global"))


def clearance(data):
    counts = Counter(s[0] for s in data)
    return dict(n=len(data), labels={x:counts[x] for x in LABELS},
                attributed=counts["global"]+counts["local"])


def interventions(record):
    """Four prespecified comparisons. Pair within seed, direction and local coverage."""
    effects = defaultdict(list)
    for size in SIZES:
        arms = record["long"][str(size)]
        for first in DIRECTIONS:
            base, repeat, cross = (arms[k][first] for k in ARMS)
            for key, new, old, outcome in (
                    (KEYS[0], cross[1], base[1], first),
                    (KEYS[1], cross[4], base[4], first),
                    (KEYS[2], cross[4], repeat[4], first),
                    (KEYS[3], cross[8], cross[4], OPPOSITE[first])):
                effects[key].append(loss(new, outcome)-loss(old, outcome))
    return {k:fmean(effects[k]) for k in KEYS}


def percentile(v, prob):
    x = (len(v)-1)*prob
    i = floor(x)
    return v[i] + (x-i)*(v[i+1]-v[i])


def adjusted(effects):
    n = len(effects)
    rng = Random(BOOT_SEED)
    columns = {k:[e[k] for e in effects] for k in KEYS}
    boot = {k:[] for k in KEYS}
    for _ in range(B):
        indices = [rng.randrange(n) for _ in range(n)]
        for k, col in columns.items():
            boot[k].append(sum(map(col.__getitem__, indices))/n)
    out = {}
    for k, col in columns.items():
        v = sorted(boot[k])
        alpha = .025/len(KEYS)
        interval = [percentile(v, q) for q in (alpha, 1.-alpha)]
        out[k] = dict(delta=fmean(col), interval=interval, lower=sum(x<0 for x in col),
                      higher=sum(x>0 for x in col), support=interval[1] < 0)
    return out


def alias(size, arm, n, data):
    """Indistinguishable pairs and matched-design lower bound with extra priors."""
    require(size in SIZES and arm in ARMS and 0<=n<=4, "invalid identification case")
    independent_sites = {"same":0,"repeat":min(n,1),"different":n}[arm]
    q = comb(size-1, independent_sites)/comb(19, independent_sites)
    collisions = 0
    for item in data:
        a = sequence(item["order"],item["other"],arm,size,"local")
        b = sequence(item["order"],item["other"],arm,size,"global")
        collisions += a[:9+n] == b[:9+n]
    posterior = 1./(1.+q)
    ideal_realized = .5*((1.-posterior)**2 + collisions/len(data)*posterior**2)
    return dict(distinct=independent_sites, collisions=collisions, pairs=len(data),
                theoretical_overlap=q, posterior_all_failed=posterior,
                expected_min_mse=q/(2.*(1.+q)), realized_prior_mse=ideal_realized)


def describe(data, sizes, arm):
    trials = [(r["long"][str(m)][arm][h], h) for r in data for m in sizes for h in DIRECTIONS]
    active = {}
    for name, j in (("origin",0),("one",1),("four",4),("switched_one",5),("switched_four",8)):
        active[name] = score([(s[j],h if j<=4 else OPPOSITE[h]) for s,h in trials])
    conflict = [(s,OPPOSITE[h]) for s,h in trials if s[4][0]==h]
    first_repair = Counter()
    for s,h in conflict:
        index = next((i for i in range(1,5) if s[4+i][0]==h),None)
        first_repair[str(index) if index is not None else "not_corrected"] += 1
    repair = dict(prior_now_wrong=len(conflict), first_correction=dict(first_repair),
                  first_by_four=sum(v for k,v in first_repair.items() if k!="not_corrected"),
                  still_correct_at_four=sum(s[8][0]==h for s,h in conflict),
                  still_opposite_at_four=sum(s[8][0]==OPPOSITE[h] for s,h in conflict))
    end = {str(j): clearance([s[8+j] for s,_ in trials]) for j in (1,4)}
    return dict(active=active, repair=repair, recovery=end)


def summarize(records):
    require(tuple(row["seed"] for row in records) == SEEDS, "assignment set")
    prefixes = sum(map(check_trial,records))
    tests = adjusted([interventions(r) for r in records])
    by_size = {str(size):{arm:describe(records,[size],arm) for arm in ARMS} for size in SIZES}
    pooled = {arm:describe(records,SIZES,arm) for arm in ARMS}
    bounds = {str(size):{arm:{str(n):alias(size,arm,n,records) for n in (0,1,4)}
                        for arm in ARMS} for size in SIZES}
    short = {arm:{str(j):clearance([r["short"][arm][j] for r in records]) for j in (1,4)}
             for arm in ARMS}
    return dict(seeds=len(SEEDS), long_trajectories=len(SEEDS)*len(SIZES)*len(ARMS)*2,
                short_trajectories=len(SEEDS)*len(ARMS),
                observations_per_read_twin=len(SEEDS)*(len(SIZES)*len(ARMS)*2*21+len(ARMS)*13),
                distinct_scored_prefixes_within_seed=prefixes, tests=tests, draws=B,
                supports=sum(t["support"] for t in tests.values()), pooled=pooled,
                by_size=by_size, bounds=bounds, short=short)


def run():
    from scope217 import Scope217
    rows = [trial(Scope217, s) for s in SEEDS]
    return dict(records=rows, summary=summarize(rows))


if __name__ == "__main__":
    p = ArgumentParser(description="Equal-opportunity controlled observations for scope attribution")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--stdout",action="store_true")
    args = p.parse_args()
    result = run()
    raw = json.dumps(result,sort_keys=True,allow_nan=False,separators=(",",":"))
    if args.stdout:
        print(raw)
    else:
        args.out.mkdir(exist_ok=True,parents=True)
        (args.out/"attribution217.json").write_text(raw+"\n")
        print(json.dumps(result["summary"]["tests"],sort_keys=True))
