"""Independent six-future pressure test for Alpha 225.

Run audit225.py --pilot (development worlds only), then --lock before
--run.  audit225_check.py reproduces the environment and metrics offline.
All forks are external.  The controller sees no stream beyond its own.
"""
from argparse import ArgumentParser
import ast
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from random import Random
from struct import Struct
from time import process_time
from unittest.mock import patch

from audit221 import (CLEAR, Habitat212, NoWorld, SITE, SITES212, Shock, Witness,
                      clone, fingerprint, physical_hash, record_calls, require)
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from mind221 import Individual221
from mind224 import Individual224
from signals221 import cached

TEST = range(32580000, 32580064)
DEV = range(32589000, 32589008)
COIN = 32589991
POLICIES = ("adaptive224", "adaptive225", "nohold225", "release225")
SCENES = ("flat", "quick", "long", "local", "quick16", "long16")
CUT = 1024
PACK = Struct("<6I")
PROTOCOL = HERE / "audit225_lock.json"
DATA = HERE / "audit225.jsonl.gz"
REPORT = HERE / "audit225.json"
SCRATCH = HERE / ".runtime" / "audit225"


def metadata():
    """Track the local Python import closure including delayed imports."""
    from kernel225 import study_id
    candidate = study_id()
    require(candidate == "debb7826d13ff0aac3afefe03e7515d8a5ecb99beacd6880bd1c025e12fd4365",
            "unexpected core")
    files = {"core225.sha256": digest(HERE / "core225.sha256")}
    for line in (HERE / "core225.sha256").read_text(encoding="utf8").splitlines():
        checksum, name = line.split("  ")
        require(digest(HERE / name) == checksum, "unfrozen candidate", name)
        files[name] = checksum
    pending = ["audit225_plan.md", "audit225.py", "audit225_check.py", "audit225_dev.py",
               "test_audit225.py",
               "definitions/IDDCD-core-designs.md", "definitions/IDDCD-six-way-interaction.md"]
    scanned = set()
    while pending:
        name = pending.pop()
        if name in scanned:
            continue
        scanned.add(name)
        path = HERE / name
        files[name] = digest(path)
        if path.suffix == ".py":
            for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
                dependencies = []
                if isinstance(node, ast.Import):
                    dependencies = [a.name + ".py" for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    dependencies = [node.module + ".py"]
                elif (isinstance(node, ast.Constant) and isinstance(node.value, str)
                      and node.value.startswith(("prior", "frozen")) and node.value.endswith(".json")):
                    dependencies = [node.value]
                for file in dependencies:
                    if Path(file).name == file and (HERE / file).is_file() and file not in scanned:
                        pending.append(file)
    require("mind225.py" in files and "expiry225.py" in files, "missing candidate")
    return dict(candidate=candidate, files=files, policies=list(POLICIES), cases=list(SCENES), seeds=list(TEST),
                key=COIN, dev=list(DEV), draw=32589997, samples=50000, physical=1752064)


def stamp():
    require(json.loads(PROTOCOL.read_bytes()) == metadata(), "changed audit inputs")
    return digest(PROTOCOL)


def source(seed):
    formal = seed in TEST
    group = TEST if formal else DEV
    require(seed in group, "seed allocation")
    gen = Random(COIN + int(not formal))
    for _ in range(1 + seed - group.start):
        key = gen.getrandbits(64)
    return key


def make(policy, key):
    require(policy in POLICIES, "unknown audit policy")
    if policy == "adaptive224":
        return Individual224(714, mode=policy, stream=key, teacher_steps=CUT)
    from mind225 import Individual225
    return Individual225(714, mode=policy, stream=key, teacher_steps=CUT)


def design(seed, initial):
    """One blocked pair. Restore or hold it, with a matched local exception."""
    rng = Random(f"audit225/target/{seed}")
    warm = [rng.sample(range(5), 2) for _ in range(8)]
    trials = []
    for _ in range(2):
        order = rng.sample(range(5), 5)
        trials.extend((u, order[(j+1) % 5]) for j, u in enumerate(order))
    rng.shuffle(trials)
    gates = list(SCENES) + rng.sample(SCENES, 4)
    rng.shuffle(gates)
    places = Random(f"audit225/pin/{seed}")
    noise = Random(f"audit225/noise/{seed}")
    training = [(128, initial, CLEAR)]
    script = []
    for i, (u, v) in enumerate(warm + trials):
        blocked = frozenset(s for s, (k, _) in initial.items() if k in (u, v))
        swap = {u: v, v: u}
        pair = {s: (swap.get(k, k), j) for s, (k, j) in initial.items()}
        outage = (18, initial, Shock(blocked, u))
        require(len(blocked) == 8 and Counter(k for k, _ in pair.values()) == {k: 4 for k in range(5)},
                "unbalanced swap")
        if i < 8:
            training.extend((outage, (48, pair, CLEAR), (46, initial, CLEAR)))
            continue
        sites = [places.choice([s for s in SITES212 if initial[s][0] == k]) for k in (u, v)]
        local = {s: pair[s] if s in sites else initial[s] for s in SITES212}
        w, x = noise.sample([role for role in range(5) if role not in (u, v)], 2)
        other = {w: x, x: w}
        double = {s: (other.get(k, k), key) for s, (k, key) in pair.items()}
        require(sum(item!=initial[s] for s, item in double.items()) == 16,
                "wrong simultaneous footprint")
        futures = dict(flat=[(94, initial, CLEAR)], quick=[(8, pair, CLEAR), (86, initial, CLEAR)],
                       long=[(48, pair, CLEAR), (46, initial, CLEAR)],
                       local=[(48, local, CLEAR), (46, initial, CLEAR)],
                       quick16=[(8, double, CLEAR), (86, initial, CLEAR)],
                       long16=[(48, double, CLEAR), (46, initial, CLEAR)])
        script.append((outage, futures, gates[i-8]))
    return training, script


def bits(sites):
    entries = tuple(sites)
    require(len(set(entries)) == len(entries), "duplicate station")
    return sum(1 << SITE[s] for s in entries)


def actual_mask(original, presented):
    """Recover the actual deletions without consulting the candidate's trace."""
    require(original.keys() == presented.keys(), "planner service set changed")
    hidden = []
    for site, item in original.items():
        modified = presented[site]
        require(item[0] is not None, "nonfactual service map")
        if item != modified:
            require(modified == (None, *item[1:]), "unaudited role substitution")
            hidden.append(site)
    return bits(hidden)


class Gate:
    """Read-only probe. Shadow preview actors have distinct identity."""

    def __init__(self, policy):
        self.policy = policy
        self.actor = None
        self.original = Individual221._navigate

    def wrap(self):
        def probe(a, o, d):
            if self.actor is a:
                self.observed.append(actual_mask(self.book, a.wm.service))
            return self.original(a, o, d)
        return patch.object(Individual221, "_navigate", probe)

    def advance(self, state, shock, calls, check_twins):
        a, w, witness = state
        self.actor = a
        self.book = a.wm.service.copy()
        lens = NoWorld.call(a.planning_view)
        self.observed = []
        try:
            frame, seen = witness.advance(a, w, shock, calls, check_twins)
        finally:
            self.actor = None
        t = w.t
        require(a._report222["start"] == t and a._report221["start"] == t,
                "stale trace", t)
        mask = bits(a._report222["mask"])
        require(self.observed == [mask], "declared and actual screens differ", t)
        require(dict(a._report221["lens"]) == lens and not bits(lens) & mask,
                "changed the protected local inference", t)
        hold = extra = 0
        votes = mask
        if t > CUT and self.policy != "adaptive224":
            hold = bits(a._report225["hold"])
            extra = bits(a._report225["new"])
            votes = bits(a._report225["voted"])
            require(mask == hold | votes and extra == hold & ~votes, "vote decomposition", t)
            require(not hold & ~mask and not extra & ~hold, "nested screen", t)
        if t > CUT:
            require(a.teacher222 is None and not a.network222.examples,
                    "demonstration retained", t)
        wire = PACK.pack(frame.code, mask, bits(lens), hold, extra, votes)
        return frame, wire, seen


def segment(state, program, gate, calls, count, *, twins=False):
    frames, records, seen = [], bytearray(), []
    calendar = sha256()
    for n, law, stress in program:
        calendar.update(fingerprint(law, stress)*n)
        state[1].law = law.copy()
        for _ in range(n):
            frame, packet, data = gate.advance(state, stress, calls, twins)
            records.extend(packet)
            frames.append(frame)
            if twins:
                seen.append(data)
    require(len(frames) == count, "segment duration")
    raw = dict(log=b64encode(records).decode("ascii"), physical=physical_hash(frames),
               calendar=calendar.hexdigest())
    if twins:
        raw["acute"] = sum(max(f.gaps) >= .75 for f in frames[8:48])
        raw["severe"] = sum(max(f.gaps) >= .75 for f in frames)
        raw["limit"] = sum(max(f.gaps) == 1. for f in frames)
    return raw, (seen, list(PACK.iter_unpack(records)))


def distinguish(left, right):
    a, c = left
    b, d = right
    require(len(a) == len(b) == len(c) == len(d), "branch length")
    for t, ((obs, r), (paired, s)) in enumerate(zip(a, b, strict=True)):
        require(obs == paired and c[t] == d[t], "different decisions before evidence", t)
        if r != s:
            require(r.action == s.action and r.action in (4, 5) and r.serial == s.serial
                    and r.site == s.site and r.expense == s.expense and r.after == s.after
                    and r.intake != s.intake, "difference unaccounted for", t)
            return t + 1
    return 0


def trial(seed, policy):
    key = source(seed)
    state = make(policy, key), Habitat212(seed, "pristine"), Witness()
    warm, events = design(seed, state[1].law.copy())
    gate = Gate(policy)
    rounds = []
    with (cached(), gate.wrap(), patch.object(Habitat212, "__getattribute__", NoWorld.read),
          record_calls() as calls):
        NoWorld.test(state[1])
        prefix, _ = segment(state, warm, gate, calls, CUT)
        require(state[0].t == CUT and state[0].teacher222 is None, "failed withdrawal")
        for i, (failure, futures, keep) in enumerate(events):
            stopped, _ = segment(state, [failure], gate, calls, 18)
            branches, streams, current = {}, {}, None
            for scene in SCENES:
                nxt = clone(*state)
                require(nxt[0] is not state[0] and nxt[0].network222 is not state[0].network222
                        and nxt[1] is not state[1] and nxt[2].known is not state[2].known,
                        "shared mutable branch")
                branches[scene], streams[scene] = segment(nxt, futures[scene], gate, calls,
                                                           94, twins=True)
                if scene == keep:
                    current = nxt
            first = {x + "/" + y: distinguish(streams[x], streams[y])
                     for x, y in combinations(SCENES, 2)}
            require(state[0].t == CUT+112*i+18 and current[0].t == CUT+112*(i+1),
                    "changed checkpoint")
            rounds.append(dict(block=stopped, branches=branches, first=first, keep=keep))
            state = current
    return dict(seed=seed, policy=policy, key=key, training=prefix, episodes=rounds)


def experiment(seed, lock, folder):
    dest = folder / f"{seed}.jsonl.gz"
    if not dest.exists():
        data = {policy: trial(seed, policy) for policy in POLICIES}
        first = data["adaptive224"]["training"]
        require(all(v["training"] == first for v in data.values()), "training drift")
        save_rows(dest, [dict(seed=seed, lock=lock, traces=data)])
    [row] = load_rows(dest)
    require(row["lock"] == lock and row["seed"] == seed, "old shard")
    return row


def cli():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    for key in ("pilot", "lock", "run", "quick", "sample"):
        mode.add_argument("--"+key, action="store_true")
    parser.add_argument("--folder", type=Path, default=SCRATCH)
    parser.add_argument("--pilot-policy", choices=POLICIES, default="adaptive224")
    parser.add_argument("--pilot-index", type=int, choices=range(len(DEV)), default=0)
    opts = parser.parse_args()
    if opts.pilot:
        tick = process_time()
        row = trial(DEV[opts.pilot_index], opts.pilot_policy)
        print("pilot", row["seed"], row["policy"], round(process_time()-tick, 3))
        print([(r["keep"], r["first"]["quick/long"]) for r in row["episodes"]])
        return
    if opts.lock and not PROTOCOL.exists():
        save_json(PROTOCOL, metadata())
    lock = stamp()
    print("study", lock, flush=True)
    if opts.lock:
        return
    if opts.run:
        if not DATA.exists():
            def rows():
                for i, seed in enumerate(TEST, 1):
                    yield experiment(seed, lock, opts.folder)
                    print(i, "/", len(TEST), flush=True)
            save_rows(DATA, rows())
        from audit225_check import verify
        report = verify(DATA, PROTOCOL)
        if not REPORT.exists():
            save_json(REPORT, report)
        require(report == json.loads(REPORT.read_bytes()), "changed challenge results")
    elif opts.sample:
        first = next(load_rows(DATA))
        require(first["lock"] == lock and first["seed"] == TEST.start, "trial stamp")
        for policy in POLICIES:
            require(first["traces"][policy] == trial(TEST.start, policy), "unmatched rerun", policy)
        print("first world replicated")
        return
    else:
        require(digest(DATA) == json.loads(REPORT.read_bytes())["archive"], "archive hash")
    print("audit 225 verified")


if __name__ == "__main__":
    cli()
