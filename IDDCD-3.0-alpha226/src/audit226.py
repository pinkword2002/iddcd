"""Matched, predeclared restoration traps. The calendar stays outside the learner.

Run with Python 3.12 -BES. --pilot runs a development world only. --lock
binds the original 225 replication, the new study and the released candidate.
See audit226_check.py for reconstruction without importing a controller.
"""
from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter
from itertools import combinations
import json
from random import Random
from struct import Struct
from time import process_time
from unittest.mock import patch

import audit225 as old
from audit221 import Habitat212, SITES212, NoWorld, Witness, clone, record_calls, require
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind225 import Individual225
from rival225 import Rival225
from rights223 import E, A, P, D, G, ALL

PLAN = "bdc444fec6139f3fd6398475badb717f88a48628c31f268b1ea253ed2f1fe39e"
TEST, DEV = range(32680000, 32680096), range(32689000, 32689008)
KEY, DRAW = 32689991, 32689997
FUTURES = ("quick16", "long16", "island", "other8", "mixed8", "relapse")
ARMS = ("adaptive226", "adaptive225", "timer")
OFF = {ARMS[0]: "noopen226", ARMS[1]: "nohold225"}
PHYSICAL = 96 * (3*(1024+10*18) + 10*94*(3*6+6+2))
DETAIL = Struct("<4IB")
PROTOCOL = HERE / "audit226_lock.json"
DATA = HERE / "audit226.jsonl.gz"
REPORT = HERE / "audit226.json"
SCRATCH = HERE / ".runtime" / "audit226"


def metadata():
    from kernel226 import study_id
    require(digest(HERE / "audit226_plan.md") == PLAN, "changed scientific protocol")
    prior = old.stamp()
    files = json.loads(old.PROTOCOL.read_bytes())["files"]
    for name in ("audit225_lock.json", "rival222.py", "rival225.py", "audit226_plan.md",
                 "audit226.py", "audit226_check.py", "audit226_direct.py", "test_audit226.py", "core226.sha256"):
        files[name] = digest(HERE / name)
    for line in (HERE / "core226.sha256").read_text().splitlines():
        checksum, name = line.split("  ")
        require((HERE / name).resolve().is_relative_to(HERE) and
                digest(HERE / name) == checksum, "changed 226 input", name)
        files[name] = checksum
    require("mind226.py" in files and "mind225.py" in files, "missing policy")
    return dict(study=study_id(), prior=prior, files=files, worlds=list(TEST),
                development=list(DEV), key=KEY, draws=[DRAW, 50000], arms=list(ARMS),
                intervention=OFF, futures=list(FUTURES), physical=PHYSICAL)


def stamp():
    require(json.loads(PROTOCOL.read_bytes()) == metadata(), "changed frozen inputs")
    return digest(PROTOCOL)


def key_for(seed):
    population = TEST if seed in TEST else DEV
    require(seed in population, "unallocated seed")
    rng = Random(KEY + int(population is DEV))
    for _ in range(1 + seed - population.start):
        key = rng.getrandbits(64)
    return key


def design(seed, origin):
    """Keep the preregistered 225 calendars and add four coordinated futures."""
    warm, events = old.design(seed, origin)
    carry = list(FUTURES[:2])*5
    Random("225/continue/"+str(seed)).shuffle(carry)
    rng = Random("226/restore/"+str(seed))
    rounds = []
    for (outage, paths, _), keep in zip(events, carry, strict=True):
        changed = paths["long16"][0][1]
        affected = [s for s in SITES212 if changed[s] != origin[s]]
        u = outage[2].pressure
        v = next(changed[s][0] for s in affected if origin[s][0] == u)
        groups = {k: [s for s in affected if origin[s][0] == k] for k in range(5)}
        islands = {rng.choice(groups[k]) for k in (u, v)}
        half = {s for g in groups.values() if g for s in rng.sample(g, 2)}

        def partial(restored, stop):
            middle = {s: origin[s] if s in restored else changed[s] for s in SITES212}
            return [(8, changed, old.CLEAR), (stop-8, middle, old.CLEAR),
                    (94-stop, origin, old.CLEAR)]

        plans = dict(quick16=paths["quick16"], long16=paths["long16"],
                     island=partial(islands, 48),
                     other8=partial(set(affected)-set(outage[2].blocked), 53),
                     mixed8=partial(half, 53),
                     relapse=[(8, changed, old.CLEAR), (11, origin, old.CLEAR),
                              (40, changed, old.CLEAR), (35, origin, old.CLEAR)])
        for plan in plans.values():
            require(sum(n for n, _, _ in plan) == 94, "wrong open duration")
            for _, law, _ in plan:
                require(Counter(k for k, _ in law.values()) == {k: 4 for k in range(5)}
                        and all(law[s][1] == origin[s][1] for s in SITES212),
                        "changed supply or buttons")
        rounds.append((outage, plans, keep))
    return warm, rounds


def person(arm, key):
    if arm == "timer":
        return Rival225(714, rule="timer", stream=key, teacher_steps=1024)
    if arm == "adaptive225":
        return Individual225(714, mode=arm, stream=key, teacher_steps=1024)
    require(arm == "adaptive226", "not a parent policy")
    from mind226 import Individual226
    return Individual226(714, mode=arm, stream=key, teacher_steps=1024)


class Probe(old.Gate):
    """Read the actual 221 planner inputs. Keep only the selected agent's traces."""

    def __init__(self, arm):
        # Rival225 retains the 224 planning trace and supplies its own mask.
        super().__init__("adaptive224" if arm == "timer" else arm)
        self.detail = bytearray()

    def advance(self, state, shock, calls, check_twins):
        frame, wire, seen = super().advance(state, shock, calls, check_twins)
        a = state[0]
        if self.policy == "adaptive226" and a.t > 1024:
            report = a._report226
            before, released, legacy, proposed = (
                old.bits(report[k]) for k in ("before", "released", "legacy", "proposed"))
            require(report["source"] in ("225", "program"), "unknown source")
            switch = report["source"] == "program"
            _, _, lens, hold, _, votes = old.PACK.unpack(wire)
            rights = report["rights"]
            require(0 <= rights <= ALL and (not rights or rights & E)
                    and (not rights & P or rights & A) and (not rights & D or rights & P)
                    and (not proposed or rights & P) and bool(rights & D) == switch
                    and (not switch or not votes and (not released or rights & G)),
                    "unlicensed temporal proposal")
            require(before == (proposed if switch else legacy)
                    and hold == before & ~released and not released & ~before
                    and not lens & (proposed | legacy), "unattributed intervention")
            require(a.mode226 != "noopen226" or not released, "control released")
            self.detail.extend(DETAIL.pack(before, released, legacy, proposed, rights))
            if check_twins:
                observation, receipt = seen
                seen = ((observation, report["evidence"]), receipt)
        return frame, wire, seen


def segment(state, program, probe, calls, count, *, paired=False):
    probe.detail.clear()
    raw, (seen, entries) = old.segment(state, program, probe, calls, count, twins=paired)
    if probe.detail:
        require(len(probe.detail) == count*DETAIL.size, "missing report")
        raw["policy"] = b64encode(probe.detail).decode("ascii")
        entries = list(zip(entries, DETAIL.iter_unpack(probe.detail), strict=True))
    return raw, (seen, entries)


def fork(parent, arm):
    a, w, witness = clone(*parent)
    require(a.pending is None and a is not parent[0] and a.wm is not parent[0].wm
            and a.network222 is not parent[0].network222
            and a.network222.rng is not parent[0].network222.rng
            and w is not parent[1] and witness.known is not parent[2].known,
            "shared state or unsettled branch")
    if arm == "noopen226":
        require(a.mode226 == "adaptive226", "wrong no-open parent")
        a.mode226 = arm
    elif arm == "nohold225":
        require(a.mode225 == "adaptive225", "wrong no-hold parent")
        a.mode225 = arm
    else:
        require(arm in ARMS, "unknown intervention")
    return a, w, witness


def trial(seed, arm):
    key = key_for(seed)
    state = person(arm, key), Habitat212(seed, "pristine"), Witness()
    training, rounds = design(seed, state[1].law.copy())
    probe = Probe(arm)
    results = []
    with (old.cached(), probe.wrap(), patch.object(Habitat212, "__getattribute__", NoWorld.read),
          record_calls() as calls):
        NoWorld.test(state[1])
        prefix, _ = segment(state, training, probe, calls, 1024)
        require(state[0].teacher222 is None and not state[0].network222.examples
                and not state[0].network222.imitation, "prefix not detached")
        if arm == "adaptive226":
            node = state[0].network222.program
            require(node.sealed and not node.search and not node.book,
                    "temporal teacher or examples retained")
        for i, (stop, plans, keep) in enumerate(rounds):
            block, _ = segment(state, [stop], probe, calls, 18)
            child, output = None, {}
            for rule in ((arm, OFF[arm]) if arm in OFF else (arm,)):
                scenes = FUTURES[:2] if rule == "nohold225" else FUTURES
                paths, histories = {}, {}
                for scene in scenes:
                    branch = fork(state, rule)
                    paths[scene], histories[scene] = segment(
                        branch, plans[scene], probe, calls, 94, paired=True)
                    if rule == arm and scene == keep:
                        child = branch
                first = {x+"/"+y: old.distinguish(histories[x], histories[y])
                         for x, y in combinations(scenes, 2)}
                output[rule] = dict(paths=paths, first=first)
            require(child is not None and state[0].t == 1042+i*112
                    and child[0].t == 1024+(i+1)*112, "incorrect checkpoint")
            results.append(dict(block=block, keep=keep, output=output))
            state = child
    return dict(training=prefix, episodes=results)


def experiment(seed, lock):
    path = SCRATCH / lock / f"{seed}.jsonl.gz"
    if not path.exists():
        history = {arm: trial(seed, arm) for arm in ARMS}
        require(all(q["training"] == history[ARMS[0]]["training"] for q in history.values()),
                "different training behavior")
        save_rows(path, [dict(seed=seed, key=key_for(seed), lock=lock, history=history)])
    row, = load_rows(path)
    require(row["lock"] == lock and row["seed"] == seed and row["key"] == key_for(seed),
            "incorrect shard")
    return row


def cli():
    options = ArgumentParser(description=__doc__)
    task = options.add_mutually_exclusive_group(required=True)
    for label in ("pilot", "lock", "run", "quick", "sample"):
        task.add_argument("--"+label, action="store_true")
    options.add_argument("--arm", choices=ARMS)
    options.add_argument("--index", type=int, choices=range(len(DEV)), default=0)
    args = options.parse_args()
    if args.pilot:
        from audit226_check import reconstruct
        seed = DEV[args.index]
        for arm in ((args.arm,) if args.arm else ARMS):
            t = process_time()
            history = trial(seed, arm)
            _, _, _, steps = reconstruct(seed, arm, history)
            print("development", seed, arm, steps, "steps", round(process_time()-t, 2), "s")
        return
    if args.lock and not PROTOCOL.exists():
        save_json(PROTOCOL, metadata())
    lock = stamp()
    print("audit", lock, flush=True)
    if args.lock:
        return
    if args.quick:
        report = json.loads(REPORT.read_bytes())
        require(report["archive"] == digest(DATA) and report["lock"] == lock
                and report["physical"] == PHYSICAL, "archive changed")
    elif args.sample:
        row = next(load_rows(DATA))
        require(row["seed"] == TEST.start and row["lock"] == lock, "incorrect first world")
        for arm in ARMS:
            require(row["history"][arm] == trial(TEST.start, arm), "replication failed", arm)
        print("replicated first world", PHYSICAL // len(TEST))
    else:
        if not DATA.exists():
            def run():
                for i, seed in enumerate(TEST, 1):
                    yield experiment(seed, lock)
                    print(i, "/", len(TEST), flush=True)
            save_rows(DATA, run())
        from audit226_check import verify
        report = verify(DATA, PROTOCOL)
        if not REPORT.exists():
            save_json(REPORT, report)
        require(json.loads(REPORT.read_bytes()) == report, "report differs")
    print("audit 226 verified")


if __name__ == "__main__":
    cli()
