"""Continuity check on the first archived world.

Take only the predefined continuation from each fork. No clones, alternative
futures, cached signal decoder, patched methods or simulator access probes run
on this path. Compare every recorded field and the independent physics ledger.
This is a deterministic implementation check, not an additional statistical test.
"""
from base64 import b64decode
import gzip
import json
from pathlib import Path
from random import Random

from audit219 import Shock, settle
from audit225_check import WIRE, calendar, realized
from audit_check221 import ensure, signature, step
from mind224 import Individual224
from mind225 import Individual225
from prev212 import Habitat212, SITES212

ROOT = Path(__file__).resolve().parent
SLOT = {s: i for i, s in enumerate(SITES212)}
ORDER = ("release225", "nohold225", "adaptive225", "adaptive224")


def bitmap(sites):
    return sum(1 << SLOT[k] for k in sites)


def uninterrupted(seed, key, name, record):
    model = Individual224 if name == "adaptive224" else Individual225
    actor = model(714, mode=name, stream=key, teacher_steps=1024)
    world = Habitat212(seed, "pristine")
    cal, prior, events = calendar(seed)
    schedule = list(prior)
    for _, halt, cases, carry in events:
        schedule.extend(halt)
        schedule.extend(cases[carry])
    cal.schedules[0] = schedule
    state = cal.root
    wires = list(WIRE.iter_unpack(b64decode(record["training"]["log"], validate=True)))
    wires.extend(realized(record))
    ensure(len(wires) == 2144 and record["key"] == key, "subject mismatch", name)
    for n, ((roles, denied, pressure), packet) in enumerate(zip(schedule, wires, strict=True)):
        world.law = {s: (roles[i], cal.button[i]-4) for s, i in SLOT.items()}
        shock = Shock(frozenset(s for s, k in SLOT.items() if denied >> k & 1),
                      None if pressure == 5 else pressure)
        before = actor.queries215
        action = actor.decide(world.public, world.gaps)
        tokens = actor.last["tokens"]
        route = ("normal", "familiar", "direct").index(actor.last["route"])
        code = (action + tokens*8 + (actor.queries215-before)*4096 +
                actor._view["started"]*8192 + actor.last["calls"]*16384 +
                route*32768 + len(actor.refs)*131072)
        mask = bitmap(actor._report222["mask"])
        detail = actor._report225 if n >= 1024 and model is Individual225 else None
        parts = tuple(bitmap(detail[k]) for k in ("hold","new","voted")) if detail else (0,0,mask)
        ensure((code, mask, bitmap(actor._lens221), *parts) == packet,
               "decision changed on unbranched path", name, n+1)
        receipt, _, _ = settle(world, action, tokens, shock)
        actor.receive(receipt)
        state, served, fill, fee = step(cal, 0, n, state, action, tokens)
        ensure((state[0], state[1], fill, fee) ==
               (SLOT[world.site], receipt.gaps, sum(receipt.intake), receipt.expense[0])
               and (served < 0 or receipt.intake[served] > 0) and actor.t == world.t == n+1,
               "changed physical path", name, n+1)
    return len(wires)


def main():
    archive = ROOT/"audit225.jsonl.gz"
    with gzip.open(archive, "rt", encoding="utf8") as stream:
        first = json.loads(next(stream))
    ensure(first["seed"] == 32580000 and first["lock"] == signature(ROOT/"audit225_lock.json"),
           "archive mismatch")
    key = Random(32589991).getrandbits(64)
    steps = sum(uninterrupted(first["seed"], key, name, first["traces"][name])
                for name in ORDER)
    print(steps, "decisions reproduced without alternative futures or patches")


if __name__ == "__main__":
    main()
