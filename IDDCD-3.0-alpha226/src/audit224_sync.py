"""Additional, separately pinned random-coupling stress test on a new cohort."""
from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

import audit224 as prior
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from mind224 import Individual224

require = prior.require
FORMAL, DEV = range(42410000, 42410048), range(42419100, 42419116)
COIN, DRAW, REPS = 42419000, 42419002, 50000
PLAN = "a6a6b123c575df787fb8d4db171cfa3525d7e24966f337b4eecfa023e2e380d5"
MODEL = "afacf0139febe31211e193dfb9d9d1aefbcb969ed0461cd40681c399d1821d2f"
LOCK, DATA, OUTPUT = "audit224_sync_lock.json", "audit224_sync.jsonl.gz", "audit224_sync.json"
MODES, ARMS = ("ordered", "paired"), ("full", "restrict")


def specification():
    require(prior.stamp() == MODEL and digest(HERE/"audit224_sync_plan.md") == PLAN,
            "candidate or supplemental plan modified")
    scripts = ("audit224_sync_plan.md", "audit224_sync.py", "audit224_sync_check.py",
               "test_audit224_sync.py")
    return dict(model=MODEL, scripts={f: digest(HERE/f) for f in scripts}, seeds=list(FORMAL),
                coin=COIN, draw=DRAW, replicates=REPS, protocols=list(MODES), arms=list(ARMS))


def stamp():
    require(json.loads((HERE/LOCK).read_bytes()) == specification(), "changed assignment protocol")
    return digest(HERE/LOCK)


def allocation(seed):
    require(seed in FORMAL or seed in DEV, "out of range")
    rng = Random(COIN + (seed in DEV))
    for _ in range(seed - (DEV.start if seed in DEV else FORMAL.start) + 1):
        stream = rng.getrandbits(64)
    return stream


def stable(p):
    return [p.source, p.sign, sorted(sorted(cell) for cell in p.clauses)]


def draw(stream, serial, structure=None):
    """Assignment values depend only on a subject stream and present event descriptors."""
    scope = "slate" if structure is None else "right/"+jsonline(structure)
    return Random(f"224/sync/{stream}/{serial}/{scope}").random()


class SinglePass:
    def __init__(self, values):
        self.values = values
        self.idx = 0

    def random(self):
        if self.idx >= len(self.values):
            raise RuntimeError("unexpected draw")
        self.idx += 1
        v = self.values[self.idx-1]
        return v() if callable(v) else v


@contextmanager
def instrument(net, stream, mode):
    """The observer cannot see future actions, station labels or the environment."""
    events = []
    propose, grant = net._offers, net._open

    def nominate(t, book, lens, high):
        if mode == "ordered":
            return propose(t, book, lens, high)
        source = SinglePass([lambda: draw(stream, t+1)])
        with patch.object(net, "selector", source):
            outcome = propose(t, book, lens, high)
        require(source.idx == int(net.shortlist is not None), "nomination clock")
        return outcome

    def authorize(t, gaps, offers):
        roster = [[-r[1], stable(net.nodes[-r[1]])] for r in offers]
        require(t == net.now and len({jsonline(z) for i, z in roster}) == len(offers),
                "identity or clock clash")
        if mode == "ordered":
            grant(t, gaps, offers)
        else:
            source = SinglePass([draw(stream, t+1, key) for uid, key in roster])
            with patch.object(net, "rng", source):
                grant(t, gaps, offers)
            require(source.idx == len(offers), "votes clock")
        item = net.opened
        require(item["start"] == t+1 and not item["override"] and
                [uid for uid, key in roster] == list(item["ids"]), "changed offers")
        decision = item["slate"]
        gates = None if not decision else list(decision[1:4])
        terms = [[i, key, p, x, z] for (i, key), p, x, z in zip(
            roster, item["p"], item["draws"], item["z"], strict=True)]
        events.append([t+1, gates, terms])

    require(mode in MODES, "unknown coupling")
    with patch.object(net, "_offers", nominate), patch.object(net, "_open", authorize):
        yield events


def state_id(rng):
    return sha256(repr(rng.getstate()).encode("ascii")).hexdigest()


def trial(seed, bare=False):
    stream = allocation(seed)
    person = Individual224(714, stream=stream, teacher_steps=1024)
    world = prior.Habitat212(seed, "pristine")
    training, tests, pressure = prior.schedule(seed, world.law.copy())
    parent = person, world, prior.Observer()
    paths = {}
    with prior.cached(), patch.object(prior.Habitat212, "__getattribute__",
                                      prior.NoWorld.read), prior.record_calls() as calls:
        prior.NoWorld.test(world)
        prefix, _ = prior.path(parent, training, calls)
        cards = prior.roster(person)
        chosen = prior.strong(cards)
        cut = prefix["meter"]
        require(not cut["external_votes"], "early treatment")
        for mode in MODES if not bare else ("ordered",):
            paths[mode] = {}
            for arm in ARMS:
                fork = prior.clone(*parent)
                actor, _, observer = fork
                observer.group = arm
                observer.selected = {c["uid"]: c for c in chosen}
                if arm == "restrict":
                    for c in chosen:
                        prior.NoWorld.call(actor.ceiling223, c["uid"], c["cap"] & ~prior.D)
                        require(actor.network222.profile[c["uid"]]["cap"] == c["cap"] & ~prior.D,
                                "mis-scoped restriction")
                net = actor.network222
                if bare:
                    details, _ = prior.path(fork, tests["flip"], calls, pressure, cut)
                else:
                    with instrument(net, stream, mode) as events:
                        details, _ = prior.path(fork, tests["flip"], calls, pressure, cut)
                        require(len(events) == net.meter["starts"], "unrecorded window")
                        details["events"] = events
                details["state"] = [state_id(net.selector), state_id(net.rng)]
                paths[mode][arm] = details
        require(person.t == 1024 and prior.meter(person) == cut and prior.roster(person) == cards,
                "shared training state changed")
    return dict(seed=seed, stream=stream, prefix=prefix, cards=cards,
                selected=[c["uid"] for c in chosen], paths=paths)


def outcome(paths):
    full, off = (paths[k] for k in ARMS)
    vote = full["ballots"][0][0] if full["ballots"] else None
    cmd = next((i for i, (x, y) in enumerate(zip(full["actions"], off["actions"], strict=True), 1025)
                if x & 7 != y & 7), None)
    counts = [round(1216*q["stats"]["S"]) for q in (full, off)]

    def map_draws(path):
        bank = {}
        for n, gate, terms in path["events"]:
            if gate:
                bank[n, "slate"] = gate[1]
            for _, expression, p, x, permission in terms:
                bank[n, jsonline(expression)] = x
        return bank

    old, limited = map_draws(full), map_draws(off)
    joint = old.keys() & limited.keys()
    right = {k for k in joint if k[1] != "slate"}
    slate = joint-right
    def status(keys):
        return [len(keys), sum(old[k] == limited[k] for k in keys)]
    return dict(severe=counts, difference=counts[0]-counts[1], vote=vote, command=cmd,
                earlier=cmd is not None and (vote is None or cmd < vote),
                slate=status(slate), right=status(right),
                prior_slate=status({k for k in slate if cmd is None or k[0] <= cmd}),
                prior_right=status({k for k in right if cmd is None or k[0] <= cmd}))


def analyze(rows):
    table = []
    rows = iter(rows)
    for seed in FORMAL:
        record = next(rows)
        require(record["seed"] == seed and record["stream"] == allocation(seed), "wrong record")
        info = {k: outcome(v) for k, v in record["paths"].items()}
        for k in ("slate", "right"):
            total, same = info["paired"][k]
            require(total == same, "different aligned draws")
        table.append(dict(seed=seed, size=len(record["selected"]), **info))
    require(next(rows, None) is None, "unexpected seed")
    seq, sync = [[q[method]["difference"] for q in table] for method in MODES]
    change = [v-u for u, v in zip(seq, sync, strict=True)]
    indices = prior.resamples(len(FORMAL), DRAW, REPS)
    tests = {label: prior.effect(values, indices, 3, scale=1216)
             for label, values in zip((*MODES, "change"), (seq, sync, change), strict=True)}
    summary = {}
    for key in MODES:
        values = [q[key] for q in table]
        summary[key] = dict(S=[fmean(r["severe"][j] for r in values)/1216 for j in range(2)],
                            voted=sum(q["vote"] is not None for q in values),
                            changes=sum(q["command"] is not None for q in values),
                            earlier=sum(q["earlier"] for q in values),
                            **{name: [sum(q[name][j] for q in values) for j in range(2)]
                               for name in ("slate", "right", "prior_slate", "prior_right")})
    same = sum(x*y > 0 for x, y in zip(seq, sync, strict=True))
    reverse = sum(x*y < 0 for x, y in zip(seq, sync, strict=True))
    return dict(rows=table, tests=tests, summary=summary, steps=len(FORMAL)*(1024+1216*4),
                same=same, opposite=reverse, tied=len(FORMAL)-same-reverse)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--root", type=Path, default=HERE)
    options = cli.add_mutually_exclusive_group()
    options.add_argument("--lock", action="store_true")
    options.add_argument("--run", action="store_true")
    opt = cli.parse_args()
    if opt.lock:
        require(not (HERE/LOCK).exists(), "manifest already exists")
        save_json(HERE/LOCK, specification())
    else:
        marker = stamp()
        archive, output = opt.root/DATA, opt.root/OUTPUT
        if opt.run:
            require(not archive.exists() and not output.exists(), "new directory required")
            def simulate():
                for i, seed in enumerate(FORMAL, 1):
                    yield trial(seed)
                    if i == 1 or not i % 4:
                        print(i, "synchronized and sequential pairs", flush=True)
            save_rows(archive, simulate())
        answer = analyze(load_rows(archive))
        require(marker == stamp(), "study changed")
        report = dict(lock=marker, raw=digest(archive), results=answer)
        if opt.run:
            save_json(output, report)
        else:
            saved = json.loads(output.read_bytes())
            require(report == saved, "changed report")
        print(answer["tests"], answer["summary"], flush=True)
