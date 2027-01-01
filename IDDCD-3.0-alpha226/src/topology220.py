"""Revalidation of action memories on maps where two actions can really agree.

Controllers receive no map. The implementation and the integer-indexed verifier
separately construct the modified environment specified in topology_plan220.md.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import fmean
import json

from check218 import SITES, calendar, require, road_layout, same
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from mind220 import Individual220
from paired219 import tick, reconstruct
from scenes217 import World217
from stats220 import REPS, paired, resamples

SCENARIOS = ('clean', 'patch')
MAPS = ('fixed', 'swap', 'fixed_shared', 'swap_shared')
ARMS = ('adaptive220', 'oldmap220')
METRICS = ('gap', 'severe', 'longest', 'single', 'cap')
N, START, T = 64, 2205000, 2048
FAMILY, NAME = 35, 'topology220'


def jobs():
    r = Random(2209521)
    return [(k, s, r.getrandbits(64)) for k in range(START, START+N) for s in SCENARIOS]


class Roads(World217):
    def __init__(self, seed, scene, design):
        if design not in MAPS:
            raise ValueError('unknown map')
        super().__init__(seed, scene)
        self.opening, self.size = -1, 20
        self._arrange()
        if design.startswith('fixed'):
            self.period = 10**9
        if design.endswith('shared'):
            for i in range(0, 20, 2):
                s = self.rooms[i]
                left, right = self.rooms[i-1], self.rooms[i+1]
                shared = left if i % 4 else right
                self.edges[s] = tuple(x if x in (left, right) else shared for x in self.edges[s])


def timetable(seed, scene, design, steps):
    initial, orig = calendar(seed, scene, steps)
    rng = Random(f'map/stress/{seed}')
    stations = list(SITES)
    rng.shuffle(stations)
    road_layout(stations[:10], rng)  # first, discarded ten-station layout
    roads = list(road_layout(stations, rng))
    if 'shared' in design:
        for i, site in enumerate(stations):
            if i % 2 == 0:
                p = list(roads[site])
                j = next(j for j, d in enumerate(p) if d not in (stations[i-1], stations[i+1]))
                p[j] = stations[i+1 if i % 4 == 0 else i-1]
                roads[site] = tuple(p)
    ticks = []
    current = tuple(roads)
    for i, event in enumerate(orig):
        if design.startswith('swap') and i and i % 137 == 0:
            for s in rng.sample(stations, 8):
                j, k = rng.sample(range(3), 2)
                exits = list(roads[s])
                exits[j], exits[k] = exits[k], exits[j]
                roads[s] = tuple(exits)
            current = tuple(roads)
        ticks.append((current, *event[1:]))
    return initial, ticks


def simulate(job, steps=T):
    k, scene, stream = job
    results = {}
    for design in MAPS:
        bundle = results[design] = {}
        for m in ARMS:
            a, w = Individual220(714, m, stream=stream), Roads(k, scene, design)
            acts, switches, metrics = [], [], [0., 0, 0, 0, 0]
            age = 0
            for i in range(steps):
                out = tick(a, w)
                acts.append(out[0])
                x = a._report220.get('alias')
                if x is not None:
                    switches.append([i+1, x[0]])
                metrics[0] += sum(out[1])/5
                high = max(out[1]) >= .75
                metrics[1] += high
                age = age+1 if high else 0
                metrics[2] = max(age, metrics[2])
                metrics[3] = max(metrics[3], *a.age220)
                metrics[4] += max(out[1]) == 1.
            bundle[m] = dict(history=acts, changes=switches, metrics=metrics,
                             disagreements=a.return220.disagreements)
    return dict(seed=k, scene=scene, stream=stream, maps=results)


def inspect(row, job, steps=T):
    k, scene, stream = job
    require((row['seed'], row['scene'], row['stream']) == job and
            set(row['maps']) == set(MAPS), 'map roster')
    results = {}
    for design in MAPS:
        group = row['maps'][design]
        require(set(group) == set(ARMS), 'missing arm')
        initial, ticks = timetable(k, scene, design, steps)
        if design == 'fixed':
            require(group[ARMS[0]] == group[ARMS[1]], 'negative control failed')
        if design.startswith('swap'):
            prior = row['maps'][design.replace('swap','fixed')]
            for m in ARMS:
                require(group[m]['history'][:137] == prior[m]['history'][:137],
                        'treatment before first swap')
        table = results[design] = {}
        for m, cell in group.items():
            actions = cell['history']
            require(len(actions) == steps, 'length')
            original = dict(cell['changes'])
            require([[t, original[t]] for t in sorted(original)] == cell['changes']
                    and all(1 <= t <= steps for t in original), 'duplicate or invalid switch')
            path = reconstruct(initial, ticks, actions, 0)
            observed, mismatches, different, wins, losses = {}, 0, 0, 0, 0
            single = longest = streak = 0
            sequential = 0.
            ages = [0]*5
            for i, x in enumerate(path):
                state, _, s, site, a = x[:5]
                sequential += x[1]
                t = i+1
                streak = streak+1 if s else 0
                longest = max(streak, longest)
                ages = [age+1 if d >= .75 else 0 for age, d in zip(ages, state[1])]
                single = max(single, *ages)
                if a not in (1,2,3):
                    require(t not in original, 'switch on non-move')
                    continue
                cmd = original.get(t, a)
                require(cmd in (1,2,3) and (cmd != a) == (t in original), 'bad move labels')
                chosen = cmd
                pred, last = observed.get((site, cmd), (None, t))
                if m == 'adaptive220' and pred is not None:
                    for alt in (1, 2, 3):
                        end, at = observed.get((site, alt), (None, t))
                        if end == pred and at < last:
                            chosen, last = alt, at
                require(chosen == a, 'non-minimal recheck')
                if t in original:
                    alt = ticks[i][0][site][cmd-1]
                    dest = state[0]
                    mismatches += dest != pred
                    different += dest != alt
                    wins += dest == pred and alt != pred
                    losses += dest != pred and alt == pred
                observed[site, a] = (state[0], t)
            require(mismatches == cell['disagreements'] and
                    ('fixed' not in design or mismatches == different == 0),
                    'wrong prediction ledger')
            values = [sum(x[1] for x in path), sum(x[2] for x in path), longest, single,
                      sum(max(x[0][1]) == 1. for x in path)]
            # The recorder uses +=. Python 3.12 sum(float) is compensated.
            # Demand exact reproduction of the ordered accumulator, then compare
            # the compensated mean on the per-step scale used for inference.
            require([sequential, *values[1:]] == cell['metrics'], 'sequential accumulator')
            same(values[0]/steps, sequential/steps)
            stats = {m: v/d for m, v, d in zip(METRICS, values, (steps, steps, 1, 1, steps))}
            stats.update(rechecks=len(original), disagreed=mismatches, changed=different,
                         reached_target_only_after= wins, lost_target=losses)
            table[m] = stats
    return results


def summarize(rows, roster=None, steps=T, reps=REPS):
    roster = jobs() if roster is None else roster
    data = [inspect(row, task, steps) for row, task in zip(rows, roster, strict=True)]
    count = len(data)//2
    require(2*count == len(data), 'unpaired scenes')
    for i in range(0, len(data), 2):
        require(roster[i][0] == roster[i+1][0] and (roster[i][1], roster[i+1][1]) == SCENARIOS,
                'mismatched scenes')
    draws = resamples(count, 2209921, reps)
    table, effects = {}, {}
    for design in MAPS:
        table[design] = {}
        for m in ARMS:
            table[design][m] = {v: fmean(d[design][m][v] for d in data) for v in data[0][design][m]}
    for field in METRICS:
        delta = {}
        for design in MAPS:
            diffs = [x[design][ARMS[0]][field]-x[design][ARMS[1]][field] for x in data]
            delta[design] = [fmean(diffs[i:i+2]) for i in range(0, len(diffs), 2)]
        for name, high, low in (('unique_swap', 'swap', 'fixed'),
                                ('shared_swap', 'swap_shared', 'fixed_shared'),
                                ('interaction', 'shared_swap', 'unique_swap')):
            delta[name] = [a-b for a,b in zip(delta[high], delta[low], strict=True)]
        for key, ds in delta.items():
            effects.setdefault(key, {})[field] = paired(ds, draws, FAMILY, strict=True)
    require(sum(map(len, effects.values())) == FAMILY, 'family')
    return dict(seeds=count, steps=steps, actions=steps*len(data)*len(MAPS)*len(ARMS),
                negative_controls=len(data), means=table, contrasts=effects, reps=reps, family=FAMILY)


if __name__ == '__main__':
    p = ArgumentParser()
    p.add_argument('--out', type=Path, default=HERE)
    p.add_argument('--jobs', type=int, default=1)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--check', action='store_true')
    g.add_argument('--sample', action='store_true')
    args = p.parse_args()
    raw, stats = (args.out/(NAME+ext) for ext in ('.jsonl.gz', '.json'))
    if args.sample:
        for i, (x, job) in enumerate(zip(load_rows(raw), jobs(), strict=True)):
            if i in (0, len(jobs())-1):
                require(jsonline(x) == jsonline(simulate(job)), 'trajectory mismatch')
        print('Replayed two full matched map sets')
    else:
        if not args.check:
            with ProcessPoolExecutor(max_workers=args.jobs) as pool:
                save_rows(raw, pool.map(simulate, jobs()))
        results = summarize(load_rows(raw))
        results['archive_sha256'] = digest(raw)
        if args.check:
            require(json.loads(stats.read_bytes()) == results, 'recount')
        else:
            save_json(stats, results)
        print({k: [v[x]['mean'] for x in METRICS] for k,v in results['contrasts'].items()})
