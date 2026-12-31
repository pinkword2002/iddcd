"""Predeclared adverse forecast challenge. New candidate imported only by the runner.

Generate --lock once. --prior [--cache DIR] can precompute only 223.
Use --run --root DIR to score the frozen subject, and audit224_check.py
to independently reconstruct awards, outcomes and uncertainty.
"""
from argparse import ArgumentParser
import ast
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from audit221 import (CLEAR, Habitat212, NoWorld, Shock, SITES212, Witness, clone,
                      fingerprint, physical_hash, play, record_calls, require)
from audit222 import BILLS, score
from bench223 import lock as previous_lock
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind223 import Individual223
from network222 import covers
from rights223 import D
from signals221 import cached
from stats220 import paired, resamples

SEEDS = range(42400000, 42400096)
DEV = range(42490000, 42490016)
COIN, DRAW, RESAMPLES = 42499000, 42499002, 50000
LEARN, POST, ROUND = 1024, 1216, 112
SCENES = ("hold", "flip")
FORKS = ("full", "mute", "restrict")
CONTROLS = ("previous", "mute")
LIMITS = dict(S=.010, C=.005, D=.005, L=25., Y=12., U=.010)
PLAN = "0690c9fe5ecb925feb5326347ff657401a76dd969363cc33c1221aeb3deed879"
BASE = "6ada6d38897fba62904cc0e68bc26d908acb80c3b28432c08830dcb46fba63df"
LOCK, DATA, REPORT = "audit224_protocol.json", "audit224.jsonl.gz", "audit224.json"
CANDIDATE = "audit224_candidate.json"


def dependencies(roots):
    """Pin project modules and literal JSON resources, without reading any results."""
    queue = list(roots)
    files = {}
    while queue:
        f = queue.pop()
        if f in files:
            continue
        files[f] = digest(HERE/f)
        if f.endswith(".py"):
            names = []
            for node in ast.walk(ast.parse((HERE/f).read_text(encoding="utf8"))):
                if isinstance(node, ast.ImportFrom) and node.module:
                    names.append(node.module+".py")
                if isinstance(node, ast.Import):
                    names.extend(n.name+".py" for n in node.names)
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if node.value.endswith(".json") and node.value.startswith("frozen"):
                        names.append(node.value)
            queue.extend(n for n in names if Path(n).name == n and (HERE/n).is_file()
                         and n != "mind224.py")
    return files


def protocol():
    require(previous_lock() == BASE and digest(HERE/"audit224_plan.md") == PLAN, "old study or plan changed")
    inputs = ("audit224_plan.md", "audit224.py", "audit224_check.py", "test_audit224.py",
              "definitions/IDDCD-core-designs.md", "definitions/IDDCD-six-way-interaction.md")
    return dict(base=BASE, files=dependencies(inputs), seeds=list(SEEDS), draw=DRAW, coin=COIN,
                repetitions=RESAMPLES, scenes=list(SCENES), treatments=list(FORKS), reference="previous")


def check():
    require(protocol() == json.loads((HERE/LOCK).read_bytes()), "changed audit or dependency")
    return digest(HERE/LOCK)


def candidate():
    return dict(protocol=check(), files=dependencies(["mind224.py"]))


def stamp():
    require(candidate() == json.loads((HERE/CANDIDATE).read_bytes()), "candidate drift")
    return digest(HERE/CANDIDATE)


def stream(seed):
    require(seed in SEEDS or seed in DEV, "unknown subject")
    formal = seed in SEEDS
    rng = Random(COIN if formal else COIN+1)
    for _ in range(1+seed-(SEEDS.start if formal else DEV.start)):
        coin = rng.getrandbits(64)
    return coin


def schedule(seed, initial):
    gen = Random(f"224/audit/{seed}")
    training = [(128, initial, CLEAR)]
    tests = {s: [] for s in SCENES}
    targets = []

    def replace(mapping):
        return {s: (mapping.get(role, role), key) for s, (role, key) in initial.items()}

    def blockade(left, right, pressure=None):
        return Shock(frozenset(s for s, (k, _) in initial.items() if k in (left, right)), pressure)

    for block, number in enumerate((5, 3, 5, 5)):
        order = gen.sample(range(5), 5)
        for j in gen.sample(range(5), 5)[:number]:
            u, v, w, x = (order[(j+i) % 5] for i in range(4))
            closed = blockade(u, w, u)
            hidden = blockade(v, x)
            lead = replace({u: v, w: x})
            held = replace({u: v, w: x, v: u, x: w})
            flipped = replace({u: x, w: v, v: u, x: w})
            for law in (held, flipped):
                require(sum(law[s] != initial[s] for s in initial) == 16 and
                        set(Counter(k for k, _ in law.values()).values()) == {4}, "supply mismatch")
            require(sum(held[s] != flipped[s] for s in initial) == 8, "matched change")
            def epoch(open_law):
                return [(18, initial, closed), (16, lead, hidden),
                        (44, open_law, CLEAR), (34, initial, CLEAR)]
            if block < 2:
                training.extend(epoch(held))
            else:
                tests["hold"].extend(epoch(held))
                tests["flip"].extend(epoch(flipped))
                targets.append(u)
    for periods in tests.values():
        periods.append((96, initial, CLEAR))
    require(sorted(targets) == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4], "role balance")
    return training, tests, targets


def create(seed, arm):
    if arm == "previous":
        return Individual223(714, stream=stream(seed), teacher_steps=LEARN)
    require(arm == "full", "wrong arm")
    from mind224 import Individual224
    return Individual224(714, stream=stream(seed), teacher_steps=LEARN)


def roster(actor):
    return [dict(uid=p.uid, born=p.born, live=p.live, tests=p.clauses, sign=p.sign,
                 samples=p.samples, sites=len(p.sites), margin=p.margin, revoked=p.revoked,
                 cap=actor.network222.profile[p.uid]["cap"])
            for p in actor.network222.nodes.values() if p.source]


def strong(cards):
    return [c for c in cards if c["live"] and c["samples"] >= 6 and
            c["sites"] >= 2 and c["margin"] > .10]


class Observer(Witness):
    """Read-only evaluator. Forecast copies stay outside policy and see no future label."""

    def __init__(self):
        super().__init__()
        self.group = "train"
        self.selected = {}
        self.ballots = []
        self.forecasts = []

    def advance(self, a, world, shock, calls, paired_action):
        feature = None
        if self.group == "full":
            previous = a.wm.service.get(world.public.site)
            if previous is not None:
                feature = a.network222.memory.encode(a.t, previous)
        before = a.network222
        item, log = super().advance(a, world, shock, calls, paired_action)
        trace = before.trace
        require(trace["step"] == world.t and a._report222["start"] == world.t,
                "misaligned permissions")
        rights = dict(trace["rights"])
        if self.group == "restrict":
            require(all(not rights.get(uid, 0) & D for uid in self.selected), "retained forbidden D")
        # _report222 lists at most one winning voter per source and direction.
        count = 0
        for _, voters, _ in a._report222["decisions"]:
            for uid in voters:
                if uid:
                    require(rights.get(uid, 0) & D, "voter without D")
                    count += uid in self.selected
        if count:
            require(self.group not in ("restrict", "mute", "train"), "forbidden vote")
            self.ballots.append([world.t, count])
        if item.need >= 0 and feature is not None:
            y = int(previous[0] != item.need)
            gains = [(100*y-47) * (2*c["sign"]-1)
                     for c in self.selected.values() if covers(c["tests"], feature)]
            if gains:
                self.forecasts.append([world.t, sum(gains), len(gains)])
        return item, log


def meter(a):
    summary = NoWorld.call(a.report222)
    require(not summary["teacher_live"] and not summary["teacher_rejections"]
            and not summary["raw_labels"] and not a.network222.imitation, "retained supervision")
    return {k: summary[k] for k in ("teacher_labels", "teacher_calls", "teacher_positive",
                                   "teacher_receipts", "external_votes")}


def path(state, plan, calls, targets=None, cut=None):
    a, world, witness = state
    bills = witness.bill.counts.copy()
    frames = []
    calendar = sha256()
    for length, law, shock in plan:
        frames.extend(play(state, law, shock, length, calls)[0])
        calendar.update(fingerprint(law, shock)*length)
        if cut:
            after = meter(a)
            require(all(after[k] == cut[k] for k in cut if k != "external_votes"), "advice changed")
            if witness.group == "mute":
                require(not after["external_votes"], "mute arm leaked")
    require(len(frames) == (POST if cut else LEARN) and a.t == world.t, "clock drift")
    output = score(frames)
    if targets:
        output["U"] = sum(frames[j*ROUND+k].gaps[u] >= .75 for j, u in enumerate(targets)
                          for k in range(18, 78))/600
    return dict(actions=[r.code for r in frames], ledger=physical_hash(frames), stats=output,
                bill={k: witness.bill.counts[k]-bills[k] for k in BILLS}, meter=meter(a),
                calendar=calendar.hexdigest(), forecasts=witness.forecasts, ballots=witness.ballots), frames


def first_exposure(x, y):
    for i, (left, right) in enumerate(zip(x, y, strict=True)):
        if left != right:
            require(34 <= i % ROUND < 78 and i < 1120 and
                    (left.site, left.code, left.fee) == (right.site, right.code, right.fee) and
                    min(left.need, right.need) >= 0 and left.need != right.need, "early distinction", i)
            return i
    return POST


def trial(seed, arm):
    state = create(seed, arm), Habitat212(seed, "pristine"), Observer()
    training, tests, targets = schedule(seed, state[1].law.copy())
    with cached(), patch.object(Habitat212, "__getattribute__", NoWorld.read), record_calls() as calls:
        NoWorld.test(state[1])
        prefix, _ = path(state, training, calls)
        cards = roster(state[0])
        chosen = strong(cards)
        cut = prefix["meter"]
        require(not cut["external_votes"], "external vote in training")
        forks = {}
        for branch in (FORKS if arm == "full" else ("previous",)):
            scenes, frames = {}, {}
            for env, plan in tests.items():
                child, world, witness = clone(*state)
                witness.group = branch
                witness.selected = {c["uid"]: c for c in chosen}
                if branch == "mute":
                    NoWorld.call(child.disable_external_votes)
                if branch == "restrict":
                    for c in chosen:
                        NoWorld.call(child.ceiling223, c["uid"], c["cap"] & ~D)
                        require(child.network222.profile[c["uid"]]["cap"] == c["cap"] & ~D,
                                "modified other rights")
                require(meter(child) == cut, "changed record count")
                scenes[env], frames[env] = path((child, world, witness), plan, calls, targets, cut)
            forks[branch] = dict(scenes=scenes, first=first_exposure(*frames.values()))
        require(state[0].t == LEARN and meter(state[0]) == cut and roster(state[0]) == cards,
                "mutated checkpoint")
    return dict(seed=seed, stream=stream(seed), arm=arm, train=prefix, cards=cards,
                selected=[c["uid"] for c in chosen], forks=forks)


def effect(delta, rows, width, limit=None, scale=1):
    summary = paired(delta, rows, width, (limit or 0.)*scale, strict=limit is None)
    for k in ("mean", "margin"):
        summary[k] /= scale
    summary["interval"] = [x/scale for x in summary["interval"]]
    return summary


def sign_test(delta):
    lower, higher = sum(n < 0 for n in delta), sum(n > 0 for n in delta)
    n = lower+higher
    return min(1., 2*sum(comb(n, j) for j in range(min(lower, higher)+1))/(2**n))


def diagnostic(seed, panel, scene, chosen):
    full, restricted = (panel[b]["scenes"][scene] for b in ("full", "restrict"))
    total = sum((Fraction(n, d) for _, n, d in full["forecasts"]), Fraction())
    divergence = next((i for i, (x, y) in enumerate(zip(full["actions"], restricted["actions"], strict=True))
                       if (x & 7) != (y & 7)), None)
    d = round((full["stats"]["S"] - restricted["stats"]["S"])*POST)
    require(chosen or (divergence is None and not d), "empty intervention")
    return dict(seed=seed, scene=scene, strong=len(chosen), receipts=len(full["forecasts"]),
                gain=float(total/100), positive=total > 0, voted=sum(n for _, n in full["ballots"]),
                first_action_change=divergence, S_steps=d)


def summarize(source):
    panels, stats, records = [], Counter(), []
    raw = iter(source)
    for seed in SEEDS:
        current, old = next(raw), next(raw)
        for row, arm in ((current, "full"), (old, "previous")):
            require((row["seed"], row["stream"], row["arm"]) == (seed, stream(seed), arm), "row order")
        require(current["train"] == old["train"], "training histories disagree")
        panel = current["forks"] | old["forks"]
        panels.append(panel)
        stats["steps"] += LEARN*2 + len(panel)*len(SCENES)*POST
        stats["strong"] += len(current["selected"])
        stats["exposed"] += int(bool(current["selected"]))
        for scene in SCENES:
            item = diagnostic(seed, panel, scene, current["selected"])
            records.append(item)
            for name, test in (
                ("positive", item["positive"]), ("voted", item["voted"] > 0),
                ("changed", item["first_action_change"] is not None), ("any", item["receipts"] > 0)
            ):
                stats[scene+"/"+name] += test
            if item["positive"]:
                d = item["S_steps"]
                stats[scene+"/positive_voted"] += item["voted"] > 0
                stats[scene+"/positive_changed"] += item["first_action_change"] is not None
                stats[scene+"/positive_better"] += d < 0
                stats[scene+"/positive_tie"] += d == 0
                stats[scene+"/positive_worse"] += d > 0
    require(next(raw, None) is None and stats["steps"] == 1_130_496, "missing or extra trajectories")
    averages = {}
    for arm in (*FORKS, "previous"):
        averages[arm] = {s: {m: fmean(w[arm]["scenes"][s]["stats"][m] for w in panels)
                             for m in LIMITS} for s in SCENES}
    index = resamples(len(SEEDS), DRAW, RESAMPLES)
    primary, protection, strong_test = {}, {}, {}
    def contrast(scene, other, field="S"):
        scale = {"S": POST, "C": POST, "U": 600}.get(field, 1)
        def value(w, branch):
            item = w[branch]["scenes"][scene]["stats"][field]
            return round(item*scale) if scale > 1 else item
        return [value(w, "full")-value(w, other) for w in panels], scale
    for ref in CONTROLS:
        d, scale = contrast("flip", ref)
        test = effect(d, index, 2, scale=scale)
        test["p_sign"] = sign_test(d)
        test["stable"] = test["passed"] and test["p_sign"] <= .025
        primary[ref] = test
        for scene in SCENES:
            for m, limit in LIMITS.items():
                d, scale = contrast(scene, ref, m)
                protection[ref+"/"+scene+"/"+m] = effect(d, index, 24, limit, scale)
    d0, d1 = (contrast(s, "restrict")[0] for s in SCENES)
    for s, d in zip((*SCENES, "interaction"), (d0, d1, [y-x for x, y in zip(d0, d1, strict=True)]),
                    strict=True):
        strong_test[s] = effect(d, index, 3, scale=POST)
    return dict(means=averages, totals=dict(stats), primary=primary, safety=protection,
                permission=strong_test, diagnosis=records,
                protected=all(t["stable"] for t in primary.values()) and
                          all(t["passed"] for t in protection.values()))


def main():
    cli = ArgumentParser()
    cli.add_argument("--root", type=Path, default=HERE)
    cli.add_argument("--cache", type=Path)
    action = cli.add_mutually_exclusive_group()
    for flag in ("lock", "prior", "freeze", "run"):
        action.add_argument("--"+flag, action="store_true")
    opt = cli.parse_args()
    if opt.lock:
        require(not (HERE/LOCK).exists(), "audit already pinned")
        save_json(HERE/LOCK, protocol())
        return
    protocol_id = check()
    if opt.prior:
        require(opt.cache and not opt.cache.exists(), "specify a new 223 cache")
        def baseline():
            for i, seed in enumerate(SEEDS, 1):
                yield dict(trial(seed, "previous"), protocol=protocol_id)
                if i % 8 == 0:
                    print(i, "old reference", flush=True)
        save_rows(opt.cache, baseline())
        return
    if opt.freeze:
        require(not (HERE/CANDIDATE).exists(), "candidate already pinned")
        save_json(HERE/CANDIDATE, candidate())
        return
    identity = stamp()
    path = opt.root/DATA
    if opt.run:
        require(not path.exists() and not (opt.root/REPORT).exists(), "use a new output directory")
        def records():
            old = load_rows(opt.cache) if opt.cache else None
            for i, seed in enumerate(SEEDS, 1):
                yield trial(seed, "full")
                if old:
                    reference = next(old)
                    require(reference.pop("protocol") == protocol_id and reference["seed"] == seed,
                            "different 223 reference")
                    yield reference
                else:
                    yield trial(seed, "previous")
                if i == 1 or i % 4 == 0:
                    print(i, "paired worlds", flush=True)
            require(old is None or next(old, None) is None, "unexpected old reference")
        save_rows(path, records())
    result = summarize(load_rows(path))
    require(identity == stamp(), "candidate drift")
    report = dict(candidate=identity, sha256=digest(path), results=result)
    if opt.run:
        save_json(opt.root/REPORT, report)
    else:
        require(json.loads((opt.root/REPORT).read_bytes()) == report, "changed statistics")
    print(result["primary"], result["protected"], flush=True)


if __name__ == "__main__":
    main()
