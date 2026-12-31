"""Offline checks of finite-population dependence and stale-record coverage.

No counts or state from this file enter the pair rule or development.  The
second part is descriptive and uses all remembered records, not action-level
causal effects.  The first part is exact enumeration, unrelated to policy.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from audit217 import require
from data219 import HERE, digest, load_rows, save_json
from rival_study221 import CASES, RULES, T, calendar, confirm, files, jobs, locked, reconstruct, transfer


def evidence():
    """Preselect sites 0,1,2. Draw the hidden subset before any inspection."""
    fixed=[(2,F(1))]
    varying=[(i,F(1,5)) for i in range(5)]
    def sample(ms):
        for m,q in ms:
            sets=list(combinations(range(4),m))
            for s in sets:
                yield s,q/len(sets)
    # Two disjoint local pairs, one pair selected. Two positives can only come
    # from the same pair. Their status says nothing in favour of site 2.
    region=[((0,1),F(1,2)),((2,3),F(1,2))]
    out={}
    for name,events in [('fixed',list(sample(fixed))),('varying',list(sample(varying))),
                        ('region',region)]:
        def p(*keys):
            return sum((q for sub,q in events if set(keys)<=set(sub)),F(0))
        require(p()==1 and p(0)==p(1)==p(2)==F(1,2),'unmatched marginals')
        positive=p(0,1)
        out[name]=[str(x) for x in (positive, positive-p(0)*p(1),
                                    positive/p(0),p(0,1,2)/positive)]
    require(out=={'fixed':['1/6','-1/12','1/3','0'],
                  'varying':['1/3','1/12','2/3','3/4'],
                  'region':['1/2','1/4','1','0']},'dependence enumeration')
    return dict(columns=['p01','cov01','p1_if_0','p2_if_01'],models=out)


def grouping(i):
    for x in (3,6,12,24,48):
        if i<=x:
            return f'to{x}'
    raise AssertionError('invalid anchor age')


def contact(record,root,clock,policy):
    """Rebuild the transient lease from accepted successes. Count old entries
       even if unreachable, on cooldown, or on steps with an existing commitment.
    """
    horizon=RULES[policy][1]
    history=record['code']
    require(len(history)==T,'unplanned time base')
    rows=reconstruct(root,clock,history,0)
    counts={}
    h=sha256()
    lease=None
    receipts={}
    for index,(packet,code) in enumerate(zip(rows,history,strict=True)):
        n=index+1
        site,got,units=packet[3],packet[7],packet[9]
        token=0
        if lease:
            origin,a,b=lease
            age=n-origin
            require(1<=age<=horizon,'expired lease')
            token=25*origin+5*a+b
            table=clock[index][2]
            for prior,(old,at) in receipts.items():
                if old not in (a,b) or at>=origin:
                    continue
                label='unchanged' if old==table[prior] else 'swapped' if table[prior] in (a,b) else 'other'
                for key in ('all',grouping(age)):
                    counts.setdefault(key,Counter())[label]+=1
                if prior==site and got:
                    counts.setdefault('delivered',Counter())[label]+=1
            if age==horizon:
                lease=None
        h.update(transfer.FRAME.pack(code,token,site,*packet[0][1],*units))
        if not got:
            continue
        role=units.index(max(units))
        previous=receipts.get(site)
        receipts[site]=role,n
        if not previous:
            continue
        old,at=previous
        if lease and at<lease[0] and old in lease[1:] and role in lease[1:]:
            if role==old and policy!='open12':
                lease=None
        elif old!=role:
            lease=n,old,role
    require(h.hexdigest()==record['signature'],'invalid episode replay')
    return counts


def run(directory):
    winner,_=locked(directory)
    raw,summary=files(directory,False)
    summary=json.loads(summary.read_bytes())
    require(summary['archive']==digest(raw) and summary['winner']==winner,'wrong cohort')
    scene={c:{} for c in CASES}
    for (seed,stream),row in zip(jobs(False),load_rows(raw),strict=True):
        require((seed,stream)==(row['seed'],row['stream']),'wrong assignment')
        original,clocks,_,_=transfer.numeric_calendar(seed)
        for case in CASES:
            if case in ('clean','patch'):
                base,clock=calendar(seed,case,T)
            elif case in transfer.CASES:
                base,clock=original,clocks[case]
            else:
                base,clock=confirm.schedule(seed,case)
            q=contact(row['paths'][case]['rival221'],base,clock,winner)
            for age,counts in q.items():
                scene[case].setdefault(age,Counter()).update(counts)
    totals={}
    for case,groups in scene.items():
        require(sum((v for k,v in groups.items() if k.startswith('to')),Counter())==groups['all'],
                'missed or repeated bin',case)
        require(groups.get('delivered',Counter()) <= groups['all'],'impossible deliveries')
        for key,counts in groups.items():
            totals.setdefault(key,Counter()).update(counts)
    return dict(selected=winner,counts=scene,totals=totals,exact=evidence(),
                source=digest(HERE/'rival_probe221.py'),archive=digest(raw))


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=HERE)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--exact',action='store_true')
    g.add_argument('--check',action='store_true')
    args=p.parse_args()
    if args.exact:
        print(json.dumps(evidence()))
    else:
        result=run(args.out)
        f=args.out/'rival_probe221.json'
        if args.check:
            require(json.loads(f.read_bytes())==result,'probe differs')
        else:
            save_json(f,result)
        print(result['selected'],result['totals'])
