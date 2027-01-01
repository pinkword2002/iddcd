"""Post-lock representation counterexample, separate from registered evaluation.

A scripted legal path in the frozen training curriculum on a pilot world.
The path planner is an analyst's fixture, never a benchmark policy or input.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict, deque
from pathlib import Path
import json

from audit219 import settle
from audit222 import curriculum
from audit_check222 import regenerate, replay, WORLD, TESTS
from data219 import HERE, load_rows
from network222 import ChangeMemory, FAR, FEATURES, Network222, covers
from prev212 import Habitat212, SITES212
from rival222 import Teacher222
from world213 import World213


def route(graph, start, goal):
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        place, path = queue.popleft()
        if place == goal:
            return path
        for cmd, nxt in enumerate(graph[place], 1):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, [*path, cmd]))
    raise AssertionError("unexpected disconnected map")


def collision(seed=32299000):
    world = Habitat212(seed, "pristine")
    observer, teacher, memory = World213(), Teacher222(), ChangeMemory()
    first = world.law.copy()
    training, _ = curriculum(seed, first)
    calendar = [(law, shock) for n, law, shock in training for _ in range(n)]
    u = training[1][2].pressure
    v = next(training[2][1][s][0] for s in SITES212 if first[s][0] == u)
    a, c = [s for s in SITES212 if first[s][0] == v][:2]
    b, d, e, f = [s for s in SITES212 if first[s][0] == u]
    # Five observations during the first full swap of roles u, v. Four
    # renewed contradictions after its reversal, with one intervening new site.
    visits = [(148, a), (159, c), (170, d), (181, e), (192, f),
              (208, c), (219, b), (230, d), (252, e), (274, f)]
    commands = []
    place = world.site
    for tick, site in visits:
        path = route(world.edges, place, site)
        if len(path) >= tick-len(commands):
            raise AssertionError("cannot reach next station")
        commands.extend(path)
        commands.extend([0]*(tick-1-len(commands)))
        commands.append(4+first[site][1])
        place = site
    commands.extend([0]*(288-len(commands)))
    log = []
    for t, cmd in enumerate(commands, 1):
        world.law, shock = calendar[t-1]
        packet = world.public
        old = observer.service.get(packet.site, (None,))[0]
        receipt = settle(world, cmd, 0, shock)[0]
        observer.learn(packet, receipt, {})
        fresh = None
        if any(receipt.intake):
            fresh = observer.service[packet.site][0]
            teacher.observe(t, packet.site, old, fresh)
            log.append((t, packet.site))
        memory.observe(t, old if fresh is not None else None, fresh)
    if log != visits:
        raise AssertionError("unexpected receipt")
    book = observer.service
    examples = [memory.encode(288, book[s]) for s in (a, b)]
    labels = [int(s in teacher.mask(288, book)) for s in (a, b)]
    wrong = [int(world.law[s][0] != book[s][0]) for s in (a, b)]
    if examples[0] != examples[1] or labels != wrong or labels != [1, 0]:
        raise AssertionError((examples, labels, wrong))
    for j in range(len(FEATURES)):
        for k in range(FAR+1):
            for le in (0, 1):
                clause = (((j, k, le),),)
                if covers(clause, examples[0]) != covers(clause, examples[1]):
                    raise AssertionError("distinguishing predicate")
    return {"tick": 288, "role": u, "ages": [288-1-book[s][2] for s in (a, b)],
            "alarm": [teacher.begin[u], teacher.end[u]], "features": list(examples[0]),
            "teacher": labels, "stale": wrong, "tests": len(FEATURES)*2*(FAR+1)}


def duplicate_support():
    """A scoring-unit construction, not a behavioral trajectory or incidence estimate.

    Two labels of origin, one literal rule, the exact same personal grades.
    Both nodes already exist. No assumptions about natural generation frequency.
    """
    net = Network222("adaptive222")
    rule = (((0, 15, 1),),)
    vector = (14, 65, 14, 14, 65, 14, 3, 1, 1, 1, 1)
    for src, kind in enumerate(("generated", "external")):
        node = net._add(0, src, 1, rule, kind)
        for t, result in enumerate((1, 1, 0, 1, 0), 1):
            node.see(t, t, vector, result, False)
    active = net.eligible()
    if len(active) != 2:
        raise AssertionError("missing paired nodes")
    votes = [net.evaluate(vector, batch) for batch in (active[:1], active[1:], active)]
    if [v[0] for v in votes] != [False, False, True]:
        raise AssertionError("no vote amplification")
    return {"margins": [v[2] for v in votes], "suspend": [v[0] for v in votes]}


def conflicts(trace):
    """Rebuild active intervals independently from paid receipts.

    A per-batch bound even allows the classifier to change between demonstrations.
    Records with different real-valued yields nevertheless use the same 11 inputs.
    """
    active, until = [0]*5, [0]*5
    book, memory = {}, ChangeMemory()
    counts = Counter()
    for t, (place, need, _, _) in enumerate(trace, 1):
        previous = book.get(place)
        old = previous[0] if previous else None
        if need < 0:
            memory.observe(t, None, None)
        else:
            if previous:
                stamp = previous[2]+1
                if old != need:
                    for k in (old, need):
                        active[k] = active[k] if t < until[k] and stamp < active[k] else t
                        until[k] = t+24
                elif t < until[need] and stamp < active[need]:
                    until[need] = min(until[need], t+6)
            book[place] = need, None, t-1, None
            memory.observe(t, old, need)
        if t % 4 or not memory.recent:
            continue
        counts["teacher_calls"] += 1
        counts["teacher_labels"] += len(book)
        labels = defaultdict(lambda: [0, 0])
        for record in book.values():
            role, _, index, _ = record
            y = int(t < until[role] and index+1 < active[role])
            labels[memory.encode(t, record)][y] += 1
            counts["positive"] += y
        mixed = [row for row in labels.values() if min(row)]
        counts["conflicting_batches"] += bool(mixed)
        counts["impossible_labels"] += sum(min(row) for row in mixed)
    counts["worlds_with_conflict"] += counts["conflicting_batches"] > 0
    return counts


def empirical(path):
    """Check how often the constructed obstruction appeared in collected batches."""
    counts = Counter()
    by_seed = {}
    for row in load_rows(path):
        if row["arm"] == "adaptive222":
            cal = regenerate(row["seed"])
            _, trace = replay(cal, "train", row["train"], cal.root, [])
            n = conflicts(trace)
            for key in ("teacher_calls", "teacher_labels"):
                if n[key] != row["train"]["meter"][key]:
                    raise AssertionError((row["seed"], key))
            counts.update(n)
        if row["arm"] in ("adaptive222", "native222"):
            by_seed.setdefault(row["seed"], {}).update(row["paths"])
    if sorted(by_seed) != list(WORLD):
        raise AssertionError("unexpected cohort")
    for paths in by_seed.values():
        for scene in TESTS:
            off, native = [paths[name]["test"][scene] for name in ("silent", "native222")]
            counts["paired_paths"] += 1
            counts["same_behavior"] += off["ledger"] == native["ledger"]
    return dict(counts)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--root", type=Path, default=HERE)
    parser.add_argument("--archive", action="store_true")
    args = parser.parse_args()
    result = {"scripted": collision(), "unit": duplicate_support()}
    if args.archive:
        result["observed"] = empirical(args.root/"audit222.jsonl.gz")
    print(json.dumps(result, sort_keys=True))
