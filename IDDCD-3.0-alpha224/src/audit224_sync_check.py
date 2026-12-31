"""Independent integer physics and event-key reconstruction. No controller imports."""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random

import audit224_check as base
from audit_check221 import ensure, intervals, matching, signature

HOME = Path(__file__).resolve().parent
WORLD = range(42410000, 42410048)
METHODS = ("ordered", "paired")
BRANCH = ("full", "restrict")


def expression(key):
    origin, sign, clauses = key
    ensure(type(origin) is int and origin == 1 and type(sign) is int and sign in (0, 1),
           "unknown source or direction")
    cells = []
    for condition in clauses:
        tests = []
        for j, k, le in condition:
            ensure(all(type(x) is int for x in (j, k, le)) and 0 <= j <= 10 and
                   0 <= k <= 65 and le in (0, 1), "predicate bound")
            tests.append((j, k, le))
        ensure(1 <= len(tests) <= 2 and sorted(tests) == tests, "predicate order")
        cells.append(tuple(tests))
    ensure(1 <= len(cells) <= 2 and cells == sorted(cells), "clause order")
    return origin, sign, tuple(cells)


def spell(identity):
    source, sign, cells = identity
    tests = ["["+",".join(f"[{i},{k},{b}]" for i, k, b in cell)+"]" for cell in cells]
    return f"[{source},{sign},["+",".join(tests)+"]]"


def draws(path, mode, stream, denied, cards, gaps):
    chooser = Random("IDDCD224/slate/"+str(stream))
    lottery = Random("IDDCD223/rights/"+str(stream))
    labels = {c["uid"]: expression([1, c["sign"], c["tests"]]) for c in cards}
    previous = 1013
    issued, values = set(), {}
    for step, gate, offers in path["events"]:
        ensure(type(step) is int and previous+12 <= step <= 2240 and
               max(gaps[step-2]) < .75, "timing or urgent gate")
        previous = step
        name = "/".join(("224", "sync", str(stream), str(step)))
        if gate is not None:
            prob, raw, bit = gate
            expected = chooser.random() if mode == "ordered" else Random(name+"/slate").random()
            ensure(.20 <= prob <= .80 and type(bit) is bool and bit == (raw < prob)
                   and raw == expected, "slate lottery")
            values[step, None] = raw
        ensure(1 <= len(offers) <= 2, "width")
        for uid, representation, prob, raw, bit in offers:
            ensure(uid not in denied and type(uid) is int and uid > 0, "forbidden identity")
            shape = expression(representation)
            ensure(labels.setdefault(uid, shape) == shape and (step, shape) not in values,
                   "identity drift or key collision")
            want = lottery.random() if mode == "ordered" else Random(name+"/right/"+spell(shape)).random()
            ensure(.15 <= prob <= .80 and type(bit) is bool and bit == (raw < prob)
                   and raw == want, "authorization lottery")
            values[step, shape] = raw
            if bit and any(uid == c["uid"] for c in cards if c["chosen"]):
                issued.update(range(step, step+12))
    states = [sha256(str(r.getstate()).encode("ascii")).hexdigest() for r in (chooser, lottery)]
    matching(states, path["state"])
    for t, n in path["ballots"]:
        ensure(1024 < t <= 2240 and t in issued and n > 0 and max(gaps[t-2]) < .75, "invalid ballot")
    return values


def paired_comparison(w, mode, record, prefix, initial, selected):
    paths = record["paths"][mode]
    ensure(set(paths) == set(BRANCH), "missing arm")
    chosen = {item["uid"] for item in selected}
    cards = [dict(c, chosen=c["uid"] in chosen) for c in record["cards"]]
    scores, pools = [], []
    for arm in BRANCH:
        path = paths[arm]
        matching(path["meter"] | {"external_votes": 0}, record["prefix"]["meter"])
        suffix, _ = base.reconstruct(w, "flip", path, initial, prefix)
        scores.append(sum(max(f[2]) >= .75 for f in suffix))
        oracle = base.gain(prefix+suffix, selected) if arm == "full" else []
        matching(oracle, path["forecasts"])
        ensure(arm == "full" or not path["ballots"], "unauthorized vote")
        pools.append(draws(path, mode, record["stream"], chosen if arm == "restrict" else set(),
                           cards, [event[2] for event in prefix+suffix]))
    full, limited = paths["full"], paths["restrict"]
    fst = next((n for n, (v, z) in enumerate(zip(full["actions"], limited["actions"]), 1025)
                if v % 8 != z % 8), None)
    votes = [n for n, c in full["ballots"] if c]
    ensure(sorted(set(votes)) == votes, "time order")
    ballot = min(votes, default=None)
    if not chosen:
        matching(full, limited)
    common = pools[0].keys() & pools[1].keys()
    lower = Counter()
    equal = Counter()
    for event in common:
        which = "slate" if event[1] is None else "right"
        lower[which] += 1
        equal[which] += int(pools[0][event] == pools[1][event])
        if fst is None or event[0] <= fst:
            lower["prior_"+which] += 1
            equal["prior_"+which] += int(pools[0][event] == pools[1][event])
    ensure(mode == "ordered" or lower == equal, "pairing drift")
    return dict(severe=scores, difference=scores[0]-scores[1], vote=ballot, command=fst,
                earlier=fst is not None and (not votes or fst < ballot),
                **{key: [lower[key], equal[key]] for key in ("slate", "right", "prior_slate", "prior_right")})


def restore(row):
    world = base.calendar(row["seed"])
    item = row["prefix"]
    ensure(not item["meter"]["external_votes"] and not item["forecasts"] and not item["ballots"],
           "contaminated common observations")
    history, state = base.reconstruct(world, "prefix", item, world.root, [])
    selected = base.evidence(row["cards"], history)
    matching([q["uid"] for q in selected], row["selected"])
    ensure(set(row["paths"]) == set(METHODS), "coupling group")
    return dict(seed=row["seed"], size=len(selected),
                **{mode: paired_comparison(world, mode, row, history, state, selected) for mode in METHODS})


def distribution(nodes):
    for choice in METHODS:
        yield choice, [r[choice]["difference"] for r in nodes]
    yield "change", [r["paired"]["difference"]-r["ordered"]["difference"] for r in nodes]


def statistics(nodes, report):
    weights = []
    generator = Random(42419002)
    for _ in range(50000):
        counts = bytearray(len(nodes))
        for _ in nodes:
            counts[generator.randrange(len(nodes))] += 1
        weights.append(bytes(counts))
    tests = {}
    for label, values in distribution(nodes):
        lower, upper = intervals(values, weights, 3)
        tests[label] = dict(mean=sum(values)/(len(nodes)*1216), interval=[lower/1216, upper/1216],
                            margin=0., strict=True, lower=sum(d < 0 for d in values),
                            higher=sum(d > 0 for d in values), equal=values.count(0),
                            improved=upper < 0, worse=lower > 0, passed=upper < 0)
    summary = {}
    for method in METHODS:
        group = [trial[method] for trial in nodes]
        pool = {k: list(map(sum, zip(*(x[k] for x in group)))) for k in ("right", "slate", "prior_slate", "prior_right")}
        summary[method] = dict(S=[v/(len(nodes)*1216) for v in map(sum, zip(*(x["severe"] for x in group)))],
                               voted=sum(x["vote"] is not None for x in group),
                               changes=sum(x["command"] is not None for x in group),
                               earlier=sum(x["earlier"] for x in group), **pool)
    sign = Counter()
    for x in nodes:
        a, b = (x[method]["difference"] for method in METHODS)
        sign["tied" if not a or not b else "same" if (a > 0) == (b > 0) else "opposite"] += 1
    matching(dict(rows=nodes, steps=282624, tests=tests, summary=summary,
                  **{k: sign[k] for k in ("tied", "same", "opposite")}), report)


def verify(root):
    report = json.loads((root/"audit224_sync.json").read_bytes())
    lock, archive = HOME/"audit224_sync_lock.json", root/"audit224_sync.jsonl.gz"
    matching([signature(lock), signature(archive)], [report["lock"], report["raw"]])
    config = json.loads(lock.read_bytes())
    scripts = config.pop("scripts")
    for label, word in scripts.items():
        ensure(Path(label).name == label, "bad filename")
        matching(signature(HOME/label), word)
    model = config.pop("model")
    base.verify_locks(dict(candidate=model))
    matching(config, dict(seeds=list(WORLD), coin=42419000, draw=42419002, replicates=50000,
                          protocols=list(METHODS), arms=list(BRANCH)))
    rows = []
    rng = Random(42419000)
    with gzip.open(archive, "rt", encoding="utf8") as source:
        for seed in WORLD:
            row = json.loads(next(source))
            matching((seed, rng.getrandbits(64)), [row["seed"], row["stream"]])
            rows.append(restore(row))
        ensure(next(source, None) is None, "extra row")
    statistics(rows, report["results"])
    print("Confirmed 48 matched worlds, 282,624 physical actions, both draw streams and 3 intervals.")


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--root", type=Path, default=HOME)
    verify(cli.parse_args().root)
