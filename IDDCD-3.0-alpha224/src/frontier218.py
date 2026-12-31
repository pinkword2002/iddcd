"""Read-only price sensitivity at frozen Alpha 218 decisions. Standard library only."""
from argparse import ArgumentParser
from collections import Counter, deque
from hashlib import sha256
import json
from math import exp, isclose, log
from pathlib import Path
from random import Random


SOURCE = Path(__file__).resolve().with_name("value218.jsonl")
SCENES = ("clean", "switch", "burst", "outage", "patch")
STEPS, HORIZON = 1024, 12


def require(ok, *detail):
    if not ok:
        raise ValueError(detail)


def routes(edges, origin):
    """Six popped sites, ascending move order. The final exploration edge is unknown."""
    queue = deque([(origin, ())])
    seen, paths, frontier = {origin}, {}, None
    while queue and len(paths) < 6:
        site, path = queue.popleft()
        paths[site] = path
        for move in (1, 2, 3):
            dest = edges.get((site, move))
            if dest is None:
                if frontier is None:
                    frontier = path + (move,)
            elif dest not in seen:
                seen.add(dest)
                queue.append((dest, path + (move,)))
    return paths, frontier


def quote(z, distance, planned):
    """Only change the planned length in the extra-distance term, before learning."""
    extra = max(0, distance - planned)
    route_price = z["price"] * (z["relative"] + .5 * extra)
    cost = route_price + z["reserve"]
    prior = z["gain"] - cost
    logit = log(.24 / .76) + max(-4., min(4., 60. * prior))
    p0 = min(.90, max(.10, 1. / (1. + exp(-logit))))
    return dict(extra=extra, route_price=route_price, opportunity=cost,
                high_cost=cost > .005, prior=prior, p0=p0)


def entries(row):
    h = row["history"]
    actions, sites = h["actions"], h["sites"]
    require(len(actions) == len(sites) == len(h["high"]) == len(h["checks"]) == STEPS
            and set(h["high"]) <= set("01") and set(actions) <= set("0123456")
            and all(type(s) is int and 0 <= s < 20 for s in sites), "invalid history")
    expected = [t["start"] for t in row["trials"] if t["start"] + HORIZON - 1 <= STEPS]
    require(expected == sorted(set(expected)) == [q["start"] for q in row["pairs"]],
            "missing, repeated or censored pair")
    trials = {t["start"]: t["timing"] for t in row["trials"] if t["kind"] == "cross"}
    require(list(trials) == [t for t, flag in enumerate(h["checks"], 1) if flag != "0"],
            "cross invitations disagree with history")
    pairs = {q["start"]: q for q in row["pairs"]}
    edges = {}
    for i, site in enumerate(sites):
        # At decision i+1 only the previous movement has just settled. Reobserving
        # an edge replaces its old destination. At most 20*3 edges fit in 144 slots.
        if i and actions[i-1] in "123":
            edges[sites[i-1], int(actions[i-1])] = site
        t = i + 1
        if t not in trials or t not in pairs:
            continue
        z = trials[t]
        require(i > 0 and z["start"] == t and z["origin"] == site, "wrong clock", t)
        paths, frontier = routes(edges, site)
        target, ordinary = z["target"], z["ordinary"]
        explore = ordinary is None
        require(target in paths and 1 <= len(paths[target]) <= 2 and
                (bool(frontier) if explore else ordinary in paths), "unknown route", t)
        active = paths[target]
        plan = frontier if explore else paths[ordinary]
        require((z["route"] == "frontier") == explore and
                z["active_route"] == ("near" if len(active) == 1 else "far"),
                "route mismatch", t)
        old = quote(z, len(active), 1 if explore else len(plan))
        full = quote(z, len(active), len(plan))
        for key, val in old.items():
            recorded = z["bucket"][-1] if key == "high_cost" else z[key]
            require(isclose(val, recorded, abs_tol=1e-13, rel_tol=0.), "quote mismatch", t, key)
        # Branches check the first commands only. No simulated outcome enters a quote.
        pair = pairs[t]
        require(len(pair["launch"]["actions"]) == len(pair["skip"]["actions"]) == HORIZON and
                int(pair["launch"]["actions"][0]) == active[0] and
                (not plan or int(pair["skip"]["actions"][0]) == plan[0]),
                "partial branch or first movement mismatch", t)
        severe = h["high"][i-1] == "1"
        require(2 <= z["deadline"] <= 6 and (not severe or z["deadline"] == 2),
                "deadline mismatch", t)
        yield t, severe, z["deadline"], explore, plan, active, old, full


def report(path=SOURCE):
    """Return a JSON-compatible summary. Rates use all complete cross invitations."""
    rng = Random(2189513)
    cohort = [(seed, scene, rng.getrandbits(64))
              for seed in range(2182000, 2182032) for scene in SCENES]
    counts = dict.fromkeys(("frontier", "longer_frontier", "changed_price", "changed_prior",
                            "changed_bucket", "changed_p0", "severe_before", "deadline_two"), 0)
    lengths, digest = Counter(), sha256()
    pairs, first = 0, None
    with Path(path).open("rb") as source:
        for line, key in zip(source, cohort, strict=True):
            digest.update(line)
            row = json.loads(line)
            require((row["seed"], row["scene"], row["stream"]) == key, "wrong cohort", key)
            for tick, severe, due, explore, plan, active, old, full in entries(row):
                pairs += 1
                counts["severe_before"] += severe
                counts["deadline_two"] += due == 2
                if not explore:
                    continue
                counts["frontier"] += 1
                lengths[str(len(plan))] += 1
                counts["longer_frontier"] += len(plan) > 1
                counts["changed_bucket"] += old["high_cost"] != full["high_cost"]
                counts["changed_prior"] += old["prior"] != full["prior"]
                counts["changed_p0"] += old["p0"] != full["p0"]
                if old["opportunity"] != full["opportunity"]:
                    counts["changed_price"] += 1
                    if first is None:
                        first = dict(seed=key[0], scene=key[1], tick=tick,
                                     frontier_path=list(plan), target_path=list(active),
                                     frozen=old, full=full)
    require(pairs > 0, "no complete cross invitations")
    return dict(source_sha256=digest.hexdigest(), worlds=len(cohort), pairs=pairs, **counts,
                shares={k: n / pairs for k, n in counts.items()},
                frontier_lengths=dict(lengths), first_change=first)


if __name__ == "__main__":
    p = ArgumentParser(description="只读复算探索路径长度对事前估价的影响")
    p.add_argument("path", nargs="?", type=Path, default=SOURCE, help="同史分叉账本")
    print(json.dumps(report(p.parse_args().path), indent=2, sort_keys=True, allow_nan=False))
