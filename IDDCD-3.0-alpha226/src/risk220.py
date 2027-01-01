"""Lower bounds and tail risk, strictly off-policy scoring of the archived 10k worlds."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from itertools import chain
import json
from math import fsum
from pathlib import Path
from statistics import fmean

from bench216 import pct
from census219 import lanes
from census220 import expected, EXT
from check218 import calendar, physical, require, same
from data219 import HERE, digest, load_rows, save_json
from stats220 import resamples, paired, REPS

SOURCE = 'longrun220.jsonl.gz'
FAMILY = 15


def relaxed(gaps, tick):
    """Simultaneously take the largest possible intake in *every* available dimension."""
    _, _, roles, blocked, drift, weather, helps, capacity, _ = tick
    available = set(roles) if not blocked else {j for i,j in enumerate(roles) if i not in blocked}
    cost = (0., .008*weather, 0., 0., .005*helps)
    amount = (capacity,)*4+(capacity if helps else .7*capacity,)
    return tuple(min(1., max(0., d+drift[j]+cost[j]-(amount[j] if j in available else 0.)))
                 for j,d in enumerate(gaps))


def conditional(state, tick, i):
    """Minimum immediate severe flag, not a policy or next-state predictor."""
    site, gaps, cool, required = state
    if required:
        return physical(state, tick, i, abs(required), 0)[2]
    # With zero decoding charge, doing nothing dominates all actions except a hit.
    if not physical(state, tick, i, 0, 0)[2]:
        return 0
    if cool[site] <= i and site not in tick[3]:
        return physical(state, tick, i, tick[1][site], 0)[2]
    return 1


def trial(args):
    row, job = args
    seed, scene, stream, n = job
    require((row['seed'], row['scene'], row['stream']) == job[:3], 'paired population')
    initial, ticks = calendar(seed, scene, n)
    free, floor, severe = initial[1], [], 0
    for x in ticks:
        free = relaxed(free, x)
        floor.append(free)
        severe += max(free) >= .75
    b = severe/n
    out = {}
    for m in EXT:
        actions, low, info, sites = lanes(row['ledger'][m], n)
        state = initial
        count = unavoidable = single = 0
        runs = [0]*5
        for i, x in enumerate(ticks):
            require(sites[i]&31 == state[0], 'recorded location')
            c = conditional(state, x, i)
            state, _, s, *_ = physical(state, x, i, actions[i], low[i]+256*(info[i]>>7))
            require(int(max(floor[i]) >= .75) <= c <= s == info[i]&1, 'floor order', i)
            for j, (d, f) in enumerate(zip(state[1], floor[i])):
                if d < f:
                    raise AssertionError(('violated lower bound', seed, scene, m, i, d, f))
                runs[j] = runs[j]+1 if d >= .75 else 0
            single = max(single, *runs)
            unavoidable += c
            count += s
        saved = row['arms'][m]
        require(saved['single'] == single and count == saved['high'], 'severity reconstruction')
        out[m] = dict(background=b, state=(unavoidable-severe)/n, immediate=(count-unavoidable)/n,
                      severe=count/n, single=single)
    return dict(seed=seed, scene=scene, stream=stream, arms=out)


def tail(blocks, draws):
    """At every resample, pool five scenarios for each selected seed, then trim."""
    require(len(blocks)%2 == 0 and all(len(x) == 5 for x in blocks), 'exact decile')
    n = len(blocks)//2
    def worst(xs):
        return fsum(sorted(chain.from_iterable(xs), reverse=True)[:n])/n
    return worst(blocks), [worst(map(blocks.__getitem__, ids)) for ids in draws]


def summarize(rows, roster=None, reps=REPS):
    roster = expected('longrun') if roster is None else roster
    n = len(roster)//5
    require(len(rows) == len(roster) == n*5, 'sample size')
    for row, job in zip(rows, roster):
        require((row['seed'], row['scene'], row['stream']) == job[:3] and
                set(row['arms']) == set(EXT), 'population')
        require(len({v['background'] for v in row['arms'].values()}) == 1, 'common floor')
        for a in row['arms'].values():
            require(0 <= a['single'] <= job[3] and
                    0. <= min(a.values()) and a['severe'] <= 1., 'bounds')
            same(a['background']+a['state']+a['immediate'], a['severe'])
    draws = resamples(n, 2209922, reps)
    table, tests, downside = {}, {}, {}
    for scene in ('all', *dict.fromkeys(j[1] for j in roster)):
        table[scene] = {}
        for m in EXT:
            cases = [x['arms'][m] for x in rows if scene in ('all', x['scene'])]
            table[scene][m] = {key:fmean(x[key] for x in cases) for key in cases[0]}
    active = EXT[0]
    for m in EXT[1:]:
        def diff(item):
            return [x['arms'][active][item]-x['arms'][m][item] for x in rows]
        tests[m] = {}
        for item in ('severe', 'state', 'immediate'):
            ds = diff(item)
            per_seed = [fmean(ds[i:i+5]) for i in range(0,len(ds),5)]
            tests[m][item] = paired(per_seed, draws, FAMILY, strict=True)
        # Work in counts for exact 1 percent thresholds.
        dh = [round(x*job[3]) for x,job in zip(diff('severe'), roster)]
        dy = diff('single')
        h = roster[0][3]/100
        downside[m] = dict(n=len(rows), worse_S=sum(x>h for x in dh), worse_Y=sum(y>12 for y in dy),
                           worse_both=sum(x>h and y>12 for x,y in zip(dh,dy)),
                           better_both=sum(x<-h and y<-12 for x,y in zip(dh,dy)))
    for field in ('severe', 'single'):
        key = 'tail_'+field
        for m in EXT:
            blocks = [[v['arms'][m][field] for v in rows[i:i+5]] for i in range(0,len(rows),5)]
            mu, sample = tail(blocks, draws)
            table['all'][m][key] = mu
            if m == active:
                ref, base = sample, mu
                continue
            d = sorted(x-y for x,y in zip(ref, sample, strict=True))
            lo, hi = pct(d, .025/FAMILY), pct(d, 1.-.025/FAMILY)
            tests[m][key] = dict(mean=base-mu, interval=[lo,hi], improved=hi<0., worse=lo>0.)
    require(sum(map(len, tests.values())) == FAMILY, 'interval family')
    return dict(seeds=n, steps_checked=sum(j[3] for j in roster)*len(EXT), reps=reps,
                family=FAMILY, means=table, comparisons=tests, paired_counts=downside)


if __name__ == '__main__':
    p = ArgumentParser()
    p.add_argument('--data', type=Path, default=HERE)
    p.add_argument('--out', type=Path, default=HERE)
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--check', action='store_true')
    p.add_argument('--summary', action='store_true', help='Check the archived counts without physical replay')
    args = p.parse_args()
    roster = expected('longrun')
    path = args.out/'risk220.json'
    if args.summary:
        rows = json.loads(path.read_bytes())['worlds']
    else:
        pairs = zip(load_rows(args.data/SOURCE), roster, strict=True)
        with ProcessPoolExecutor(args.jobs) as pool:
            rows = []
            for row in pool.map(trial, pairs):
                rows.append(row)
                if len(rows)%80 == 0:
                    print('checked', len(rows), flush=True)
    obj = dict(worlds=rows, archive=digest(args.data/SOURCE), **summarize(rows))
    if args.check or args.summary:
        require(json.loads(path.read_bytes()) == obj, 'risk data mismatch')
    else:
        save_json(path, obj)
    print(obj['means']['all'])
