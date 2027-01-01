"""Replayable development and held-out tests of the independent pair rule, CPython 3.12."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

import audit220 as audit
import confirm220 as confirm
import transfer220 as transfer
from audit217 import Budget, require
from bench217 import static_checks
from check218 import calendar
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind220 import Individual220
from paired219 import reconstruct
from prev212 import Habitat212
from rival_rules221 import PairRule221, RULES
from scenes217 import World217
from stats220 import paired, resamples

CASES = ('exchange','isolated','cycle','mixed','district','pulses','clean','patch')
ARMS = ('rival221','adaptive220','local','confirm')
T = 1536
BASE = "0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975"
PLAN = "be4cf897322cd3f39e1b5b2a268d16bcfa7abf660639697c4c564a6121c2623a"
RULE_HASH = "6d42a19de55f5f230ac9cd85d0dc96b235a83ba88a33ababf13883a2e44bbdec"


def guard():
    require(digest(HERE/'rival_plan221.md')==PLAN and
            digest(HERE/'rival_rules221.py')==RULE_HASH and
            digest(HERE/'frozen220.json')==BASE, 'changed competitor or plan')
    transfer.check_lock()
    return {name:digest(HERE/name) for name in (
        'rival_plan221.md','rival_rules221.py','rival_study221.py','transfer220.py',
        'confirm220.py','warning220.py','stats220.py','frozen220.json')}


def jobs(dev):
    seq = Random(32188000 if dev else 32188001)
    return [(k,seq.getrandbits(64)) for k in
            (range(32180000,32180008) if dev else range(32181000,32181024))]


def subject(mode, stream):
    if mode in RULES:
        return PairRule221(mode,714,stream=stream)
    if mode=='rival221':
        from rival221 import Rival221
        return Rival221(714,stream=stream)
    return transfer.individual(mode,stream)


def stages(w, seed, case):
    """Use the calendars of 220, without changing any exposure."""
    if case in ('clean','patch'):
        return [(T,None,None)]
    if case in transfer.CASES:
        return transfer.interventions(w,seed,case)
    require(case in (*CASES,'stable'),'bad schedule')
    plan=[(192,w.law,audit.CLEAR)]
    mixed=confirm.mixed_incidents(seed,w.law) if case=='mixed' else None
    for i in range(20):
        down,change=(mixed[i] if mixed else confirm.w.incident(seed,i,w.law,case))
        plan.extend([(24,w.law,down),(32,change,audit.CLEAR),(24,w.law,audit.CLEAR)])
    return plan+[(128,w.law,audit.CLEAR)]


def active(a, n):
    if not isinstance(a,PairRule221) or a.pair is None:
        return 0
    x,y,t=a.pair
    return 0 if n>t+a.span else 25*t+5*x+y


def trial(seed, stream, mode, case):
    a = subject(mode,stream)
    moving = case in ('clean','patch')
    w = World217(seed,case) if moving else Habitat212(seed,'pristine')
    program = stages(w,seed,case)
    book,lottery = Budget(), Random(f'IDDCD217/benefit/{stream}')
    frame,facts,codes = sha256(),{},[]
    with patch.object(Habitat212,'__getattribute__',audit.NoWorld.read):
        audit.NoWorld.test(w)
        for length,rule,outage in program:
            if w.t>=T:
                break
            if not moving:
                w.law=rule
            for _ in range(min(length,T-w.t)):
                n,s,d=w.t+1,w.public,w.gaps
                before,old,reads=a.wm.service,a.provisional,a.queries215
                pair=active(a,n)
                cmd=audit.NoWorld.call(a.decide,s,d)
                static_checks(a,a.last,cmd,s,old)
                require(a.wm.service is before and a.t==n-1,'transient override')
                tokens=book.track(a,s,cmd,n)
                vote=a._view['offer']
                grant=0
                if vote is not None:
                    grant=1+int(vote['kind']=='cross')+2*int(vote['chosen'])
                    require(vote['kind'] in ('recall','cross') and vote['start']==n
                            and .1<=vote['p']<=.9 and vote['chosen']==(lottery.random()<vote['p']),
                            'unregistered draw',n)
                require(a.queries215-reads==(grant==3) and a._view['started']==(grant==4),
                        'call mismatch',n)
                code=cmd+8*tokens+4096*grant
                r=w.step(cmd,tokens) if moving else audit.settle(w,cmd,tokens,outage)[0]
                audit.NoWorld.call(a.receive,r)
                if any(r.intake):
                    facts[s.site]=(audit.delivery(r.intake),n-1)
                record=a.wm.service.get(s.site)
                require(a.t==n and len(facts)==len(before)
                        and (None if not record else (record[0],record[2]))==facts.get(s.site),
                        'hypothesis asserted as fact',n)
                frame.update(transfer.FRAME.pack(code,pair,transfer.SITE[s.site],*r.gaps,*r.intake))
                codes.append(code)
    require(w.t==T and a.benefit.coins.getstate()==lottery.getstate(),'time or coin mismatch')
    return dict(code=codes,signature=frame.hexdigest())


def simulate(job,arms):
    seed,stream=job
    return dict(seed=seed,stream=stream,
                paths={c:{m:trial(seed,stream,m,c) for m in arms} for c in CASES})


def replay(data,root,ticks,rule):
    """Get all pressure outcomes and the remembered anchor independently of subject code."""
    require(len(data['code'])==T,'truncated trajectory')
    trail=reconstruct(root,ticks,data['code'],0)
    h=sha256()
    state={}
    length=0 if rule is None else int(rule.removeprefix('open').removeprefix('swap').removeprefix('hide'))
    first=None
    start=until=used=alerts=aborted=peak=0
    current=[0]*5
    for n,(row,code) in enumerate(zip(trail,data['code'],strict=True),1):
        site,values,delivered=row[3],row[0][1],row[9]
        live=n<=until
        m=25*start+index if live else 0
        used+=int(live)
        h.update(transfer.FRAME.pack(code,m,site,*values,*delivered))
        current=[x+1 if g>=.75 else 0 for x,g in zip(current,values,strict=True)]
        peak=max(peak,*current)
        if not row[7]:
            continue
        role=delivered.index(max(delivered))
        if site in state:
            prev,at=state[site]
            if prev!=role:
                first=first or n
            if rule:
                redundant=n<until and {prev,role}<=affected and at<start
                if prev!=role and not redundant:
                    start,until=n,n+length
                    index=5*prev+role
                    affected={prev,role}
                    alerts+=1
                elif redundant and prev==role and rule!='open12':
                    until=n
                    aborted+=1
        state[site]=role,n
    require(h.hexdigest()==data['signature'],'physical or evidence reconstruction',rule)
    return dict(D=fmean(x[1] for x in trail),S=fmean(x[2] for x in trail),Y=peak,
                active=used,alerts=alerts,aborted=aborted),first


def score(row,job,arms,winner):
    require((row['seed'],row['stream'])==job and set(row['paths'])==set(CASES),'bad grid')
    k=job[0]
    report={}
    base,cal,_,_=transfer.numeric_calendar(k)
    for case in CASES:
        group=row['paths'][case]
        require(set(group)==set(arms),'missing controls',case)
        if case in ('clean','patch'):
            start,clock=calendar(k,case,T)
        elif case in transfer.CASES:
            start,clock=base,cal[case]
        else:
            start,clock=confirm.schedule(k,case)
        report[case]={}
        for mode in arms:
            option=mode if mode in RULES else winner if mode=='rival221' else None
            metrics,first=replay(group[mode],start,clock,option)
            if mode==arms[0]:
                end=first
            require(first==end and group[mode]['code'][:end]==group[arms[0]]['code'][:end],
                    'mismatch before change',k,case,mode)
            report[case][mode]=metrics
    return report


def aggregate(file,dev,choice=None,source=None):
    arms=tuple(RULES) if dev else ARMS
    rows=[score(row,j,arms,choice) for row,j in zip(load_rows(file),jobs(dev),strict=True)]
    by_case={c:{m:{key:fmean(r[c][m][key] for r in rows) for key in rows[0][c][m]}
                for m in arms} for c in CASES}
    markers=('D','S','Y')
    by_seed=[{m:{f:fmean(x[c][m][f] for c in CASES) for f in markers} for m in arms} for x in rows]
    means={m:{f:fmean(r[m][f] for r in by_seed) for f in markers} for m in arms}
    common=dict(source=source,archive=digest(file),actions=len(rows)*len(CASES)*len(arms)*T,
                seeds=len(rows),means=means,conditions=by_case)
    if dev:
        cost={m:means[m]['D']+means[m]['S'] for m in arms}
        return dict(common,objective=cost,winner=min(arms,key=cost.get))
    draws=resamples(len(rows),32188002)
    criteria={'D':.005,'Y':12.,'S':0.}
    effects={m:{f:paired([x['rival221'][f]-x[m][f] for x in by_seed],draws,9,
                        criteria[f],strict=f=='S') for f in markers} for m in arms[1:]}
    return dict(common,winner=choice,comparisons=effects,reps=len(draws),family=9,
                conditions_met={m:all(e['passed'] for e in tab.values()) for m,tab in effects.items()})


def files(directory,dev):
    tag='rival_develop221' if dev else 'rival_validate221'
    return directory/(tag+'.jsonl.gz'),directory/(tag+'.json')


def locked(directory):
    from rival221 import SELECTED
    raw,summary=files(directory,True)
    plan=guard()
    data=json.loads(summary.read_bytes())
    require(data['winner']==SELECTED and data['archive']==digest(raw)
            and data['source']==plan,'dev or selected rule changed')
    return SELECTED,dict(plan,selection=digest(HERE/'rival221.py'),development=digest(summary))


def execute(directory,dev,check=False):
    source=guard()
    winner=None
    if not dev:
        winner,source=locked(directory)
    raw,summary=files(directory,dev)
    if not check:
        def traces():
            for j in jobs(dev):
                print('development' if dev else 'validation',j[0],flush=True)
                yield simulate(j,tuple(RULES) if dev else ARMS)
        save_rows(raw,traces())
    report=aggregate(raw,dev,winner,source)
    if check:
        require(json.loads(summary.read_bytes())==report,'report mismatch')
    else:
        save_json(summary,report)
    print(report['actions'],report['winner'],report.get('objective',report.get('conditions_met')))


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=HERE)
    g=p.add_mutually_exclusive_group(required=True)
    for name in ('develop','validate','check','sample'):
        g.add_argument('--'+name,action='store_true')
    opt=p.parse_args()
    if opt.sample:
        winner,_=locked(opt.out)
        row=next(load_rows(files(opt.out,False)[0]))
        job=jobs(False)[0]
        require((row['seed'],row['stream'])==job,'validation seed')
        for m in ARMS:
            for case in ('exchange','patch'):
                require(row['paths'][case][m]==trial(*job,m,case),'trajectory mismatch')
        print('Eight trajectories matched for',winner)
    elif opt.check:
        for dev in (True,False):
            execute(opt.out,dev,True)
    else:
        execute(opt.out,opt.develop)


if __name__=='__main__':
    main()
