"""One-decision re-entry study. Evaluator only, see reopen_plan220.md.

Full-window starts enter both primary analyses. Tails are retained but not scored.
An admission opens a bid, it does not force a press. Original pre-decision
suspension is restored before receiving feedback in *both* forks.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
import json

from bench216 import pct
from bench219 import INDEX
from census220 import broad
from check218 import calendar, physical, require, same
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from mind220 import Individual220
from paired219 import tick, reconstruct
from scenes217 import World217, SCENES
from stats220 import resamples, REPS

FIRST, N, T, H = 2202000, 96, 1536, 24
TAG = "reopen220"
FAMILY = 13


def jobs():
    r = Random(2209520)
    return [(k, s, r.getrandbits(64), r.getrandbits(64))
            for k in range(FIRST, FIRST+N) for s in SCENES]


class Admission(Individual220):
    """Evaluator instrument. No access to hidden observations or other branches."""
    admission = None

    def decide(self, o, d, **kw):
        flag = self.admission
        if flag is None:
            return super().decide(o, d, **kw)
        self.admission = None
        old = self.hold[o.site]
        require(self.pending is None and self._commit217 is None and o.ready
                and self.last['action'] in (1, 2, 3) and self.last['site'] != o.site,
                "invalid admission")
        changed = min(old, self.t) if flag else max(old, self.t+1)
        self.hold[o.site] = changed
        try:
            result = super().decide(o, d, **kw)
            require(self.hold[o.site] == changed and self._commit217 is None,
                    "unrelated hold overwritten")
            return result
        finally:
            self.hold[o.site] = old


def candidate(a, o):
    old = a.return220.failed.get(o.site)
    if (old is None or old[3] is None or not o.ready or o.meter is not None or
            a.provisional is not None or a._commit217 is not None or
            a.last.get('action') not in (1, 2, 3) or o.site == a.last['site']):
        return None
    t = a.t+1
    q, q0, key = a.return220.estimate(o.site, t, a.last_hit220 > old[0])
    return dict(t=t, site=INDEX[o.site], role=old[3], failed=old[0], age=t-old[0],
                until=a.hold[o.site], allowed=a.hold[o.site] < t, q=q, q0=q0, key=list(key))


def alternative(a, w, flag):
    b, x = deepcopy((a, w), {id(a.port.bank): a.port.bank})
    b.admission = flag
    return [tick(b, x) for _ in range(H)]


def simulate(job, steps=T):
    k, scene, stream, sampler = job
    w, a, r = World217(k, scene), Admission(714, stream=stream), Random(sampler)
    starts, active, acts = [], [], []
    checking, latest = deque(), deque(maxlen=H)
    for t in range(1, steps+1):
        if a._commit217 is not None:
            active.append(t)
        x = candidate(a, w.public)
        if x is not None:
            starts.append(x)
            if t+H-1 <= steps and r.randrange(4) == 0:
                for flag, label in ((True, 'admit'), (False, 'block')):
                    path = alternative(a, w, flag)
                    x[label] = [z[0] for z in path]
                    if flag == x['allowed']:
                        checking.append((t, path))
        item = tick(a, w)
        acts.append(item[0])
        latest.append(item)
        if checking and checking[0][0] == t-H+1:
            at, path = checking.popleft()
            require(path == list(latest), "changed factual path", k, scene, at)
    require(not checking, "unsettled branch")
    return dict(seed=k, scene=scene, stream=stream, sampler=sampler,
                history=acts, starts=starts, active=active)


def fixed_keys(state, ticks, i, old, cmd):
    """Only the scorer holds this fixed-order diagnostic label. 0=miss, 1=old, 2=changed."""
    for j, key in enumerate((cmd, 9-cmd)):
        state, _, _, hit, closed, _, intake, _ = physical(state, ticks[i+j], i+j, key, 0)
        if hit:
            return 1 if intake[old] > 0 else 2
        require(closed == j, "invalid double-press trial")
    return 0


def forecast(down, t, last, cells):
    """Recompute the two pre-press scores using only earlier observed services."""
    when, failures, common, _ = down
    delay = t-when
    key = (int(failures > 1), int(common), int(delay > 12)+int(delay > 36))
    up = common and last > when
    half = 7 if up else 16 if common else 38
    penalty = (.63 if failures == 1 else .9*min(1., .42+.28*failures))
    q0 = 1.-(.30 if up else 1.)*penalty*2.**((1-delay)/half)
    n, m = cells.get(key, (0., 0.))
    q = q0 + 2.**(-max(0, delay-37)/40.)*((m+5*q0)/(n+5)-q0)
    return list(key), max(.08, min(1., q)), q0


def verify_path(row, job, steps=T):
    """Reconstruct risk sets and all physically realizable outcomes without a controller."""
    k, s, stream, sampler = job
    require((row['seed'], row['scene'], row['stream'], row['sampler']) == job
            and len(row['history']) == steps, "roster mismatch")
    initial, ticks = calendar(k, s, steps)
    trail = reconstruct(initial, ticks, row['history'], 0)
    starts = iter(row['starts'])
    active = set(row['active'])
    require(sorted(active) == row['active'] and active <= set(range(2, steps+1)), "commit ids")
    r, down, known, cells = Random(sampler), {}, {}, {}
    recent, last, first, commit = deque(maxlen=18), -1, None, None
    previous = initial
    events = []
    for i, part in enumerate(trail):
        t = i+1
        after, _, _, site, cmd, vote, _, hit, closed, intake, _ = part
        if t in active:
            require(commit and t <= commit+6 and not trail[i-1][8], "spurious commitment")
        else:
            require(not i or trail[i-1][5] != 4, "missing commitment")
            commit = None
        if vote == 4:
            require(commit is None and i and trail[i-1][8] and not trail[i-1][7],
                    "ineligible switch")
            commit = t
        bad = down.get(site)
        arrived = i and trail[i-1][4] in (1, 2, 3) and trail[i-1][3] != site
        if (arrived and bad and bad[3] is not None and previous[2][site] <= i
                and previous[3] == 0 and t not in active):
            x = next(starts, None)
            require(x and (x['t'], x['site'], x['failed'], x['role'], x['age']) ==
                    (t, site, bad[0], bad[3], t-bad[0]), "missing or shifted entry", k, s, t)
            until = bad[0] + (4 if bad[2] else 10 if bad[1] == 1 else 16)
            require(x['until'] == until and x['allowed'] is (until < t), "suspension", x, bad)
            key, q, q0 = forecast(bad, t, last, cells)
            same(x['q'], q)
            same(x['q0'], q0)
            require(x['key'] == key, "forecast bucket")
            complete = i+H <= steps
            sampled = complete and r.randrange(4) == 0
            require(('admit' in x) == ('block' in x) == sampled, "changed allocation")
            z = dict(seed=k, scene=s, t=t, eligible=complete, selected=sampled,
                     site=site, allowed=x['allowed'], role=bad[3], age=x['age'], q=x['q'], q0=x['q0'])
            events.append(z)
            if complete:
                order = [fixed_keys(previous, ticks, i, bad[3], p) for p in (4, 5)]
                z['order'] = order
                for label, good in (('service', (1, 2)), ('original', (1,))):
                    z[label] = fmean(((v in good)-x['q0'])**2-((v in good)-x['q'])**2
                                     for v in order)
            if sampled:
                actual = 'admit' if x['allowed'] else 'block'
                require(x[actual] == row['history'][i:i+H] and len(x['block']) == len(x['admit']) == H,
                        "factual branch mismatch")
                prefix = row['history'][max(0, i-31):i]
                a, b = (reconstruct(previous, ticks, x[name], i, prefix) for name in ('admit', 'block'))
                z.update(admit=a[0][4], block=b[0][4], changed=a[0][4] != b[0][4],
                         different=x['admit'] != x['block'],
                         D=fmean(v[1]-u[1] for u, v in zip(a, b)),
                         S=fmean(v[2]-u[2] for u, v in zip(a, b)),
                         J=fmean(v[0][1][bad[3]]-u[0][1][bad[3]] for u, v in zip(a, b)))
                for name, branch in (('admit', a), ('block', b)):
                    z[name+'_path'] = ''.join(str(v[4]) for v in branch)
                    res = next((v for v in branch if v[3] == site and v[7]), None)
                    z[name+'_first_role'] = next((j for j, y in enumerate(res[9]) if y), None) if res else None
        if cmd in (4, 5) and previous[3] >= 0 and bad:
            first = tuple(forecast(bad, t, last, cells)[0])
        if closed:
            recent.append((t, site, not hit))
            if bad:
                require(first is not None, "premature label")
                n, m = cells.get(first, (0., 0.))
                cells[first] = (.96*n+1, .96*m+hit)
            first = None
            if hit:
                known[site] = next(j for j, y in enumerate(intake) if y)
                last = t
                down.pop(site, None)
            else:
                n = min(4, bad[1]+1) if bad and t-bad[0] <= 56 else 1
                down[site] = (t, n, broad(recent, t), known.get(site))
        previous = after
    require(next(starts, None) is None, "unmatched candidate")
    return events


def estimate(values, seeds, draws):
    out = defaultdict(list)
    for row, v in values:
        out[row['seed']].append(v)
    sums = [fsum(out[k]) for k in seeds]
    w = [len(out[k]) for k in seeds]
    count = sum(w)
    # With empty resamples the percentile endpoints would be undefined.
    obj = dict(n=count, seeds=sum(bool(n) for n in w), mean=None, interval=None)
    if count:
        obj['mean'] = fsum(sums)/count
        ratios = []
        for ix in draws:
            d = sum(map(w.__getitem__, ix))
            if not d:
                return obj
            ratios.append(fsum(map(sums.__getitem__, ix))/d)
        ratios.sort()
        obj['interval'] = [pct(ratios, .025/FAMILY), pct(ratios, 1.-.025/FAMILY)]
    return obj


def describe(events):
    full = [x for x in events if x['eligible']]
    sample = [x for x in full if x['selected']]
    outcomes = Counter(i for x in full for i in x['order'])
    return dict(starts=len(events), tail=len(events)-len(full), eligible=len(full),
                paused=sum(not x['allowed'] for x in full), selected=len(sample),
                withheld=len(full)-len(sample), selected_paused=sum(not x['allowed'] for x in sample),
                fixed_orders=sum(outcomes.values()), failed=outcomes[0], same=outcomes[1], changed=outcomes[2],
                first_action_change=sum(x['changed'] for x in sample),
                admitted_press=sum(x['admit'] in (4, 5) for x in sample),
                any_trace_change=sum(x['different'] for x in sample),
                lower=sum(x['D'] > 0 for x in sample), higher=sum(x['D'] < 0 for x in sample),
                equal=sum(x['D'] == 0 for x in sample))


def summarize(rows, roster=None, steps=T, reps=REPS):
    roster = jobs() if roster is None else roster
    events = [x for row, job in zip(rows, roster, strict=True) for x in verify_path(row, job, steps)]
    seeds = list(dict.fromkeys(j[0] for j in roster))
    draws = resamples(len(seeds), 2209920, reps)
    full = [x for x in events if x['eligible']]
    chosen = [x for x in full if x['selected']]
    estimates = {}
    for key in ('service', 'original'):
        estimates[key] = estimate(((x, x[key]) for x in full), seeds, draws)
    for tag, subset in (('all', chosen), ('paused', [x for x in chosen if not x['allowed']]),
                        ('expired', [x for x in chosen if x['allowed']])):
        for key in ('D', 'S', 'J'):
            estimates[tag+'_'+key] = estimate(((x, x[key]) for x in subset), seeds, draws)
    estimates['admit_all_minus_rule'] = estimate(((x, -x['D'] if not x['allowed'] else 0.)
                                                 for x in chosen), seeds, draws)
    estimates['block_all_minus_rule'] = estimate(((x, x['D'] if x['allowed'] else 0.)
                                                 for x in chosen), seeds, draws)
    require(len(estimates) == FAMILY, "interval family")
    counts = describe(events)
    cases = dict(favourable=next((x for x in chosen if x['D'] > .01), None),
                 adverse=next((x for x in chosen if x['D'] < -.01), None),
                 changed_use=next((x for x in chosen if x['admit_first_role'] is not None and
                                   x['admit_first_role'] != x['role']), None))
    return dict(steps=steps, horizon=H, seeds=len(seeds), worlds=len(roster), reps=reps, family=FAMILY,
                actions=len(roster)*steps+2*H*len(chosen), totals=counts,
                scenes={s: describe([x for x in events if x['scene'] == s]) for s in SCENES},
                estimates=estimates, cases=cases)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=HERE)
    p.add_argument('--jobs', type=int, default=1)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--check', action='store_true')
    g.add_argument('--sample', action='store_true')
    args = p.parse_args()
    raw, stats = (args.out/(TAG+ext) for ext in ('.jsonl.gz', '.json'))
    if args.jobs < 1:
        p.error('positive process count required')
    if args.sample:
        chosen = (0, 16, len(jobs())-1)
        for i, (row, job) in enumerate(zip(load_rows(raw), jobs(), strict=True)):
            if i in chosen:
                require(jsonline(row) == jsonline(simulate(job)), 'reproduction', job)
        print('Replayed', len(chosen), 'complete subjects')
        return
    if not args.check:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            save_rows(raw, pool.map(simulate, jobs()))
    result = summarize(load_rows(raw))
    result['archive_sha256'] = digest(raw)
    if args.check:
        require(json.loads(stats.read_bytes()) == result, 'recensus differs')
    else:
        save_json(stats, result)
    print(result['totals'], flush=True)
    for k, v in result['estimates'].items():
        print(k, v)


if __name__ == '__main__':
    main()
