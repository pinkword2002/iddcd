"""Independent cross-check. Do not import the simulation, benchmark or inference code."""
from argparse import ArgumentParser
from math import fsum, isclose
import gzip
import json
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

ROOT = Path(__file__).resolve().parent
SCENES = ('clean','switch','burst','outage','patch')
DESIGN = {'main':(2201000,128,1024,2209511,2209911),
          'longrun':(2203000,128,10000,2209512,2209912),
          'extended':(2204000,16,100000,2209513,2209913)}
FACTORS = ('adaptive219','repair220','rescue220','bothonly220','oldboth220',
           'oldreturn220','oldmap220','adaptive220')
OUTSIDE = ('adaptive219','adaptive218','mute12','rival219','rival220','shadow')
INSIDE = (*FACTORS[1:7],'unprotected220','static220','noage220','nolearn220','passive220',
          'noforecast220','noguide220')
LONG = ('adaptive219','repair220','unprotected220')
FIELDS = ('gap','severe','longest','single','cap')
REPS = 50_000


def guard(ok, *msg):
    if not ok:
        raise AssertionError(msg)


def close(a, b):
    guard(isclose(a, b, rel_tol=1e-12, abs_tol=4e-12), a, b)


def assess(data, stored, sample, width):
    """Use inclusive sample quantiles instead of the study's interpolation function."""
    n = len(data)
    close(fmean(data), stored['mean'])
    seq = (fsum(map(data.__getitem__, ids))/n for ids in sample)
    points = quantiles(seq, n=40*width, method='inclusive')
    for a,b in zip((points[0], points[-1]), stored['interval'], strict=True):
        close(a,b)
    guard(stored['improved'] == (points[-1] < 0) and stored['worse'] == (points[0] > 0),
          'interval interpretation')


def collect(folder, name):
    first, n, horizon, stream, _ = DESIGN[name]
    rng = Random(stream)
    roster = ('adaptive220', *LONG) if name=='extended' else ('adaptive220', *OUTSIDE, *INSIDE)
    groups = []
    with gzip.open(folder/(name+'220.jsonl.gz'), 'rt', encoding='utf-8') as f:
        for k in range(first, first+n):
            block = []
            for scene in SCENES:
                row = json.loads(next(f))
                guard((row['seed'],row['scene'],row['stream'])==(k,scene,rng.getrandbits(64)), 'roster')
                guard(set(row['arms'])==set(roster), 'missing control')
                scores = {}
                for m,x in row['arms'].items():
                    needed = x['need']
                    close(fmean(needed), x['gap'])
                    close(x['high']/horizon,x['severe'])
                    close(max(x['by_need']),x['single'])
                    close(x['capped']/horizon,x['cap'])
                    scores[m] = {field:x[field] for field in FIELDS}
                    scores[m]['need'] = needed
                    scores[m]['severe_by_need'] = [v/horizon for v in x['severe_by_need']]
                    if name=='extended':
                        a,b,*_,y,z = x['blocks']
                        for field in FIELDS:
                            scores[m]['trend_'+field] = (z[field]+y[field]-a[field]-b[field])/2
                block.append(scores)
            groups.append(block)
        guard(next(f,None) is None, 'unexpected extra world')
    return groups


def delta(blocks, rival, key, dim=None):
    def v(x):
        return x[key] if dim is None else x[key][dim]
    return [fmean(v(s['adaptive220'])-v(s[rival]) for s in b) for b in blocks]


def shares(group, key, bit):
    """Three-variable Shapley values via marginal contributions to each subset."""
    other = [x for x in (1,2,4) if x!=bit]
    i, j = other
    z = [fmean(scene[arm][key] for scene in group) for arm in FACTORS]
    return ((z[bit]-z[0])/3+(z[i+bit]-z[i])/6+(z[j+bit]-z[j])/6+(z[7]-z[i+j])/3)


def check(name, folder=ROOT):
    q = json.loads((folder/(name+'220.json')).read_bytes())
    blocks = collect(folder, name)
    n, key = len(blocks), DESIGN[name][-1]
    r = Random(key)
    draws = [bytes(r.randint(1,n)-1 for _ in range(n)) for _ in range(REPS)]
    count = 0
    for group in ((LONG,) if name=='extended' else (OUTSIDE,INSIDE)):
        for arm in group:
            for field in FIELDS:
                x = delta(blocks, arm, field)
                a = q['comparisons'][arm][field]
                assess(x, a, draws, len(group)*5)
                guard((sum(v<0 for v in x),x.count(0),sum(v>0 for v in x)) ==
                      (a['lower'],a['equal'],a['higher']), 'direction counts', arm, field)
                count += 1
                if name=='extended':
                    assess(delta(blocks, arm, 'trend_'+field), q['trend'][arm][field], draws, 15)
                    count += 1
    if name!='extended':
        for arm in LONG:
            for field in ('need','severe_by_need'):
                for i in range(5):
                    assess(delta(blocks, arm, field, i), q['per_need'][arm][field][i], draws, 30)
                    count += 1
        factors = json.loads((folder/'factors220.json').read_bytes())[name]['metrics']
        for field in FIELDS:
            for bit,label in ((4,'coordination'), (2,'service'), (1,'map')):
                assess([shares(b, field, bit) for b in blocks], factors[field][label], draws, 15)
                count += 1
    guard(count==(30 if name=='extended' else 140), 'missing contrasts')
    print(name, 'recomputed',count,'paired intervals from the materialized data',flush=True)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--data',type=Path,default=ROOT)
    p.add_argument('--group',choices=tuple(DESIGN))
    args=p.parse_args()
    for name in ([args.group] if args.group else DESIGN):
        check(name, args.data)
