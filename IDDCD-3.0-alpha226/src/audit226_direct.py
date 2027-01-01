"""First-world continuity check. No forks, planner probes or decoder cache.

Recreate each scheduled continuation as one uninterrupted actor. The integer
calendar is read by the external replay loop only. Every command, charged
operation and logged shield is compared before any feedback is received.
"""
from argparse import ArgumentParser
import gzip
import json
from random import Random

from audit219 import Shock, settle
from audit226_check import MAIN, BASE, TIMER, ROOT, calendar, unpack
from audit_check221 import ensure, signature, step
from mind225 import Individual225
from mind226 import Individual226
from prev212 import Habitat212, SITES212
from rival225 import Rival225

SLOTS = {s: i for i, s in enumerate(SITES212)}


def bits(sites):
    return sum(1 << SLOTS[s] for s in sites)


def uninterrupted(seed, key, arm, history):
    if arm == TIMER:
        actor = Rival225(714, rule="timer", stream=key, teacher_steps=1024)
    else:
        actor = (Individual226 if arm == MAIN else Individual225)(
            714, mode=arm, stream=key, teacher_steps=1024)
    world = Habitat212(seed, "pristine")
    plant, training, events = calendar(seed)
    schedule = list(training)
    archive = list(unpack(history["training"], 1024, False))
    for (block, futures, chosen), record in zip(events, history["episodes"], strict=True):
        ensure(chosen == record["keep"], "wrong continuation")
        schedule.extend(block)
        schedule.extend(futures[chosen])
        archive.extend(unpack(record["block"], 18, arm == MAIN))
        archive.extend(unpack(record["output"][arm]["paths"][chosen], 94, arm == MAIN))
    plant.schedules[0] = schedule
    state = plant.root
    for n, ((uses, closed, pressure), recorded) in enumerate(zip(schedule, archive, strict=True)):
        world.law = {s: (uses[k], plant.button[k]-4) for s, k in SLOTS.items()}
        shock = Shock(frozenset(s for s, k in SLOTS.items() if closed >> k & 1),
                      None if pressure == 5 else pressure)
        count = actor.queries215
        action = actor.decide(world.public, world.gaps)
        tokens = actor.last["tokens"]
        path = ("normal", "familiar", "direct").index(actor.last["route"])
        code = (action + tokens*8 + (actor.queries215-count)*4096 +
                actor._view["started"]*8192 + actor.last["calls"]*16384 +
                path*32768 + len(actor.refs)*131072)
        hidden = bits(actor._report222["mask"])
        layer = (0, 0, hidden)
        temporal = (0,)*5
        if n >= 1024 and arm != TIMER:
            layer = tuple(bits(actor._report225[k]) for k in ("hold", "new", "voted"))
        if n >= 1024 and arm == MAIN:
            p = actor._report226
            temporal = tuple(bits(p[k]) for k in ("before", "released", "legacy", "proposed"))
            temporal += (p["rights"],)
            ensure((p["source"] == "program") == bool(p["rights"] & 8), "source mismatch")
        ensure((code, hidden, bits(actor._lens221), *layer, *temporal) == recorded,
               "changed direct decision", arm, n+1)
        r = settle(world, action, tokens, shock)[0]
        actor.receive(r)
        state, served, fill, fee = step(plant, 0, n, state, action, tokens)
        ensure((state[0], state[1], fill, fee) ==
               (SLOTS[world.site], r.gaps, sum(r.intake), r.expense[0])
               and (served < 0 or r.intake[served] > 0)
               and world.t == actor.t == n+1, "physical disagreement", arm, n+1)
    ensure(len(schedule) == 2144, "missing steps")
    return len(schedule)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=type(ROOT), default=ROOT / "audit226.jsonl.gz")
    args = parser.parse_args()
    with gzip.open(args.archive, "rt", encoding="utf8") as fp:
        row = json.loads(next(fp))
    key = Random(32689991).getrandbits(64)
    ensure(row["seed"] == 32680000 and row["key"] == key
           and row["lock"] == signature(ROOT / "audit226_lock.json"), "wrong subject")
    total = sum(uninterrupted(row["seed"], key, arm, row["history"][arm])
                for arm in (TIMER, BASE, MAIN))
    print(total, "consecutive decisions matched without forks or probes")


if __name__ == "__main__":
    main()
