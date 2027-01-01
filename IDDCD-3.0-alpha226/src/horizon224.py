"""Conditional assignment experiments, with ordinary learning in isolated copies.

One action history produces its own observations. No reward, score or checkpoint
from one copy is sent to another. All paths are archived for numeric replay.
"""
from argparse import ArgumentParser
from base64 import b64encode, b64decode
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from math import fsum, nextafter
from pathlib import Path
from random import Random
from struct import Struct
from unittest.mock import patch

from audit218 import record_calls
from audit220 import NoWorld
import bench223 as prior
from calibrate221 import world
from check218 import require
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from fork223 import step
from mind223 import Individual223
from prev212 import Habitat212
from rights223 import A, D, E, P, loss
from signals221 import cached

N, FIRST, STEPS, CUT, SPLIT = 48, 62400000, 2240, 1024, 1536
HORIZONS = (12, 48, 192)
FOLLOW = HORIZONS[-1]
CASES = ("pair", "relay")
VERSIONS = (223, 224)
WIRE = Struct("<HBI")
BASE = HERE / ".runtime" / "horizon224"
LOCK = HERE / "horizon224_lock.json"
FINAL = HERE / "horizon224_v224_lock.json"


def archive(version):
    return HERE / f"horizon224_v{version}.jsonl.gz"


def plan():
    files = ("horizon224_plan.md", "horizon224.py", "horizon224_check.py",
             "fork223.py", "data219.py", "audit_check221.py", "audit221.py")
    return dict(previous=prior.lock(), files={k: digest(HERE / k) for k in files},
                first=FIRST, cases=list(CASES), count=N, steps=STEPS, cut=CUT,
                split=SPLIT, horizons=list(HORIZONS))


def bridge():
    """Bind the 224 adapter and all files that could alter the new policy."""
    from horizon224_v224 import sources
    return dict(previous=check(223), files={x: digest(HERE / x)
                 for x in (*sources, "horizon224_v224.py")})


def freeze(version):
    path, contract = (LOCK, plan) if version == 223 else (FINAL, bridge)
    if not path.exists():
        save_json(path, contract())
    return check(version)


def check(version):
    require(version in VERSIONS, "version")
    path, contract = (LOCK, plan) if version == 223 else (FINAL, bridge)
    require(json.loads(path.read_bytes()) == contract(), "frozen source mismatch", version)
    return digest(path)


def specs():
    draws = Random("IDDCD/224/horizon/2026-12")
    for seed in range(FIRST, FIRST+N):
        stream = draws.getrandbits(64)
        for scene in CASES:
            yield seed, scene, stream


def make(version, stream):
    if version == 223:
        return Individual223(714, stream=stream, teacher_steps=CUT)
    require(version == 224, "unknown policy")
    from horizon224_v224 import actor
    return actor(stream)


def pack(log):
    return b64encode(b"".join(WIRE.pack(*e) for e in log)).decode("ascii")


def unpack(text, size):
    raw = b64decode(text, validate=True)
    require(len(raw) == size*WIRE.size, "bad trajectory size")
    return list(WIRE.iter_unpack(raw))


def arms(width):
    require(width in (1,2), "unsupported ballot width")
    return ["".join(bits) for bits in product("01", repeat=width)]


def sample(events):
    """Select using only an opening time and a slate size. Zero-based action time."""
    found = set()
    for at, ids, *_ in events:
        if at > STEPS - FOLLOW:
            break
        stratum = int(at >= SPLIT)
        tags = []
        for label in (["first", "pair"] if len(ids) == 2 else ["first"]):
            if (stratum, label) not in found:
                tags.append(label)
                found.add((stratum, label))
        if tags:
            yield at, tags


def transport(u, p, target):
    """Conditional-quantile coupling. Preserve the realized draw exactly if possible."""
    require(0 <= u < 1 and 0 < p < 1 and target in ("0", "1"), "draw")
    if (u < p) == (target == "1"):
        return u
    if u < p:
        return min(nextafter(1., 0.), max(p, p + (1-p)*(u/p)))
    return min(nextafter(p, 0.), max(0., p*((u-p)/(1-p))))


def intervened(g, event, code):
    """Replace only the draws inside this one opening. Never set force/override."""
    if event is None:
        return nullcontext()
    at, ids, ps, factual, tape = event
    require(len(code) == len(ps) == len(tape), "invalid arm")
    real = g.rng.random
    cursor = iter(zip(tape, ps, code, strict=True))

    def draw():
        value = real()
        old, p, target = next(cursor)
        require(value == old, "unmatched draw", at)
        return transport(value, p, target)
    return patch.object(g.rng, "random", draw)


def event_at(g, t):
    q = g.opened
    if q is None:
        return None
    require(q["start"] == t+1 and not q["override"] and g.force is None, "override", t)
    return [t, list(q["ids"]), list(q["p"]), "".join(str(int(x)) for x in q["z"]),
            list(q["draws"])]


def branch_credit(g, version, tick, at):
    require(g.force is None, "unauthorized intervention")
    if version == 223:
        q = g.last_settlement
        require(tick == 12 and q["start"] == at+1 and not q["override"], "settlement")
        return dict(credit=list(q["credit"]))
    from horizon224_v224 import record
    return record(g, tick, at)


def roll(actor, env, line, calls, tally, version, event=None, code=None):
    at = actor.t
    horizon = FOLLOW if event is not None else STEPS
    log, events, losses = [], [], []
    g = actor.network222
    require(env.t == at and at+horizon <= STEPS, "bad starting state")
    info = {}
    feedback = sha256()
    if version == 224:
        from horizon224_v224 import updates
    for j in range(horizon):
        t = at+j
        ctx = intervened(g, event, code) if j == 0 else nullcontext()
        with ctx:
            log.append(step(actor, env, line[t], calls, tally))
        tr = g.trace
        require(tr["step"] == t+1 and len(tr["rights"]) <= 20 and all(
            mask&E and (not mask&D or mask&P) and (not mask&P or mask&A)
            for uid, mask in tr["rights"]), "invalid permission", t)
        losses.append(loss(env.gaps))
        if version == 224 and event is not None:
            update = updates(g)
            if update:
                feedback.update((jsonline([j, update])+"\n").encode())
        opening = event_at(g, t)
        if opening:
            events.append(opening)
        if event is not None:
            if j == 0:
                require(opening and opening[:3] == event[:3] and opening[3] == code,
                        "wrong first slate or assignment", at)
            if j == 11 or (j == 47 and version == 224):
                info[str(j+1)] = branch_credit(g, version, j+1, at)
    cuts = HORIZONS if event is not None else [STEPS]
    return dict(log=pack(log), events=events, credit=info, updates=feedback.hexdigest(),
                means=[fsum(losses[:h])/h for h in cuts])


def run(spec, version):
    seed, scene, stream = spec
    tally = Counter()
    forks = []
    with cached(), record_calls() as calls, patch.object(Habitat212, "__getattribute__", NoWorld.read):
        w, parts = world(seed, scene, STEPS)
        NoWorld.test(w)
        line = [x for x in parts for _ in range(x.count)]
        factual = roll(make(version, stream), w, line, calls, tally, version)
        known = unpack(factual["log"], STEPS)
        windows = {q[0]: q for q in factual["events"]}
        todo = dict(sample(factual["events"]))
        # Retrace in a new instance. Branching is allowed only from an action boundary.
        actor = make(version, stream)
        w, parts = world(seed, scene, STEPS)
        line = [x for x in parts for _ in range(x.count)]
        for t, part in enumerate(line):
            if t in todo:
                event = windows[t]
                require(actor.t == t and actor.network222.block is None and
                        max(w.gaps) < .75 and actor.teacher222 is None, "bad checkpoint")
                pool = {}
                for code in arms(len(event[1])):
                    # Only the immutable offline sensory corpus is shared.
                    a, v = deepcopy((actor,w), {id(actor.port.bank): actor.port.bank})
                    require(a.network222.rng is not actor.network222.rng, "shared draw source")
                    pool[code] = roll(a, v, line, calls, tally, version, event, code)
                if version == 224:
                    from horizon224_v224 import congruence
                    congruence(pool)
                original = pool[event[3]]
                require(unpack(original["log"], FOLLOW) == known[t:t+FOLLOW] and
                        original["events"] == [q for q in factual["events"] if t <= q[0] < t+FOLLOW],
                        "factual arm mismatch")
                forks.append(dict(at=t, tags=todo[t], paths=pool))
            got = step(actor, w, part, calls, tally)
            require(got == known[t] and event_at(actor.network222, t) == windows.get(t),
                    "factual history changed", t)
    return dict(version=version, seed=seed, scene=scene, stream=stream, path=factual,
                forks=forks, routes=dict(tally))


def execute(version, root=BASE, output=None):
    lock = check(version)
    files = []
    for i, spec in enumerate(specs(), 1):
        key = root / f"{lock[:12]}-{spec[0]}-{spec[1]}.jsonl.gz"
        if not key.exists():
            save_rows(key, [dict(run(spec, version), lock=lock)])
        row, = load_rows(key)
        require((row["seed"], row["scene"], row["stream"]) == spec and
                row["version"] == version and row["lock"] == lock, "bad cached row")
        files.append(key)
        if i == 1 or i % 8 == 0:
            print(i, N*len(CASES), version, key.name, flush=True)
    require(check(version) == lock, "changed during experiment")
    path = output or archive(version)
    save_rows(path, (next(load_rows(k)) for k in files))
    print(digest(path))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("test", "freeze", "run", "replay"))
    p.add_argument("version", type=int, choices=VERSIONS)
    p.add_argument("--folder", type=Path, default=BASE)
    p.add_argument("--out", type=Path)
    opt = p.parse_args()
    if opt.action == "test":
        for index, c in enumerate(CASES):
            row = run((62409910+index, c, 735+index), opt.version)
            save_rows(opt.folder / f"dev{opt.version}-{index}.gz", [row])
            print(c, len(row["forks"]), row["routes"], flush=True)
    elif opt.action == "freeze":
        print(freeze(opt.version))
    elif opt.action == "replay":
        lock = check(opt.version)
        target = next(load_rows(archive(opt.version)))
        require(dict(run(next(specs()), opt.version), lock=lock) == target, "reproduction failed")
        print("First trajectory and every follow-up reproduced", opt.version)
    else:
        execute(opt.version, opt.folder, opt.out)
