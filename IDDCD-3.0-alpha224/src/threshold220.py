"""Sensitivity to the scoring threshold. All choices and controller parameters stay fixed."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from math import fsum
from pathlib import Path
from statistics import fmean
import json

from check218 import calendar, physical, require, same
from census219 import lanes
from census220 import expected
from data219 import HERE, digest, load_rows, save_json
from stats220 import paired, resamples, REPS

BASE = 'longrun220.jsonl.gz'
ARMS = ('adaptive220','adaptive219','repair220','unprotected220','rival220')
BANDS = (.60,.70,.75,.80,.90)
KEYS = ('S60','S70','S75','S80','S90','area')
FAMILY = 24


def summarize_path(maxima):
    n = len(maxima)
    return dict(zip(KEYS, [sum(v>=c for v in maxima)/n for c in BANDS]+
                    [fmean(max(0.,v-.5) for v in maxima)], strict=True))


def reconstruct(pair):
    row, job = pair
    k,s,stream,n = job
    require((row['seed'],row['scene'],row['stream']) == job[:3], 'mismatched stream')
    initial,ticks = calendar(k,s,n)
    results = {}
    for m in ARMS:
        cmd, low, info, sites = lanes(row['ledger'][m],n)
        state, maxima = initial, []
        for i,x in enumerate(ticks):
            require(state[0] == sites[i]&31, 'origin')
            state,_,high,*_ = physical(state,x,i,cmd[i],low[i]+256*(info[i]>>7))
            require(high==info[i]&1,'flag')
            maxima.append(max(state[1]))
        data = row['arms'][m]
        results[m]=z=summarize_path(maxima)
        same(z['S75'],data['severe'])
        same(fmean(maxima),data['worst'])
        same(fmean(max(0.,v-.75) for v in maxima),data['excess'])
        same(maxima.count(1.)/n,data['cap'])
    return dict(seed=k, scene=s, stream=stream, table=results)


def summarize(rows, roster=None, reps=REPS):
    roster = expected('longrun') if roster is None else roster
    require(len(rows)==len(roster) and len(rows)%5==0, 'missing cluster')
    n = len(rows)//5
    for row,job in zip(rows,roster):
        require((row['seed'],row['scene'],row['stream'])==job[:3] and
                set(row['table'])==set(ARMS),'cohort')
        for item in row['table'].values():
            survival = [item[f] for f in KEYS[:-1]]
            require(1>=max(survival)>=min(survival)>=0 and survival==sorted(survival,reverse=True),
                    'monotone survival curve')
            # Upper and lower Darboux sums bracket the area when S decreases.
            widths = [.10,.10,.05,.05,.10,.10]
            weighted = lambda x: fsum(u*v for u,v in zip(widths,x,strict=True))
            require(weighted(survival+[0.])-1e-14 <= item['area'] <= weighted([1.]+survival)+1e-14,
                    'tail area incompatible with threshold rates')
    sample = resamples(n,2209923,reps)
    means = {a:{k:fmean(r['table'][a][k] for r in rows) for k in KEYS} for a in ARMS}
    effects = {}
    for m in ARMS[1:]:
        effects[m] = {}
        for k in KEYS:
            diffs = [r['table'][ARMS[0]][k]-r['table'][m][k] for r in rows]
            d = [fmean(diffs[i:i+5]) for i in range(0,len(rows),5)]
            effects[m][k] = paired(d,sample,FAMILY,strict=True)
    return dict(steps_checked=len(ARMS)*sum(j[3] for j in roster),seeds=n,reps=reps,
                family=FAMILY,means=means,comparisons=effects,
                robust={m:all(x['improved'] for x in v.values()) for m,v in effects.items()})


if __name__=='__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=HERE)
    p.add_argument('--out', type=Path, default=HERE)
    p.add_argument('--summary', action='store_true')
    p.add_argument('--check', action='store_true')
    p.add_argument('--jobs', type=int, default=1)
    a = p.parse_args()
    result = a.out/'threshold220.json'
    if a.summary:
        rows = json.loads(result.read_bytes())['worlds']
    else:
        source = zip(load_rows(a.data/BASE), expected('longrun'), strict=True)
        with ProcessPoolExecutor(a.jobs) as pool:
            rows = []
            for row in pool.map(reconstruct, source):
                rows.append(row)
                if len(rows)%80==0:
                    print('thresholds',len(rows),flush=True)
    obj = dict(archive=digest(a.data/BASE), worlds=rows, **summarize(rows))
    if a.summary or a.check:
        require(obj==json.loads(result.read_bytes()), 'thresholds differ')
    else:
        save_json(result,obj)
    print(obj['robust'])
