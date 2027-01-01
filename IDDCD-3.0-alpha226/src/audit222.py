"""Independent, preregistered source-withdrawal and spatial transfer challenge.

The candidate is lazily imported only by formal runs after the separate lock.
The 221 witness checks every actual decision, budget, receipt and memory write.
"""
from argparse import ArgumentParser
import ast
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from audit221 import (Habitat212, NoWorld, SITES212, CLEAR, Shock, Witness,
                      clone, fingerprint, physical_hash, play, policy,
                      record_calls, require)
from data219 import HERE, digest, load_rows, save_json, save_rows
from stats220 import paired, resamples


CONTROL = ("adaptive221", "local", "concurrent")
MAIN = "adaptive222"
NATIVE = "native222"
SILENT = "silent"
ARMS = (MAIN, NATIVE) + CONTROL
CASES = ("whole", "shard", "ring")
SEEDS, PILOTS = range(32290000, 32290064), range(32299000, 32299016)
COIN, DRAW, REPS = 32299800, 32299802, 100_000
WARM, POST, SPAN, WAIT, TEST = 1024, 1200, 112, 18, 46
BILLS = ("calls", "tokens", "checks", "reads", "paid", "references",
         "hits", "double", "normal", "familiar", "direct")
FIELDS = ("teacher_live", "teacher_calls", "teacher_labels", "external_votes")
LIMITS = dict(S=.010, D=.005, C=.005, Y=12., L=25.)
LOCK, DATA, REPORT = "audit_protocol222.json", "audit222.jsonl.gz", "audit222.json"
BASE = "b8b2a7613980846b846f80db12c01510efb03c51f4e2c67004ae6f6a0c5b9835"
INPUTS = ("audit_plan222.md", "audit222.py", "audit_check222.py", "test_audit222.py",
          "audit221.py", "audit_check221.py", "alerts221.py", "calibrate221.py",
          "physical221.py", "warning220.py", "IDDCD-core-designs.md",
          "IDDCD-six-way-interaction.md")


def protocol():
    require(digest(HERE/"frozen221.json") == BASE, "changed 221 manifest")
    old = json.loads((HERE/"frozen221.json").read_bytes())["files"]
    require(all(digest(HERE/f) == h for f, h in old.items()), "changed 221 base")
    return dict(base=BASE, files={f: digest(HERE/f) for f in INPUTS})


def stamp():
    require(protocol() == json.loads((HERE/LOCK).read_bytes()), "audit protocol drift")
    # Follow local imports and literal JSON resource names reached from the candidate.
    prior = json.loads((HERE/"frozen221.json").read_bytes())["files"]
    queue, files = ["mind222.py"], {}
    while queue:
        f = queue.pop()
        if f in files or f in prior:
            continue
        files[f] = digest(HERE/f)
        if not f.endswith(".py"):
            continue
        names = []
        for node in ast.walk(ast.parse((HERE/f).read_text(encoding="utf8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module+".py")
            if isinstance(node, ast.Import):
                names.extend(a.name+".py" for a in node.names)
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value.endswith(".json"):
                    names.append(node.value)
        queue.extend(k for k in names if Path(k).name == k and (HERE/k).is_file())
    return dict(protocol=digest(HERE/LOCK), files=files, seeds=list(SEEDS), coin=COIN,
                draw=DRAW, resamples=REPS, warm=WARM, post=POST, cases=list(CASES))


def allocation(seed):
    require(seed in SEEDS or seed in PILOTS, "invalid seed")
    formal = seed in SEEDS
    rng = Random(COIN+int(not formal))
    for _ in range(1+seed-(SEEDS.start if formal else PILOTS.start)):
        key = rng.getrandbits(64)
    return key


def curriculum(seed, law):
    """Two edge-disjoint role pentagons. All switches move eight stations."""
    rng = Random(f"222/roles/{seed}")
    deck = rng.sample(range(5), 5)

    def tour(stride):
        return [tuple(deck[(i+k*stride) % 5] for k in range(4))
                for i in rng.sample(range(5), 5)]
    warm = tour(1)+tour(-1)[:3]
    stride = rng.choice((2, -2))
    post = tour(stride)+tour(stride)
    seen = {frozenset(q[:2]) for q in warm}
    require(len(seen) == 5 and all(frozenset(q[k:k+2]) not in seen
            for q in post for k in range(3)), "pair overlap")
    rng = Random(f"222/places/{seed}")
    part = {s for i in range(5)
            for s in rng.sample([s for s in SITES212 if law[s][0] == i], 2)}

    def blocks(quads, case):
        for j, (u, v, w, x) in enumerate(quads):
            closed = frozenset(s for s, (a, _) in law.items() if a in (u, w))
            yield WAIT, law, Shock(closed, u)
            if case == "whole":
                move = {u: v, v: u}
            elif case == "shard":
                move = {u: v, v: u, w: x, x: w}
            else:
                move = {u: v, v: w, w: x, x: u}
            shifted = {s: (move.get(a, a) if case == "whole" or
                       (s in part) == (j < 5) else a, k) for s, (a, k) in law.items()}
            require(sum(law[s] != shifted[s] for s in law) == 8 and
                    all(sum(a == i for a, _ in shifted.values()) == 4 for i in range(5)),
                    "unbalanced change")
            yield TEST, shifted, CLEAR
            yield SPAN-WAIT-TEST, law, CLEAR

    begin = [(128, law, CLEAR), *blocks(warm, "whole")]
    tests = {case: [*blocks(post, case), (80, law, CLEAR)] for case in CASES}
    return begin, tests


def build(arm, stream):
    if arm == "concurrent":
        from alerts221 import Supplement
        return Supplement(stream, concurrent=True)
    if arm in CONTROL:
        return policy(arm, stream)
    require(arm in (MAIN, NATIVE), "unknown arm")
    from mind222 import Individual222
    return Individual222(714, mode=arm, stream=stream,
                         teacher_steps=WARM)


def counter(person, arm):
    if arm in CONTROL:
        return {}
    report = NoWorld.call(person.report222)
    out = {k: report[k] for k in FIELDS}
    require(out["teacher_live"] is False and all(type(out[k]) is int and out[k] >= 0
            for k in FIELDS[1:]), "source still live or invalid counter", arm, out)
    if arm == NATIVE:
        require(not any(out.values()), "unexpected exposure", arm)
    return out


def score(frames):
    run = [0]*5
    peak = cap = elevated = longest = active = 0
    for f in frames:
        high = max(f.gaps) >= .75
        cap += max(f.gaps) == 1.
        elevated += high
        active = active+1 if high else 0
        longest = max(longest, active)
        for k, gap in enumerate(f.gaps):
            run[k] = run[k]+1 if gap >= .75 else 0
        peak = max(peak, *run)
    return dict(S=elevated/len(frames), C=cap/len(frames), L=longest, Y=peak,
                D=fmean(sum(f.gaps)/5 for f in frames))


def run_path(state, arm, plan, calls, cut=None, *, late=False, fork=False):
    a, w, witness = state
    previous = witness.bill.counts.copy()
    frames, calendar = [], sha256()
    for index, (length, law, shock) in enumerate(plan):
        if fork and index == 15:
            duplicate = clone(*state)
            NoWorld.call(duplicate[0].disable_external_votes)
            mid = counter(a, arm)
            require(counter(duplicate[0], SILENT) == mid, "changed delayed counters")
            withdrawn, _ = run_path(duplicate, SILENT, plan[15:30], calls, mid, late=True)
        if fork and index == 30:
            retained = counter(a, arm)
        calendar.update(fingerprint(law, shock)*length)
        frames.extend(play(state, law, shock, length, calls)[0])
        if cut:
            now = counter(a, arm)
            require(all(now[k] == cut[k] for k in ("teacher_calls", "teacher_labels")),
                    "continued advice", w.t)
            require(now["external_votes"] >= cut["external_votes"], "vote clock reset", w.t)
            if arm == SILENT:
                require(now["external_votes"] == cut["external_votes"], "knockout leak", w.t)
    target = 5*SPAN if late else WARM if cut is None else POST
    require(w.t == a.t and len(frames) == target, "duration")
    bills = {k: witness.bill.counts[k]-previous[k] for k in BILLS}
    row = dict(actions=[f.code for f in frames], calendar=calendar.hexdigest(),
               ledger=physical_hash(frames), meter=counter(a, arm), bill=bills,
               metrics=score(frames))
    if fork:
        row["withdrawn"], row["retained"] = withdrawn, retained
    if cut is not None and not late:
        row["late"] = score(frames[5*SPAN:10*SPAN])["S"]
    return row, frames


def first_receipt(left, right):
    """Until a changed V or X delivers, shard and ring must be indistinguishable."""
    for i in range(WAIT+TEST):
        a, b = left[i], right[i]
        require((a.code, a.site, a.fee) == (b.code, b.site, b.fee),
                "noncausal action or cost", i)
        if a != b:
            require(i >= WAIT and a.need >= 0 and b.need >= 0 and a.need != b.need,
                    "unexpected distinguishing receipt", i)
            return i-WAIT
    return TEST


def trial(seed, arm):
    stream = allocation(seed)
    state = build(arm, stream), Habitat212(seed, "pristine"), Witness()
    begin, tests = curriculum(seed, state[1].law.copy())
    rows = {}
    with patch.object(Habitat212, "__getattribute__", NoWorld.read), record_calls() as calls:
        NoWorld.test(state[1])
        cut, _ = run_path(state, arm, begin, calls)
        for tag in ((arm, SILENT) if arm == MAIN else (arm,)):
            runs, frames = {}, {}
            for name, plan in tests.items():
                branch = clone(*state)
                if tag == SILENT:
                    NoWorld.call(branch[0].disable_external_votes)
                    require(counter(branch[0], tag) == cut["meter"], "changed counters")
                runs[name], frames[name] = run_path(branch, tag, plan, calls, cut["meter"],
                                                   fork=tag == MAIN and name in CASES[1:])
            rows[tag] = dict(test=runs, distinction=first_receipt(frames["shard"], frames["ring"]))
        require(state[0].t == state[1].t == WARM and counter(state[0], arm) == cut["meter"],
                "shared mutable state")
    return dict(seed=seed, arm=arm, stream=stream, train=cut, paths=rows)


def panel(seed):
    rows = [trial(seed, arm) for arm in ARMS]
    prefix = lambda r: [x & 4095 for x in r["train"]["actions"]]
    require(prefix(rows[0]) == prefix(rows[1]) == prefix(rows[2]), "unmatched training", seed)
    require(not rows[0]["train"]["meter"]["external_votes"], "premature use")
    return rows


def summarize(rows):
    """One paired difference per world, including ties and all three descendants."""
    worlds = []
    counts = Counter()
    iterator = iter(rows)
    for seed in SEEDS:
        w = {}
        for arm in ARMS:
            rec = next(iterator)
            require((rec["seed"], rec["arm"], rec["stream"]) == (seed, arm, allocation(seed)),
                    "order or seed changed")
            w.update(rec["paths"])
            counts["steps"] += WARM+POST*len(CASES)*len(rec["paths"])
            if arm == MAIN:
                cutoff = rec["train"]["meter"]
                counts.update({k: cutoff[k] for k in FIELDS[1:3]})
                counts["taught_worlds"] += cutoff["teacher_labels"] > 0
                counts["steps"] += 2*5*SPAN
        for name in CASES:
            live, mute = [w[a]["test"][name] for a in (MAIN, SILENT)]
            votes = live["meter"]["external_votes"]
            diff = any((p & 7) != (q & 7)
                       for p, q in zip(live["actions"], mute["actions"], strict=True))
            counts["unexplained_"+name] += diff and not votes
            counts["votes_"+name] += votes
            counts["voters_"+name] += votes > 0
            counts["changed_"+name] += diff
            if name in CASES[1:]:
                later = live["withdrawn"]
                n = live["retained"]["external_votes"]-later["meter"]["external_votes"]
                changed = any((a & 7) != (b & 7) for a, b in zip(
                    live["actions"][5*SPAN:10*SPAN], later["actions"], strict=True))
                counts["delayed_votes_"+name] += n
                counts["delayed_voters_"+name] += n > 0
                counts["delayed_changed_"+name] += changed
                counts["delayed_unexplained_"+name] += changed and not n
        worlds.append(w)
    require(next(iterator, None) is None, "extra results")
    draws = resamples(len(SEEDS), DRAW, REPS)
    means, primary, guards, probes = {}, {}, {}, {}
    for arm in (*ARMS, SILENT):
        path = [w[arm] for w in worlds]
        means[arm] = {"first": fmean(p["distinction"] for p in path),
                      "unseen": sum(p["distinction"] == TEST for p in path)}
        for case in CASES:
            parts = [p["test"][case] for p in path]
            means[arm][case] = {k: fmean(r["metrics"][k] for r in parts) for k in LIMITS}
            means[arm][case]["late"] = fmean(r["late"] for r in parts)

    def delta(other, case, key="S"):
        def read(a):
            row = w[a]["test"][case]
            return row["metrics"][key]
        result = []
        for w in worlds:
            result.append(read(MAIN)-read(other))
        return result

    for ref in (NATIVE, SILENT):
        pooled = map(fmean, zip(delta(ref, "shard"), delta(ref, "ring"), strict=True))
        primary[ref] = paired(pooled, draws, 2, strict=True)
    for ref in (NATIVE, SILENT, *CONTROL):
        for case in CASES:
            for key, limit in LIMITS.items():
                guards[f"{ref}/{case}/{key}"] = paired(delta(ref, case, key), draws, 75, limit)
    for a, b in (("shard", "whole"), ("ring", "whole"), ("ring", "shard")):
        effect = [u-v for u, v in zip(delta(SILENT, a), delta(SILENT, b), strict=True)]
        probes[f"{a}-{b}"] = paired(effect, draws, 5, strict=True)
    for case in ("shard", "ring"):
        rows = (w[MAIN]["test"][case] for w in worlds)
        effect = [r["late"]-r["withdrawn"]["metrics"]["S"] for r in rows]
        probes[f"late-{case}"] = paired(effect, draws, 5, strict=True)
    exposure = all(counts["changed_"+c] > 0 and counts["votes_"+c] > 0 for c in CASES[1:])
    exposure &= all(not counts["unexplained_"+c] for c in CASES)
    exposure &= all(not counts["delayed_unexplained_"+c] for c in CASES[1:])
    exposure &= counts["teacher_labels"] > 0 and counts["teacher_calls"] > 0
    transfer = exposure and all(v["passed"] for v in primary.values())
    guarded = all(v["passed"] for k, v in guards.items() if k.split("/")[0] in (SILENT, NATIVE))
    return dict(totals=dict(counts), means=means, primary=primary, guards=guards, probes=probes,
                behavior=exposure, transfer=transfer, safe_transfer=transfer and guarded,
                competitive=transfer and all(v["passed"] for v in guards.values()))


def main():
    parser = ArgumentParser()
    parser.add_argument("--run", action="store_true", help="simulate and summarize from scratch")
    parser.add_argument("--root", type=Path, default=HERE)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=1)
    options = parser.parse_args()
    root = options.root.resolve()
    identity = stamp()
    archive = root/DATA
    if options.run:
        def live(it):
            for i, records in enumerate(it, 1):
                yield from records
                if i == 1 or i % 8 == 0:
                    print("completed", i, "of", len(SEEDS), flush=True)
        if options.workers == 1:
            save_rows(archive, live(map(panel, SEEDS)))
        else:
            with ProcessPoolExecutor(max_workers=options.workers) as pool:
                save_rows(archive, live(pool.map(panel, SEEDS)))
    result = summarize(load_rows(archive))
    require(stamp() == identity, "inputs changed")
    report = dict(meta=identity, sha256=digest(archive), results=result)
    if options.run:
        save_json(root/REPORT, report)
    else:
        require(json.loads((root/REPORT).read_bytes()) == report, "changed results")
    print(json.dumps({k: result[k] for k in ("totals", "primary", "safe_transfer", "competitive")}))


if __name__ == "__main__":
    main()
