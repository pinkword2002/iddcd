"""Test two corroborating stations on fresh subjects. This is not the deployed rule."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from check218 import require
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from mind220 import Individual220
import warning220 as w
from stats220 import paired, resamples, REPS

PLAN = '0b2e373474d685668b1170c1183e8706586423c0e408063e171cede750a041f2'
T, H = w.T, w.H
TAG = 'confirm220'
ARMS = ('adaptive220','local','confirm')
CASES = ('stable','isolated','exchange','cycle','patch','mixed')
PAIRS = (('confirm','adaptive220'),('confirm','local'),('local','adaptive220'))
START, N, WIDTH = 2207600, 96, 81


class Confirm(Individual220):
    def __init__(self, mode, stream):
        require(mode=='confirm','invalid rule')
        super().__init__(714,stream=stream)
        self.cut = [-1]*5
        self.warn = [-1]*5
        self.changes = {}
        self.mask = 0

    def _navigate(self, o, d):
        old = self.wm.service
        self.mask = 0
        if max(self.warn)<0 or self.t>=max(self.warn)+H:
            return super()._navigate(o,d)
        view = old.copy()
        for site,record in old.items():
            j, _, last, _ = record
            if last+1 < self.cut[j] and self.t < self.warn[j]+H:
                view[site] = (None,*record[1:])
                self.mask |= 1<<w.SITE[site]
        self.wm.service = view
        try:
            return super()._navigate(o,d)
        finally:
            self.wm.service = old

    def change(self,site,prev,new):
        self.changes.pop(site,None)
        if prev is None or prev==new:
            return
        times = [n for a,b,n in self.changes.values() if
                 (a,b)==(prev,new) and 1<=self.t-n<=H]
        if times:
            for j in (prev,new):
                self.cut[j] = max(times)
                self.warn[j] = self.t
        self.changes[site] = (prev,new,self.t)

    def receive(self,r):
        record = self.wm.service.get(r.site)
        super().receive(r)
        if any(r.intake):
            self.change(r.site,record[0] if record else None,self.wm.service[r.site][0])


def jobs():
    rng=Random(2209525)
    return [(k,rng.getrandbits(64)) for k in range(START,START+N)]


def mix(k):
    rng = Random(f'confirm220/{k}')
    counts = list(range(5))*4
    rng.shuffle(counts)
    return rng,counts


def mixed_incidents(k,orig):
    rng,counts = mix(k)
    output=[]
    for (u,v),count in zip(w.pressure.pairs(k),counts,strict=True):
        changed = orig.copy()
        for a,b in ((u,v),(v,u)):
            pool = [s for s in w.SITES212 if orig[s][0]==a]
            selected = rng.sample(pool,count)
            for site in selected:
                changed[site]=(b,orig[site][1])
        output.append((w.pressure.affected(orig,u,v),changed))
    return output


def path(k, stream, case, mode):
    # Isolated processes reuse exactly the same audited simulator as warning220.
    # The two hooks below only choose the challenge and install the treatment.
    def apply():
        if mode=='confirm':
            with patch.object(w,'WarningProbe',Confirm):
                return w.path(k,stream,case,mode)
        return w.path(k,stream,case,mode)
    if case!='mixed':
        return apply()
    stages=[]
    def incident(seed,index,orig,name):
        require(seed==k and name=='mixed','wrong incident')
        if not stages:
            stages.extend(mixed_incidents(k,orig))
        return stages[index]
    with patch.object(w,'incident',incident):
        return apply()


def simulate(job):
    k,stream=job
    return dict(seed=k,stream=stream,
                cases={c:{m:path(k,stream,c,m) for m in ARMS} for c in CASES})


def schedule(k,case):
    if case!='mixed':
        return w.schedule(k,case)
    root,ticks=w.pressure.calendar(k)
    ordinary = [a for a,_ in ticks]
    roles = ordinary[0][2]
    rng = Random('confirm220/'+str(k))
    counts = [0,1,2,3,4]*4
    rng.shuffle(counts)
    for b,(u,v) in enumerate(w.pressure.pairs(k)):
        count=counts[b]
        changed=list(roles)
        for old,new in [(u,v),(v,u)]:
            source = tuple(i for i,r in enumerate(roles) if r==old)
            for ix in rng.sample(source,count):
                changed[ix]=new
        require(sum(x!=y for x,y in zip(changed,roles,strict=True))==2*count,
                'invalid exchange size')
        begin = w.pressure.WARM+b*w.pressure.SPAN+w.pressure.DOWN
        for i in range(begin,begin+w.pressure.OPEN):
            row=ordinary[i]
            ordinary[i]=(*row[:2],tuple(changed),*row[3:])
    return root,ordinary


def inspect(record,mode,k,case,clock):
    """Recover confirmations from public actions using a reverse history scan."""
    history, masks = record['actions'],record['masks']
    require(len(history)==len(masks)==T and mode in ARMS, 'bad roster')
    trail=w.reconstruct(*clock,history,0)
    sha=sha256()
    facts, receipts, alerts={},[],{}
    first=events=confirmed=masked=entries=0
    ages=[0]*5
    peak=0
    for t,(x,bits) in enumerate(zip(trail,masks,strict=True),1):
        should=sum(1<<s for s,(j,h) in facts.items() if j in alerts and
                   h<alerts[j][0] and t<=alerts[j][1]+H)
        require(bits==should, 'bad warning at', k,case,mode,t)
        masked+=bool(bits)
        entries+=bits.bit_count()
        sha.update(w.PACK.pack(*x[0][1]))
        ages=[a+1 if v>=.75 else 0 for a,v in zip(ages,x[0][1],strict=True)]
        peak=max(peak,*ages)
        if not x[7]:
            continue
        site=x[3]
        new=next(j for j,y in enumerate(x[9]) if y)
        old=facts[site][0] if site in facts else None
        if old is not None and old!=new:
            events+=1
            if mode=='local':
                alerts[old]=alerts[new]=(t,t)
                first=first or t
            if mode=='confirm':
                seen={site}
                for r,s,a,b in reversed(receipts):
                    if r<t-H:
                        break
                    if s not in seen and (old,new)==(a,b):
                        alerts[old]=alerts[new]=(r,t)
                        confirmed+=1
                        first=first or t
                        break
                    seen.add(s)
        facts[site]=(new,t)
        receipts.append((t,site,old,new))
    require(sha.hexdigest()==record['sha256'],'mismatched trajectory')
    stats=dict(D=fmean(x[1] for x in trail),S=sum(x[2] for x in trail)/T,Y=peak,
               changes=events,confirmed=confirmed,masked_ticks=masked,entries=entries)
    if case!='patch':
        U,Tm,Ns=[],[],[]
        for b,(u,_) in enumerate(w.pressure.pairs(k)):
            offset=192+80*b+24
            window=trail[offset:offset+32]
            U.extend(x[0][1][u] for x in window)
            Ns.extend(x[0][1][j] for x in window for j in range(5) if j!=u)
            Tm.append(next((i for i,x in enumerate(window) if x[9][u]),32))
        stats.update(U=fmean(U),N=fmean(Ns),T=fmean(Tm))
    return stats,first


def verify(row,job):
    k,stream=job
    require((row['seed'],row['stream'])==job and set(row['cases'])==set(CASES),'wrong task')
    out={}
    for c in CASES:
        clock=schedule(k,c)
        table=out[c]={}
        arms=row['cases'][c]
        require(set(arms)==set(ARMS),'missing competitor')
        for m in ARMS:
            values,first=inspect(arms[m],m,k,c,clock)
            table[m]=values
            upto=first or T
            require(arms[m]['actions'][:upto]==arms['adaptive220']['actions'][:upto],
                    'different before confirmation',k,c,m)
            if c=='stable':
                require(not values['changes'] and not first and arms[m]==arms['adaptive220'],
                        'stable negative control')
    return out


def summarize(rows,roster=None,reps=REPS):
    roster=jobs() if roster is None else roster
    data=[verify(r,j) for r,j in zip(rows,roster,strict=True)]
    draws=resamples(len(data),2209925,reps)
    means,effects={},{}
    for c in CASES:
        means[c]={m:{f:fmean(d[c][m][f] for d in data) for f in data[0][c][m]} for m in ARMS}
        if c=='stable':
            continue
        group=effects[c]={}
        for a,b in PAIRS:
            diff=group[a+'_minus_'+b]={}
            for key in (('D','S','Y') if c=='patch' else ('D','S','Y','U','N','T')):
                diff[key]=paired([x[c][a][key]-x[c][b][key] for x in data],draws,WIDTH,strict=True)
    require(sum(len(s) for g in effects.values() for s in g.values())==WIDTH,'contrast count')
    gates={}
    for c,g in effects.items():
        tab=g['confirm_minus_adaptive220']
        def hi(f):
            return tab[f]['interval'][1]
        gates[c]=hi('Y')<=12 and ((all(hi(f)<0 for f in ('D','S','U','T')) and hi('N')<=.01)
                           if c=='exchange' else hi('D')<=.005 and hi('S')<=.01)
    return dict(conditions=gates,candidate=all(gates.values()),seeds=len(data),reps=reps,
                actions=len(data)*T*len(CASES)*len(ARMS),family=WIDTH,means=means,comparisons=effects)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=HERE)
    p.add_argument('--jobs', type=int, default=1)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--check',action='store_true')
    g.add_argument('--sample',action='store_true')
    opts=p.parse_args()
    require(digest(HERE/'confirm_plan220.md')==PLAN,'plan changed')
    raw,summary=(opts.out/(TAG+ext) for ext in ('.jsonl.gz','.json'))
    if opts.sample:
        item=next(load_rows(raw))
        require(jsonline(item)==jsonline(simulate(jobs()[0])),'first seed differed')
        print('First 18 trajectories regenerated')
    else:
        if not opts.check:
            with ProcessPoolExecutor(opts.jobs) as pool:
                save_rows(raw,pool.map(simulate,jobs()))
        result=dict(archive=digest(raw),plan=PLAN,**summarize(load_rows(raw)))
        if opts.check:
            require(result==json.loads(summary.read_bytes()),'confirmation summary differs')
        else:
            save_json(summary,result)
        print(result['actions'],result['conditions'],result['candidate'])
