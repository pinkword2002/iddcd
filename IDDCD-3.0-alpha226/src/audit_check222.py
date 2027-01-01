"""Second implementation of the withdrawal study. No controller imports.

Reuses only 221's stand-alone integer simulator and percentile utilities.
Rebuilds calendars, trajectories, measured burdens, paired tests and all gates.
"""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
from struct import pack

from audit_check221 import (Calendar, charges, distinguish, ensure, intervals,
                            matching, run_length, signature, step)

HOME = Path(__file__).resolve().parent
WORLD = range(32290000, 32290064)
TESTS = ("whole", "shard", "ring")
TRAINED, KNOCKOUT, NATIVE = "adaptive222", "silent", "native222"
POLICIES = (TRAINED, NATIVE, "adaptive221", "local", "concurrent")
PEOPLE = (*POLICIES, KNOCKOUT)
GUARDS = {"C": .005, "D": .005, "L": 25., "S": .010, "Y": 12.}
ROLL = ("calls", "tokens", "checks", "reads", "paid", "references", "hits", "double",
        "normal", "familiar", "direct")
WIDTH = dict(primary=2, guards=75, probes=5)


def regenerate(seed):
    cal = Calendar(seed)
    rng = Random("222/roles/"+str(seed))
    order = rng.sample(range(5), 5)
    seq = []
    for turn, length in [(1, 5), (4, 3), (None, 5), (None, 5)]:
        if len(seq) == 8:
            hop = (2, 3)[rng.randrange(2)]
        for i in rng.sample(range(5), 5)[:length]:
            nxt = i
            q = []
            for _ in range(4):
                q.append(order[nxt])
                nxt = (nxt+(turn or hop)) % 5
            seq.append(q)
    prior = {frozenset(q[:2]) for q in seq[:8]}
    for part in (seq[8:13], seq[13:]):
        ensure({frozenset(q[:2]) for q in part}.isdisjoint(prior), "familiar edge")
        ensure(all(sorted(x) == list(range(5)) for x in zip(*part)), "unbalanced roles")
    urn = Random("222/places/"+str(seed))
    ranks = [0]*20
    base = cal.origin
    for role in range(5):
        at = [i for i, v in enumerate(base) if v == role]
        for i in urn.sample(at, 2):
            ranks[i] = 1
    neutral = (base, 0, 5)
    cal.schedules = {}
    cal.signature = {}
    for recipe in ("train", *TESTS):
        learn = recipe == "train"
        times = [neutral]*(128 if learn else 1024)
        for j, (u, v, w, x) in enumerate(seq[:8] if learn else seq[8:]):
            shut = sum(2**s for s, k in enumerate(base) if k in (u, w))
            times.extend([(base, shut, u)]*18)
            assignment = list(base)
            for s, k in enumerate(base):
                if learn or recipe == "whole":
                    if k in (u, v):
                        assignment[s] = u+v-k
                elif ranks[s] == int(j < 5):
                    if k == u or k == w:
                        assignment[s] = v if k == u else x
                    if k == v or k == x:
                        assignment[s] = u if (k == v) == (recipe == "shard") else w
            ensure(Counter(assignment) == Counter(base) and
                   sum(a != b for a, b in zip(assignment, base)) == 8, "wrong footprint")
            times.extend([(tuple(assignment), 0, 5)]*46)
            times.extend([neutral]*48)
        if not learn:
            times.extend([neutral]*80)
        cal.schedules[recipe] = times
        serial = b"".join(pack("<20BIB", *r, m, p) for r, m, p in times[0 if learn else 1024:])
        cal.signature[recipe] = sha256(serial).hexdigest()
    cal.pair = (seq[8][0], seq[8][2])
    return cal


def measures(items):
    gaps = [r[2] for r in items]
    high = [int(max(row) >= .75) for row in gaps]
    capped = sum(max(row) == 1. for row in gaps)
    runs = [run_length(int(x >= .75) for x in col) for col in zip(*gaps)]
    return dict(S=fmean(high), C=capped/len(high), L=run_length(high), Y=max(runs),
                D=fsum(x for row in gaps for x in row)/(5*len(gaps)))


def replay(cal, kind, row, state, tail, *, late=False):
    train = kind == "train"
    actions = row["actions"]
    ensure(len(actions) == (560 if late else 1024 if train else 1200), "truncated path")
    begin = 1584 if late else 0 if train else 1024
    if late:
        serial = b"".join(pack("<20BIB", *r, m, p)
                          for r, m, p in cal.schedules[kind][1584:2144])
        matching(sha256(serial).hexdigest(), row["calendar"])
    else:
        matching(cal.signature[kind], row["calendar"])
    bill = Counter()
    history = tail[-31:]
    observations, h = [], sha256()
    for n, code in enumerate(actions, begin):
        if n == 1584 and "withdrawn" in row:
            replay(cal, kind, row["withdrawn"], state, history, late=True)
        station, _, _, owed = state
        action, words = charges(code, history, bill, n)
        state, role, amount, fee = step(cal, kind, n, state, action, words)
        bill["hits"] += role >= 0
        bill["double"] += owed < 0 and role < 0
        observations.append((station, role, state[1], code))
        h.update(pack("<IBb7d", code, station, role, *state[1], amount, fee))
    matching(row["ledger"], h.hexdigest())
    matching({name: bill[name] for name in ROLL}, row["bill"])
    matching(measures(observations), row["metrics"])
    if not train and not late:
        matching(measures(observations[560:1120])["S"], row["late"])
    return state, observations


def check_record(cal, row, counts):
    arm, cp = row["arm"], row["train"]
    start, _ = replay(cal, "train", cp, cal.root, [])
    counts["steps"] += 1024
    original = cp["meter"]
    if arm == TRAINED:
        ensure(not original["external_votes"] and original["teacher_live"] is False, "early vote")
        counts.update({k: original[k] for k in ("teacher_calls", "teacher_labels")})
        counts["taught_worlds"] += original["teacher_labels"] > 0
    elif arm == NATIVE:
        ensure(not any(original.values()), "native source exposure")
    else:
        ensure(original == {}, "control exposure")
    ensure(set(row["paths"]) == ({arm, KNOCKOUT} if arm == TRAINED else {arm}), "wrong paths")
    for who, group in row["paths"].items():
        traces = {}
        ensure(set(group["test"]) == set(TESTS), "missing case")
        for kind, record in group["test"].items():
            _, traces[kind] = replay(cal, kind, record, start, cp["actions"])
            counts["steps"] += 1200
            delayed = who == TRAINED and kind in TESTS[1:]
            ensure(("withdrawn" in record) == delayed == ("retained" in record), "delayed branch")
            now = record["meter"]
            if who == TRAINED:
                ensure(type(now["external_votes"]) is int and now["external_votes"] >= 0, "counter")
                matching({**now, "external_votes": 0}, original)
            else:
                matching(now, original)
        offset = distinguish(traces["shard"][:64], traces["ring"][:64], *cal.pair)
        ensure(18 <= offset <= 64 and offset-18 == group["distinction"], "evidence mismatch")
    if arm == TRAINED:
        for name in TESTS:
            live, knockout = [row["paths"][a]["test"][name] for a in (arm, KNOCKOUT)]
            v = live["meter"]["external_votes"]
            effect = list(map(lambda q: q % 8, live["actions"])) != [
                q % 8 for q in knockout["actions"]]
            counts["votes_"+name] += v
            counts["voters_"+name] += v > 0
            counts["changed_"+name] += effect
            counts["unexplained_"+name] += effect and v == 0
            if name in TESTS[1:]:
                counts["steps"] += 560
                muted = live["withdrawn"]
                mid, after = muted["meter"], live["retained"]
                for meter in (mid, after):
                    matching({**meter, "external_votes": 0}, original)
                ensure(0 <= mid["external_votes"] <= after["external_votes"] <= v, "vote order")
                dv = after["external_votes"]-mid["external_votes"]
                changed = [a % 8 for a in muted["actions"]] != [b % 8 for b in
                                                                 live["actions"][560:1120]]
                counts["delayed_votes_"+name] += dv
                counts["delayed_voters_"+name] += dv > 0
                counts["delayed_changed_"+name] += changed
                counts["delayed_unexplained_"+name] += changed and dv == 0


def ledger(root, report):
    meta = report["meta"]
    data = root/"audit222.jsonl.gz"
    ensure(signature(data) == report["sha256"], "changed data")
    matching({k: meta[k] for k in ("seeds", "cases", "draw", "coin", "resamples", "warm", "post")},
             dict(seeds=list(WORLD), cases=list(TESTS), draw=32299802, coin=32299800,
                  resamples=100000, warm=1024, post=1200))
    lock = HOME/"audit_protocol222.json"
    ensure(signature(lock) == meta["protocol"], "wrong protocol")
    protocol = json.loads(lock.read_bytes())
    frozen = HOME/"frozen221.json"
    ensure(signature(frozen) == protocol["base"] ==
           "b8b2a7613980846b846f80db12c01510efb03c51f4e2c67004ae6f6a0c5b9835", "base")
    for src in (protocol["files"], meta["files"], json.loads(frozen.read_bytes())["files"]):
        for name, sha in src.items():
            ensure(signature(HOME/name) == sha, "changed source", name)
    rng = Random(32299800)
    worlds, counts = [], Counter()
    with gzip.open(data, "rt", encoding="utf8") as reader:
        for seed in WORLD:
            cal, coin = regenerate(seed), rng.getrandbits(64)
            paths, pre = {}, []
            for arm in POLICIES:
                row = json.loads(next(reader))
                matching([row["seed"], row["stream"], row["arm"]], [seed, coin, arm])
                check_record(cal, row, counts)
                pre.append([n % 4096 for n in row["train"]["actions"]])
                paths.update(row["paths"])
            ensure(pre[0] == pre[1] == pre[2], "inconsistent prefix")
            worlds.append(paths)
        ensure(next(reader, None) is None, "extra rows")
    matching(dict(counts), report["results"]["totals"])
    ensure(counts["steps"] == 1781760, "step total")
    return worlds


def check_means(worlds, result):
    for arm in PEOPLE:
        paths = [q[arm] for q in worlds]
        gap = [p["distinction"] for p in paths]
        check = dict(first=fmean(gap), unseen=gap.count(46))
        for case in TESTS:
            run = [p["test"][case] for p in paths]
            check[case] = {k: fmean(r["metrics"][k] for r in run) for k in GUARDS}
            check[case]["late"] = fmean(r["late"] for r in run)
        matching(check, result["means"][arm])


def contrast_vectors(worlds):
    def gap(w, other, scene, key="S"):
        a, b = [w[x]["test"][scene] for x in (TRAINED, other)]
        return a["metrics"][key]-b["metrics"][key]
    for ref in (NATIVE, KNOCKOUT):
        yield "primary", ref, [(gap(w, ref, "shard")+gap(w, ref, "ring"))*.5
                               for w in worlds], 0.
    for ref in PEOPLE[1:]:
        for scene in TESTS:
            for k, limit in GUARDS.items():
                yield "guards", "/".join((ref, scene, k)), [gap(w, ref, scene, k)
                                                             for w in worlds], limit
    for j, y in enumerate(TESTS):
        for x in TESTS[j+1:]:
            yield "probes", x+"-"+y, [gap(w, KNOCKOUT, x)-gap(w, KNOCKOUT, y)
                                        for w in worlds], 0.
    for x in ("ring", "shard"):
        contrast = []
        for w in worlds:
            r = w[TRAINED]["test"][x]
            contrast.append(r["late"]-r["withdrawn"]["metrics"]["S"])
        yield "probes", "late-"+x, contrast, 0.


def check_stats(worlds, result):
    rng = Random(32299802)
    weights = []
    for _ in range(100_000):
        multiplicity = bytearray(64)
        for _ in WORLD:
            multiplicity[rng.randrange(64)] += 1
        weights.append(bytes(multiplicity))
    matching({k: len(result[k]) for k in WIDTH}, WIDTH)
    visited = Counter()
    for kind, name, values, limit in contrast_vectors(worlds):
        item = result[kind][name]
        a, b = intervals(values, weights, WIDTH[kind])
        matching([float(a), float(b)], item["interval"])
        lo, hi = item["interval"]
        expected = dict(mean=fmean(values), interval=[lo, hi], margin=limit, strict=limit == 0,
                        improved=hi < 0, worse=lo > 0,
                        passed=hi < 0 if not limit else hi <= limit,
                        lower=sum(x < 0 for x in values), higher=sum(x > 0 for x in values),
                        equal=values.count(0))
        matching(expected, item, name)
        visited[kind] += 1
    matching(dict(visited), WIDTH)
    c = result["totals"]
    behavioral = all(c[k+"_"+x] > 0 for x in TESTS[1:] for k in ("changed", "votes"))
    behavioral &= all(c["unexplained_"+x] == 0 for x in TESTS)
    behavioral &= all(c["delayed_unexplained_"+x] == 0 for x in TESTS[1:])
    behavioral &= c["teacher_labels"] > 0 and c["teacher_calls"] > 0
    effective = behavioral and all(r["improved"] for r in result["primary"].values())
    misses = {key.split("/")[0] for key, row in result["guards"].items() if not row["passed"]}
    matching([behavioral, effective, effective and not misses.intersection({KNOCKOUT, NATIVE}),
              effective and not misses],
             [result[k] for k in ("behavior", "transfer", "safe_transfer", "competitive")])


def main():
    parser = ArgumentParser()
    parser.add_argument("--root", type=Path, default=HOME)
    options = parser.parse_args()
    report = json.loads((options.root/"audit222.json").read_bytes())
    worlds = ledger(options.root, report)
    check_means(worlds, report["results"])
    print("confirmed 1,781,760 steps and all budget rollovers", flush=True)
    check_stats(worlds, report["results"])
    print("confirmed 82 seed-paired intervals and all gates")


if __name__ == "__main__":
    main()
