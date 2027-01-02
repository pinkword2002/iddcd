"""Separate stress audit. No calendar or other branch is passed to a controller.

--pilot    development-only seed (optionally one parent)
--lock     locally seal the previous release, candidate, verifier and plan
--run      collect the full registered panel or resume from verified shards
--sample   cold restart the first world and compare its complete raw evidence
--quick    check frozen inputs and the archive checksum only
"""
from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter, deque
from itertools import combinations
import json
from random import Random
from struct import Struct
from time import process_time
from unittest.mock import patch

from audit221 import (CLEAR, Habitat212, NoWorld, SITES212, Shock, Witness, clone,
                      record_calls, require)
import audit225 as previous
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind225 import Individual225
from mind226 import Individual226
from rival226 import Rival226

PLAN = "9ff462106646a4be6c7acda1b7306069b0ae67708c98ba7f3ead286171b09b68"
OLD = "e0d528e209ff2f65d103802cb8c8d709cd001482bad8f5b5127a0d8a73b82500"
SEEDS = range(32750000, 32750120)
DEV = range(32759000, 32759008)
KEY = 32759991
MAIN = "adaptive227"
ARMS = (MAIN, "adaptive226", "adaptive225", "anchor")
PRESSURES = ("ordinary", "urgent")
PATHS = ("return", "repeat", "hold")
SCREENS = (MAIN, "local", "both")
PHYSICAL = len(SEEDS)*(4*(1024+10*2*20)+6*10*2*3*100)
MORE = Struct("<6I3B")
EXTRA = ("before", "released", "legacy", "proposed")
LOCK = HERE / "audit227_lock.json"
DATA = HERE / "audit227.jsonl.gz"
REPORT = HERE / "audit227.json"
TMP = HERE / ".runtime" / "audit227"


def metadata():
    from kernel227 import FILES, study_id
    require(digest(HERE / "audit226_lock.json") == OLD, "previous seal")
    files = json.loads((HERE / "audit226_lock.json").read_bytes())["files"]
    for path, h in files.items():
        require(digest(HERE / path) == h, "inherited file changed", path)
    for path in (*FILES, "kernel227.py", "rival226.py", "audit226_lock.json", "audit227_plan.md",
                 "audit227.py", "audit227_check.py", "audit227_direct.py", "audit227_exact.py",
                 "test_audit227.py"):
        files[path] = digest(HERE / path)
    require("mind227.py" in files and files["audit227_plan.md"] == PLAN,
            "missing candidate or changed plan")
    return dict(study=study_id(), files=files, prior=OLD, worlds=list(SEEDS),
                development=list(DEV), key=KEY, arms=list(ARMS), suppress=["local", "both"],
                pressures=list(PRESSURES), futures=list(PATHS), fixed=PHYSICAL,
                single_bound=480000, families=[18, 16, 10, 99])


def stamp():
    require(json.loads(LOCK.read_bytes()) == metadata(), "changed frozen inputs")
    return digest(LOCK)


def key_for(seed):
    group = SEEDS if seed in SEEDS else DEV
    require(seed in group, "unallocated seed")
    rng = Random(KEY + int(group is DEV))
    for _ in range(seed-group.start+1):
        stream = rng.getrandbits(64)
    return stream


def design(seed, origin):
    training, events = previous.design(seed, origin)
    order = [(stress, k) for stress in PRESSURES for k in (*PATHS, *PATHS[:2])]
    Random(f"audit227/carry/{seed}").shuffle(order)
    rounds = []
    for (outage, paths, _), keep in zip(events, order, strict=True):
        changed = paths["long16"][0][1]
        blocked = outage[2].blocked
        role = outage[2].pressure
        require(Counter(k for k, _ in changed.values()) == {k: 4 for k in range(5)}
                and sum(changed[s] != origin[s] for s in SITES212) == 16
                and all(changed[s][1] == origin[s][1] for s in SITES212)
                and len(blocked) == 8, "unbalanced resources")
        schedules = {}
        for stress in PRESSURES:
            pressure = role if stress == "urgent" else None
            block = [(20, origin, Shock(blocked, pressure))]
            special = CLEAR if pressure is None else Shock(pressure=pressure)
            def disturbed(length):
                return length, changed, special
            def normal(length):
                return length, origin, special
            futures = {"return": [disturbed(12), normal(88)],
                       "repeat": [disturbed(12), normal(8)]
                                 + [disturbed(16), normal(8)]*3 + [disturbed(8)],
                       "hold": [disturbed(100)]}
            require(all(sum(n for n, _, _ in seq) == 100 for seq in futures.values()),
                    "wrong follow-up")
            schedules[stress] = block, futures
        rounds.append((schedules, list(keep)))
    return training, rounds


def person(arm, stream):
    if arm == "anchor":
        return Rival226(714, stream=stream, teacher_steps=1024)
    if arm == "adaptive225":
        return Individual225(714, mode=arm, stream=stream, teacher_steps=1024)
    if arm == "adaptive226":
        return Individual226(714, mode=arm, stream=stream, teacher_steps=1024)
    require(arm == MAIN, "unknown policy", arm)
    from mind227 import Individual227
    return Individual227(714, mode=arm, stream=stream, teacher_steps=1024)


def fork(parent):
    a, w, witness = clone(*parent)
    require(a.pending is None and a is not parent[0] and a.wm is not parent[0].wm
            and a.network222 is not parent[0].network222
            and a.network222.rng is not parent[0].network222.rng
            and w is not parent[1] and witness.known is not parent[2].known,
            "aliased mutable state or unsettled parent")
    return a, w, witness


class Credit:
    """Check trial timing, randomization and maturity against the actual selected path."""
    def __init__(self, key):
        self.draw = Random("IDDCD/227/personal/"+str((key,0)))
        self.recent = deque(maxlen=192)
        self.due = []
        self.last = -12
        self.severe = self.tokens = self.paid = 0

    def check(self, a, f, before, suppression):
        n = a.t
        flags = 0
        if n>1024:
            x, y = self.draw.random(), self.draw.random()
            row = a._report227
            reserved, assigned = row["reserved"], row["trial"]
            require(row["suppression"]==suppression and reserved in (None, "group", "local")
                    and (assigned is None or assigned==reserved), "unaccounted assignment",n)
            if reserved:
                require(n-self.last>=12 and max(before)<.70,
                        "overlapping or unsafe lottery",n)
                self.last=n
                flags |= 16 if reserved=="group" else 32
                if reserved=="group":
                    require(not row["released"], "group experiment mixed with local",n)
            if assigned:
                choice = row[assigned]
                p = choice["p"]
                selected = row["source"]=="program" if assigned=="group" else bool(row["released"])
                require(p in (.20,.80) and choice["selected"]==selected
                        and selected==((x if assigned=="group" else y)<p)
                        and choice["kind"]=="different" and abs(choice["forecast"])<=1.
                        and (assigned=="group" or choice["safe"])
                        and (not suppression or suppression=="local" and assigned=="group"),
                        "unauthorized or unexecuted assignment",n)
                base=(sum(self.recent)+8.)/(len(self.recent)+40.)
                require(base==choice["anchor"], "personal baseline drift",n)
                flags |= 64 + 128*int(p==.80)
                self.due.append((n,choice["key"],p,selected,self.severe,self.tokens,
                                 self.paid,choice["forecast"],base))
        heavy=int(max(f.gaps)>=.75)
        self.severe+=heavy
        self.recent.append(heavy)
        self.tokens+=(f.code>>3)&511
        self.paid+=int(f.code&7==6)
        results=[]
        for start,cell,p,z,count,tokens,paid,price,base in self.due:
            days=n-start+1
            if days in (12,48):
                s=self.severe-count
                signed=(base-s/days)*(1./p if z else -1./(1.-p))*12
                results.append((start,cell,days,p,z,s,self.tokens-tokens,self.paid-paid,price,signed))
        require(a.value227.last==tuple(results), "maturity diverged from actual path",n)
        if self.due and n-self.due[0][0]==47:
            self.due.pop(0)
        return flags


class Probe(previous.Gate):
    """Capture the actor's own true planning calls, not previews on private copies."""
    def __init__(self, arm):
        super().__init__("adaptive224" if arm == "anchor" else arm)
        self.arm = arm

    def advance(self, state, shock, calls, check_twins):
        a, world, _ = state
        before = world.gaps
        tick = self.index + 1
        self.index = tick
        block = self.block
        if block == "once":
            block = "both" if tick == self.at else None
        if block:
            require(self.arm == MAIN and a.pending is None, "inadmissible intervention")
            NoWorld.call(a.suppress227, block)
        frame, wire, seen = super().advance(state, shock, calls, check_twins)
        trial_flags = 0
        if self.arm == MAIN:
            trial_flags = state[2].credit.check(a,frame,before,block)
        if a.t > 1024 and self.arm in (MAIN, "adaptive226"):
            current = self.arm == MAIN
            report = a._report227 if current else a._report226
            select = report["source"]
            require(select in ("225", "program"), "unknown supplier")
            active = select == "program"
            data = [previous.bits(report[k]) for k in EXTRA]
            baseline = offers = local = 0
            flags = int(active)
            if current:
                baseline, offers = (previous.bits(report[k]) for k in ("baseline", "offers"))
                local = report["local_rights"]
                require(previous.bits(report["actual"]) == previous.PACK.unpack(wire)[1]
                        and report["high"] == (max(before) >= .75)
                        and report["empty"] == (not data[3]), "inconsistent gate report")
                flags += trial_flags + int(report["high"])*2 + int(report["empty"])*4 + int(report["eligible"])*8
                if block == "both":
                    require(not active and not (report["rights"] | local) & 8,
                            "group retained its vote")
                if block:
                    require(not local & 8 and not data[1], "local vote retained")
            self.extra.extend(MORE.pack(*data, baseline, offers, report["rights"], local, flags))
        return frame, wire, seen


def segment(state, calendar, probe, calls, length, *, paired=False, block=None, at=0):
    probe.block, probe.at, probe.index, probe.extra = block, at, 0, bytearray()
    raw, (seen, entries) = previous.segment(state, calendar, probe, calls, length, twins=paired)
    if probe.extra:
        require(len(probe.extra) == length*MORE.size, "lost a decision")
        raw["more"] = b64encode(probe.extra).decode("ascii")
        entries = [base + detail for base, detail in zip(entries, MORE.iter_unpack(probe.extra), strict=True)]
    if paired:
        require(length == 100, "unexpected paired horizon")
        raw.pop("acute")  # the 225-specific acute subwindow is not a 227 endpoint
    return raw, (seen, entries)


def opportunity(entries):
    """Use pre-action membership and the nominal view, not outcomes or future exposure."""
    for n in range(13, 21):
        row = entries[n-1]
        if row[-1] & 1 and row[1] != row[10]:
            return n
    return 0


def opening(parent, schedules, keep, arm, probe, calls):
    child, data = None, {}
    kinds = SCREENS if arm == MAIN else (arm,)
    when = 0
    for rule in (*kinds, "once"):
        if rule == "once" and not when:
            continue
        logs, histories = {}, {}
        targets = PATHS[:2] if rule == "once" else PATHS
        for target in targets:
            state = fork(parent)
            logs[target], histories[target] = segment(
                state, schedules[target], probe, calls, 100, paired=True,
                block=None if rule == arm else rule, at=when)
            if rule == arm and target == keep:
                child = state
        first = {f"{x}/{y}": previous.distinguish(histories[x], histories[y])
                 for x, y in combinations(targets, 2)}
        data[rule] = dict(paths=logs, first=first)
        if arm == MAIN and rule == MAIN:
            when = opportunity(histories["return"][1])
            require(when == opportunity(histories["repeat"][1]),
                    "inconsistent trigger before recurrence")
    return child, dict(run=data, trigger=when)


def trial(seed, arm):
    state = person(arm, key_for(seed)), Habitat212(seed, "pristine"), Witness()
    if arm==MAIN:
        state[2].credit = Credit(key_for(seed))
    training, rounds = design(seed, state[1].law.copy())
    probe = Probe(arm)
    episodes = []
    with (previous.cached(), probe.wrap(), patch.object(Habitat212, "__getattribute__", NoWorld.read),
          record_calls() as calls):
        NoWorld.test(state[1])
        warm, _ = segment(state, training, probe, calls, 1024)
        require(state[0].teacher222 is None and not state[0].network222.examples
                and not state[0].network222.imitation, "teacher retained")
        for i, (schedules, carry) in enumerate(rounds):
            next_state, branches = None, {}
            for stress in PRESSURES:
                gap, paths = schedules[stress]
                checkpoint = fork(state)
                denied, _ = segment(checkpoint, gap, probe, calls, 20)
                child, data = opening(checkpoint, paths, carry[1], arm, probe, calls)
                require(checkpoint[0].t == 1044 + 120*i, "open checkpoint changed")
                data["block"] = denied
                branches[stress] = data
                if stress == carry[0]:
                    next_state = child
            require(state[0].t == 1024 + 120*i and next_state[0].t == 1144 + 120*i,
                    "incorrect continuation")
            episodes.append(dict(keep=carry, pressures=branches))
            state = next_state
    return dict(training=warm, episodes=episodes)


def collect(seed, seal):
    path = TMP / seal / f"{seed}.jsonl.gz"
    if not path.exists():
        data = {arm: trial(seed, arm) for arm in ARMS}
        require(all(q["training"] == data[MAIN]["training"] for q in data.values()),
                "different training trajectory")
        save_rows(path, [dict(seed=seed, key=key_for(seed), lock=seal, history=data)])
    row, = load_rows(path)
    require(row["lock"] == seal and row["seed"] == seed and row["key"] == key_for(seed),
            "invalid shard")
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
        from audit227_check import reconstruct
        seed = DEV[args.index]
        for arm in ((args.arm,) if args.arm else ARMS):
            t = process_time()
            history = trial(seed, arm)
            scores, _, steps = reconstruct(seed, arm, history)
            print("development", seed, arm, steps, "steps", round(process_time()-t, 2), "s",
                  scores[arm]["continuous"]["S"], flush=True)
        return
    if args.lock and not LOCK.exists():
        save_json(LOCK, metadata())
    seal = stamp()
    print("audit", seal, flush=True)
    if args.lock:
        return
    if args.quick:
        report = json.loads(REPORT.read_bytes())
        require(report["archive"] == digest(DATA) and report["lock"] == seal
                and report["fixed"] == PHYSICAL and report["physical"] <= PHYSICAL + 480000,
                "archive verification")
    elif args.sample:
        row = next(load_rows(DATA))
        require(row["seed"] == SEEDS.start and row["lock"] == seal, "first world")
        for arm in ARMS:
            require(row["history"][arm] == trial(SEEDS.start, arm), "cold run differs", arm)
        print("replicated first audit world")
    else:
        if not DATA.exists():
            def rows():
                t = process_time()
                for j, seed in enumerate(SEEDS, 1):
                    yield collect(seed, seal)
                    print("complete", j, "/", len(SEEDS), "time", round(process_time()-t, 2), flush=True)
            save_rows(DATA, rows())
        from audit227_check import verify
        report = verify(DATA, LOCK)
        if not REPORT.exists():
            save_json(REPORT, report)
        require(json.loads(REPORT.read_bytes()) == report, "different outcome")
    print("audit 227 verified")


if __name__ == "__main__":
    cli()
