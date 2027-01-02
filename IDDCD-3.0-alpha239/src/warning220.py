"""Post-audit research probe. Only witnessed discrepancies can trigger a warning.

No changes to the frozen kernel or to the official competition. See warning_plan220.md.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct
from unittest.mock import patch

import audit220 as pressure
from bench217 import static_checks
from check218 import require, calendar
from data219 import HERE, digest, jsonline, load_rows, save_rows, save_json
from mind220 import Individual220
from paired219 import reconstruct
from prev212 import Habitat212, SITES212
from scenes217 import World217
from stats220 import paired, REPS, resamples

T, N, START = 1920, 64, 2207500
H, WIDTH = 12, 51
TAG = 'warning220'
MODES = ('adaptive220', 'local', 'global')
CASES = ('stable','exchange','isolated','cycle','patch')
CONTRASTS = (('local','adaptive220'),('global','adaptive220'),('local','global'))
SITE = {s:i for i,s in enumerate(SITES212)}
PACK = Struct('<5d')
PLAN = 'ea01c52406f7acd82a1ab72ad360d61e8d77f34a403dd33cda37a3ed4d62505d'


class WarningProbe(Individual220):
    """Mask superseded roles in a temporary planning view, never in the evidence ledger."""
    def __init__(self, scope, stream):
        require(scope in ('local','global'), 'bad scope')
        super().__init__(714, stream=stream)
        self.context = scope
        self.warn = [-1]*5
        self.mask = 0

    def _navigate(self, o, d):
        old, v = self.wm.service, self.warn
        self.mask = 0
        if max(v) < 0 or self.t >= max(v)+H:
            return super()._navigate(o, d)
        view = old.copy()
        for s, record in old.items():
            j, _, last, _ = record
            if last+1 < v[j] and self.t < v[j]+H:
                view[s] = (None,*record[1:])
                self.mask |= 1<<SITE[s]
        self.wm.service = view
        try:
            return super()._navigate(o,d)
        finally:
            self.wm.service = old

    def receive(self, r):
        prev = self.wm.service.get(r.site)
        super().receive(r)
        if prev and any(r.intake):
            new = self.wm.service[r.site][0]
            if prev[0] != new:
                for j in ((prev[0],new) if self.context=='local' else range(5)):
                    self.warn[j] = self.t


def jobs():
    rand = Random(2209524)
    return [(k,rand.getrandbits(64)) for k in range(START, START+N)]


def incident(seed, block, original, case):
    u,v = pressure.pairs(seed)[block]
    rand = Random(f'warning220/{seed}/{block}')
    other = rand.choice([j for j in range(5) if j not in (u,v)])
    x,y = [rand.choice([s for s in SITES212 if original[s][0]==j]) for j in (u,v)]
    if case=='isolated':
        changed = original.copy()
        changed[x],changed[y] = (v,original[x][1]),(u,original[y][1])
    elif case=='cycle':
        perm = {u:v, v:other, other:u}
        changed = {s:(perm.get(j,j),k) for s,(j,k) in original.items()}
    elif case=='exchange':
        changed = pressure.swap(original,u,v)
    else:
        require(case=='stable','invalid treatment')
        changed = original
    return pressure.affected(original,u,v),changed


def path(k, stream, case, mode):
    moving = case=='patch'
    w = World217(k,case) if moving else Habitat212(k,'pristine')
    a = Individual220(714,stream=stream) if mode=='adaptive220' else WarningProbe(mode,stream)
    orig = w.law
    track, codes, masks = sha256(), [], []
    with patch.object(Habitat212,'__getattribute__',pressure.NoWorld.read):
        pressure.NoWorld.test(w)
        transient = pressure.CLEAR
        for i in range(T):
            if not moving:
                b,j = divmod(i-192,80)
                if 0<=b<20:
                    if j==0:
                        transient,alternate = incident(k,b,orig,case)
                    elif j==24:
                        transient,w.law = pressure.CLEAR,alternate
                    elif j==56:
                        w.law = orig
            o, d, old, reads = w.public, w.gaps, a.provisional, a.queries215
            cmd = pressure.NoWorld.call(a.decide,o,d)
            static_checks(a,a.last,cmd,o,old)
            vote = a._view['offer']
            z = 0 if vote is None else 1+int(vote['kind']=='cross')+2*int(vote['chosen'])
            require(a.queries215-reads == (z==3), 'read ledger')
            n = a.last['tokens']
            codes.append(cmd+8*n+4096*z)
            masks.append(getattr(a,'mask',0))
            r = w.step(cmd,n) if moving else pressure.settle(w,cmd,n,transient)[0]
            pressure.NoWorld.call(a.receive,r)
            track.update(PACK.pack(*r.gaps))
    return dict(actions=codes, masks=masks, sha256=track.hexdigest())


def simulate(job):
    k, stream = job
    return dict(seed=k, stream=stream, cases={c:{m:path(k,stream,c,m) for m in MODES} for c in CASES})


def schedule(k,case):
    """Integer table, no calls to the simulator or the treatment generator."""
    if case=='patch':
        return calendar(k,case,T)
    initial, clocks = pressure.calendar(k)
    result = [ordinary for ordinary, _ in clocks]
    roles = result[0][2]
    for b,(u,v) in enumerate(pressure.pairs(k)):
        rand = Random(f'warning220/{k}/{b}')
        w = rand.choice(sorted(set(range(5))-{u,v}))
        x = rand.choice([i for i,j in enumerate(roles) if j==u])
        y = rand.choice([i for i,j in enumerate(roles) if j==v])
        changed = list(roles)
        if case=='isolated':
            changed[x], changed[y] = changed[y],changed[x]
        elif case=='cycle':
            changed = [v if j==u else w if j==v else u if j==w else j for j in roles]
        elif case=='exchange':
            changed = [v if j==u else u if j==v else j for j in roles]
        require(sum(a!=d for a,d in zip(roles,changed))==
                {'isolated':2,'cycle':12,'exchange':8,'stable':0}[case], 'number affected')
        for t in range(192+b*80+24,192+b*80+56):
            old = result[t]
            result[t] = (*old[:2],tuple(changed),*old[3:])
    return initial,result


def inspect_arm(record, mode, k, case, root, ticks):
    history, masks = record['actions'],record['masks']
    require(len(history)==len(masks)==T, 'broken episode')
    trail = reconstruct(root,ticks,history,0)
    digestor, facts, warnings = sha256(), {}, {}
    surprise=exposed=entries=0
    first=None
    for i,(x,bits) in enumerate(zip(trail,masks,strict=True)):
        available = 0
        if warnings:
            for station,(role,when) in facts.items():
                marked = warnings.get(role,-100)
                if when < marked and i-marked < H:
                    available |= 1<<station
        require(bits==available, 'information timing or scope mismatch',mode,k,case,i)
        entries += bits.bit_count()
        exposed += bool(bits)
        digestor.update(PACK.pack(*x[0][1]))
        if x[7]:
            s = x[3]
            j = next(j for j,y in enumerate(x[9]) if y)
            if s in facts and j!=facts[s][0]:
                first = first if first is not None else i+1
                surprise += 1
                if mode=='local':
                    warnings[j]=warnings[facts[s][0]]=i+1
                elif mode=='global':
                    warnings = dict.fromkeys(range(5), i+1)
            facts[s]=(j,i+1)
    require(digestor.hexdigest()==record['sha256'],'physical replay mismatch')
    stats = dict(D=fmean(x[1] for x in trail), S=fmean(x[2] for x in trail),
                 surprises=surprise,masked_ticks=exposed,masked_roles=entries)
    if case!='patch':
        urgent, delay, others = [],[],[]
        for b,(u,_) in enumerate(pressure.pairs(k)):
            t = 192+80*b+24
            batch = trail[t:t+32]
            urgent.append(fmean(x[0][1][u] for x in batch))
            delay.append(next((j for j,x in enumerate(batch) if x[9][u]>0), 32))
            others.append(fmean(x[0][1][j] for x in batch for j in range(5) if j!=u))
        stats.update(U=fmean(urgent),N=fmean(others),T=fmean(delay))
    return stats,first


def verify(row,job):
    k, stream = job
    require((row['seed'],row['stream'])==job and set(row['cases'])==set(CASES),'cohort')
    table = {}
    for c in CASES:
        root,clock = schedule(k,c)
        arms = row['cases'][c]
        require(set(arms)==set(MODES),'arms')
        compare = table[c] = {}
        for m in MODES:
            values,n = inspect_arm(arms[m],m,k,c,root,clock)
            compare[m] = values
            if m==MODES[0]:
                end=n
            limit=end or T
            require(n==end and arms[m]['actions'][:limit]==arms[MODES[0]]['actions'][:limit],
                    'changed before first contradiction')
            if c=='stable':
                require(n is None and arms[m]==arms[MODES[0]],'negative control')
    return table


def summarize(rows, roster=None, reps=REPS):
    roster = jobs() if roster is None else roster
    series = [verify(row,j) for row,j in zip(rows,roster,strict=True)]
    draws = resamples(len(series),2209924,reps)
    means, effects = {}, {}
    for c in CASES:
        group = means[c] = {}
        for m in MODES:
            group[m] = {k:fmean(x[c][m][k] for x in series) for k in series[0][c][m]}
        if c=='stable':
            continue
        eff = effects[c] = {}
        for a,b in CONTRASTS:
            v = eff[a+'_minus_'+b] = {}
            for f in (('D','S') if c=='patch' else ('D','S','U','N','T')):
                ds = [x[c][a][f]-x[c][b][f] for x in series]
                v[f] = paired(ds,draws,WIDTH,strict=True)
    require(sum(len(y) for v in effects.values() for y in v.values())==WIDTH,'interval count')
    def upper(c,f):
        return effects[c]['local_minus_adaptive220'][f]['interval'][1]
    passes = (all(upper('exchange',k)<0 for k in ('D','S','U','T')) and upper('exchange','N')<=.01
              and all(upper(c,'D')<=.005 and upper(c,'S')<=.01 for c in ('isolated','cycle','patch')))
    return dict(actions=len(series)*len(CASES)*len(MODES)*T, seeds=len(series),reps=reps,
                family=WIDTH, means=means, comparisons=effects, candidate=passes)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    p.add_argument('--jobs',type=int,default=1)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--check',action='store_true')
    g.add_argument('--sample',action='store_true')
    opts=p.parse_args()
    raw,summary=(opts.out/(TAG+x) for x in ('.jsonl.gz','.json'))
    require(digest(HERE/'warning_plan220.md')==PLAN,'changed plan')
    if opts.sample:
        first=next(load_rows(raw))
        require(jsonline(first)==jsonline(simulate(jobs()[0])),'seed replay')
        print('First seed and 15 trajectories match')
    else:
        if not opts.check:
            with ProcessPoolExecutor(opts.jobs) as pool:
                save_rows(raw, pool.map(simulate,jobs()))
        q = dict(archive=digest(raw), **summarize(load_rows(raw)))
        if opts.check:
            require(q==json.loads(summary.read_bytes()),'probe statistics')
        else:
            save_json(summary,q)
        print('Actions',q['actions'],'general warning criterion',q['candidate'])
