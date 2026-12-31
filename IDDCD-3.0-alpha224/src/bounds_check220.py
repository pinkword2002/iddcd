"""Independent, read-only audit of bounds220.json. Run python3 -BIS bounds_check220.py.

Only the 128 archived audit220 worlds and same-history forks are used. This
replays travel, service, cooldown and the meter/second-key protocol, not need
magnitudes or policy internals. No imports from the simulation or estimators.
Output reports counts plus means per pair. Protocol penalties compare the two
optima with and without enforcing the commands outstanding at reopening.
The reveal_lag and route_penalty terms split A-I relative to the blind optimum
with earliest revelation. Either term can be signed. censored_signed_later
is the contribution of censored pairs to the overall signed post-route gap.
"""
from collections import Counter, defaultdict
from gzip import decompress
from hashlib import sha256
from heapq import heapify, heappop, heappush
from itertools import permutations, product
import json
from pathlib import Path
from random import Random
from statistics import fmean

HERE = Path(__file__).resolve().parent
SEEDS = range(2209000, 2209128)
ARMS = ("adaptive220", "adaptive219", "mute12")
H = 32


def check(ok, *why):
    if not ok:
        raise ValueError(why)


def scenario(seed):
    ring = list(range(20))
    r = Random(f"map/pristine/{seed}")
    r.shuffle(ring)
    roads = {}
    for i, s in enumerate(ring):
        adj = [ring[(i+1) % 20], ring[i-1]]
        adj.append(r.choice([x for x in ring if x != s and x not in adj]))
        r.shuffle(adj)
        roads[s] = adj
    r = Random(f"rules/pristine/{seed}")
    for _ in range(5):
        r.random()
    roles = list(range(5))*4
    r.shuffle(roles)
    keys = [4+r.randrange(2) for _ in ring]
    r = Random(f"signals/pristine/{seed}")
    bad = [[r.random() for _ in range(21)][17] < .044 for _ in range(1920)]
    schedule = list(permutations(range(5), 2))
    Random(f"IDDCD/independent220/{seed}").shuffle(schedule)
    return ring[0], (roads, roles, keys, bad), schedule


def run(state, world, t, code, off=()):
    """Required command is positive after metering, negative after a miss."""
    roads, roles, keys, bad = world
    s, required, cool = state
    a = code & 7
    check(a < 7 and (not required or a == abs(required)), "commitment", t, s, a)
    check(a < 4 or cool[s] <= t, "cooldown", t, s)
    got = None
    must = 0
    if 1 <= a <= 3:
        s = roads[s][a-1]
    elif a == 6:
        must = 9-keys[s] if bad[t] else keys[s]
    elif a in (4, 5):
        if a == keys[s] and roles[s] not in off:
            got = roles[s]
            cool = cool[:s]+(t+9,)+cool[s+1:]
        elif required >= 0:
            must = a-9
    return (s, must, cool), got


def optimum(roads, roles, u, v):
    """Reverse Dijkstra over 60 vertices, lexicographically breaking ties.

    Layer -1 has both branches waiting. Each move costs two branch-steps.
    A successful distinguishing press leaves exactly one branch waiting,
    costing one branch-step. In the remaining layer, labelled by the original
    role of the needed stations, moves cost one and a final press costs zero.
    Second coordinate counts moves up to the first distinguishing press.
    """
    incoming = defaultdict(list)
    for s, adj in roads.items():
        for target in adj:
            for layer in (-1, u, v):
                incoming[layer, target].append(((layer, s), 1+int(layer == -1),
                                                int(layer == -1)))
        if roles[s] in (u, v):
            incoming[u+v-roles[s], s].append(((-1, s), 1, 0))
    queue = [(0, 0, (r, s)) for s, r in enumerate(roles) if r in (u, v)]
    heapify(queue)
    cost = {}
    while queue:
        w, j, node = heappop(queue)
        if node in cost:
            continue
        cost[node] = (w, j)
        for src, dw, dj in incoming[node]:
            if src not in cost:
                heappush(queue, (w+dw, j+dj, src))
    check(len(cost) == 60 and max(j if k == -1 else w
          for (k, s), (w, j) in cost.items()) <= 10, "ring")
    for s in roads:
        check(cost[-1, s][0] >= cost[u, s][0]+cost[v, s][0]+1,
              "free information bound", s, u, v)
    return cost


def split(state, world, start, u, v, cost, tr, tw, x, counts, diag):
    s, req, _ = state
    k = cost[u, s][0]+cost[v, s][0]
    z, jstar = cost[-1, s]
    # Execute *only* obligations already present. These cannot change sites.
    p, forced = 0, False
    while state[1]:
        state, got = run(state, world, start+p, abs(state[1]))
        p += 1
        forced |= got in (u, v)
    check(p <= 2, "length of commitment")
    first = min(tr, tw)
    sign = (tw > tr)-(tw < tr)
    if forced:
        check(first == p-1 and x == s, "forced service")
        other = u+v-world[1][s]
        B = I = (p-1+p+cost[other, s][0])/2
        jstar = p-1
    else:
        B, I, jstar = p+k/2, p+z/2, p+jstar
    if x is None:
        check(first == H, "missing distinction")
        route = 0
    else:
        check(sign == (1 if world[1][x] == u else -1), "incorrect orientation")
        route = min(H-first, 1+cost[u+v-world[1][x], x][0])
    A = first+route/2
    avg = (tr+tw)/2
    check(k/2 <= B <= I <= A <= avg <= H and z/2 <= I, "bound ordering")
    check((I == B) == forced, "equality condition")
    counts.update(initial_obligation=bool(req), forced=forced, first_u=tr < tw,
                  first_v=tr > tw, no_reveal=x is None,
                  no_followup=first < H == max(tr, tw),
                  earliest_followup=first < H and avg == A)
    directed_later = tw-tr-sign*route
    diag.update(meter=req > 0, alternate=req < 0, two_steps=p == 2,
                B_protocol_penalty=B-k/2, I_protocol_penalty=I-z/2,
                B_changed=B > k/2, I_changed=I > z/2, hidden_half=I-B == .5,
                same_time_extra=first == jstar and A > I,
                late_optimal=first > jstar and A == I,
                reveal_lag=first-jstar, route_penalty=A-I-(first-jstar),
                censored_at_best=first < H and first+route == H,
                censored_restored=tr == H, censored_swapped=tw == H,
                censored_signed_later=directed_later if max(tr, tw) == H else 0)
    return dict(informed=B, hidden=I-B, before=A-I, later=avg-A, avg=avg,
                restored=tr, swapped=tw, first=first, directed_route=sign*route,
                directed_later=directed_later)


def replay(row, scenario_data, counts, diag, groups):
    origin, world, schedule = scenario_data
    roads, roles, keys, bad = world
    ledger = row["ledger"]
    check(len(ledger) == 1920 and len(row["probes"]) == 20*H, "history size")
    state = (origin, 0, (0,)*20)
    seen = {}
    results = []
    t = 0
    for b, (u, v) in enumerate(schedule):
        start = 216+80*b
        while t < start:
            site = state[0]
            state, got = run(state, world, t, ledger[t], (u, v) if t >= start-24 else ())
            if got is not None:
                seen[site] = (got, t)
            t += 1
        check(all(state[2][s] <= start for s, r in enumerate(roles) if r in (u, v)),
              "availability")
        cost = optimum(roads, roles, u, v)
        changed = (roads, [u+v-r if r in (u, v) else r for r in roles], keys, bad)
        fork = saved = state
        tr = tw = H
        x = None
        group = "unobserved"
        for i in range(H):
            alt = row["probes"][b*H+i]
            if x is None:
                check(fork == state and ledger[t] == alt, "premature divergence")
            site = state[0]
            state, a = run(state, world, t, ledger[t])
            fork, c = run(fork, changed, t, alt)
            if a == u:
                tr = min(i, tr)
            if c == u:
                tw = min(i, tw)
            if x is None and a != c:
                check({a, c} == {u, v} and i == min(tr, tw), "first distinction")
                x = site
                group = "unseen"
                if x in seen:
                    old, tick = seen[x]
                    check(old == a and tick < start-24, "former use")
                    group = "contradiction"
            if a is not None:
                seen[site] = (a, t)
            t += 1
        q = row["windows"][b]
        check((u, v, tr, tw) == (q["u"], q["v"], q["T"], q["swap"]["T"]) and
              row["first"][b] == (0 if x is None else min(tr, tw)+1), "archive times")
        result = split(saved, world, start, u, v, cost, tr, tw, x, counts, diag)
        results.append(result)
        groups[group].append(result)
    return means(results)


def means(records):
    return {k:fmean(x[k] for x in records) for k in records[0]}


def main():
    data = (HERE/"audit220.jsonl.gz").read_bytes()
    target = json.loads((HERE/"bounds220.json").read_bytes())
    check(sha256(data).hexdigest() == target["archive"] and target["weight"] == .5
          and target["horizon"] == H and target["seeds"] == list(SEEDS)
          and target["pairs"] == 7680, "provenance")
    rows = [json.loads(s) for s in decompress(data).splitlines()]
    check([(r["seed"], r["case"], r["arm"]) for r in rows] ==
          list(product(SEEDS, ("restored", "swapped"), ARMS)), "audit population")
    worlds = {s:scenario(s) for s in SEEDS}
    for arm in ARMS:
        counts, diag, groups = Counter(), Counter(), defaultdict(list)
        values = [replay(row, worlds[row["seed"]], counts, diag, groups) for row in rows
                  if row["case"] == "restored" and row["arm"] == arm]
        history = {g:dict(n=len(rs), means=means(rs)) for g, rs in groups.items()}
        for k, result in (("means", means(values)), ("counts", dict(counts)),
                          ("history", history), ("by_seed", values)):
            check(result == target[k][arm], arm, k)
        for k in ("B_protocol_penalty", "I_protocol_penalty", "reveal_lag",
                  "route_penalty", "censored_signed_later"):
            diag[k] /= 20*len(SEEDS)
        print(arm, dict(diag))
    print("Verified 7,680 paired recovery windows against the archived decomposition.")


if __name__ == "__main__":
    main()
