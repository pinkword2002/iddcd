"""Post-hoc mechanistic trace on every pre-vote command divergence.

All histories are independently rerun from the respective original seed.
In an extra pre-command copy, mute external votes for that decision. Obtain
a planned command only. No additional experiment outcome enters the data.
"""
from argparse import ArgumentParser
import json
from pathlib import Path
from unittest.mock import patch

import audit224 as a
from audit221 import SITE
from audit_check221 import matching, signature
from data219 import load_rows, save_json

HERE = Path(__file__).resolve().parent
TRACE = "audit224_trace.json"


def boundary(subject, world, witness, calls):
    """Unexecuted request on an isolated copy at the action boundary."""
    actor, env, ledger = a.clone(subject, world, witness)
    a.NoWorld.call(actor.disable_external_votes)
    calls.clear()
    choice = a.NoWorld.call(actor.decide, env.public, env.gaps)
    a.require(actor.t == env.t and actor.pending is not None, "unexpected settlement")
    a.require(not any(v for _, votes, _ in actor._report222["decisions"] for v in votes[2:]),
              "vote under muting")
    return choice


def follow(state, kind, periods, calls, chosen, archive, final):
    person, world, witness = a.clone(*state)
    witness.group = kind
    witness.selected = {card["uid"]: card for card in chosen}
    if kind == "restrict":
        for row in chosen:
            a.NoWorld.call(person.ceiling223, row["uid"], row["cap"] & ~a.D)
    frames = []
    command = None
    menu = None
    for n, law, shock in periods:
        world.law = law
        for _ in range(n):
            if world.t+1 == final:
                command = boundary(person, world, witness, calls)
            item, _ = witness.advance(person, world, shock, calls, False)
            idx = len(frames)
            a.require(item.code == archive["actions"][idx] and not witness.ballots,
                      "action mismatch or strong vote", kind, idx)
            net = person.network222
            proposal = net.trace["opened"]
            if proposal:
                menu = dict(start=proposal["start"], ids=list(proposal["ids"]),
                            enabled=list(proposal["z"]), veto=proposal["guard"])
            if net.trace["current"] is None:
                menu = None
            else:
                a.require(menu and menu["start"] == net.trace["current"], "untraceable slate")
            effect = person._report222
            mask = sorted(SITE[v] for v in effect["mask"])
            voters = sorted({v for _, votes, _ in effect["decisions"] for v in votes[2:] if v})
            a.require(not set(voters) & witness.selected.keys(), "prior strong vote")
            frames.append(dict(step=world.t, menu=menu, voters=voters, mask=mask, action=item.code & 7))
            if world.t == final:
                return frames, command
    raise ValueError("missing first command")


def case(item, raw):
    seed, scene = item["seed"], item["scene"]
    final = item["command"]
    a.require(item["command_before_vote"] and raw["seed"] == seed and raw["arm"] == "full",
              "post-hoc population")
    person = a.create(seed, "full")
    world, observer = a.Habitat212(seed, "pristine"), a.Observer()
    state = person, world, observer
    training, tests, _ = a.schedule(seed, world.law.copy())
    with a.cached(), patch.object(a.Habitat212, "__getattribute__", a.NoWorld.read), a.record_calls() as calls:
        a.NoWorld.test(world)
        warm, _ = a.path(state, training, calls)
        matching(warm, raw["train"])
        chosen = a.strong(a.roster(person))
        matching([q["uid"] for q in chosen], raw["selected"])
        paths = raw["forks"]
        main = paths["full"]["scenes"][scene]
        comparison = paths["restrict"]["scenes"][scene]
        full, first = follow(state, "full", tests[scene], calls, chosen, main, final)
        weaker, second = follow(state, "restrict", tests[scene], calls, chosen, comparison, final)
        a.require(person.t == a.LEARN and not observer.ballots and not observer.forecasts,
                  "copy changed parent")
    def difference(key):
        for i, (x, y) in enumerate(zip(full, weaker, strict=True)):
            if x[key] != y[key]:
                return [i+a.LEARN+1, x[key], y[key]]
        return None
    timing = {k: difference(k) for k in ("menu", "voters", "mask", "action")}
    a.require(timing["action"][0] == final and (not item["vote"] or item["vote"] > final),
              "case selection mismatch")
    return dict(seed=seed, scene=scene, strong=raw["selected"], first_effective=item["vote"],
                differences=timing, full=full[-1], restricted=weaker[-1], mute_request=[first, second],
                settled_in_replay=a.LEARN+2*len(full))


def study(root):
    marker = a.stamp()
    source = json.loads((root/"audit224_scope.json").read_bytes())
    matching(signature(root/a.DATA), source["source"])
    chosen = [item for item in source["observations"] if item["command_before_vote"]]
    selected = {item["seed"] for item in chosen}
    raw = {q["seed"]: q for q in load_rows(root/a.DATA) if q["seed"] in selected and q["arm"] == "full"}
    records = [case(item, raw[item["seed"]]) for item in chosen]
    totals = dict(cases=len(records), replay=sum(q["settled_in_replay"] for q in records),
                  plans=2*len(records), muted_equal=sum(q["mute_request"][0] == q["mute_request"][1]
                                                       for q in records))
    return dict(controller=marker, script=signature(HERE/"audit224_trace.py"),
                scope=signature(root/"audit224_scope.json"), records=records, totals=totals)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--root", type=Path, default=HERE)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    target = args.root/TRACE
    output = study(args.root)
    if args.write:
        a.require(not target.exists(), "existing trace")
        save_json(target, output)
    else:
        matching(output, json.loads(target.read_bytes()))
    print(output["totals"])
