"""Post-hoc information limit in the balanced same-history recovery forks.

This evaluator reads audit220 ledgers. No controller can call it. The two
continuations have equal analytic weight, not an inferred swap probability.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from functools import lru_cache
import json
from pathlib import Path
from statistics import fmean

import audit220 as audit
from check218 import physical, require
from data219 import HERE, digest, load_rows, save_json

H = audit.OPEN
N = audit.BLOCKS


@lru_cache(maxsize=4)
def distances(roads):
    out = []
    for s in range(len(roads)):
        d = [None]*len(roads)
        d[s] = 0
        queue = deque([s])
        while queue:
            x = queue.popleft()
            for y in roads[x]:
                if d[y] is None:
                    d[y] = d[x]+1
                    queue.append(y)
        require(None not in d and max(d)<=10, 'map outside proof')
        out.append(tuple(d))
    return tuple(out)


@lru_cache(maxsize=40)
def bellman(roads, roles, u, v):
    """Independent backward recursion, all values in half-step units."""
    size = len(roads)
    # With at most 0 actions remaining all delays are zero (right censoring).
    known = [[0]*size for _ in range(2)]
    blind = [0]*size
    for _ in range(H):
        new = [[0 if roles[s]==k else 1+min(old[t] for t in adj)
                for s,adj in enumerate(roads)] for old,k in zip(known,(u,v))]
        nxt = []
        for s,adj in enumerate(roads):
            z = 2+min(blind[t] for t in adj)
            if roles[s] in (u,v):
                # Reveal costs one press only on the branch still waiting.
                z = min(z,1+known[int(roles[s]==u)][s])
            nxt.append(z)
        known, blind = new, nxt
    return tuple((x+y,z) for x,y,z in zip(*known,blind,strict=True))


def solve(roads, roles, s, u, v, prefix, forced, j, x, tr, tw):
    """All comparisons use integers or exact half-integers."""
    require(0<=prefix<=2 and u!=v and j==min(tr,tw) and 0<=max(tr,tw)<=H, 'time or targets')
    d = distances(roads)
    left = [i for i,z in enumerate(roles) if z==u]
    right = [i for i,z in enumerate(roles) if z==v]
    choices = left+right

    def near(start, group):
        return min(d[start][k] for k in group)

    def extra(k):
        return 1+near(k,right if k in left else left)

    avg = (tr+tw)/2
    sign = 0
    if j==H:
        require(x is None and not forced, 'missing intervention')
        after, spent = H, 0
    else:
        require(x in choices and (x in left)==(tr<tw), 'revealing target')
        require(tr!=tw and j>=prefix+d[s][x], 'inconsistent arrival')
        spent = min(H-j, extra(x))
        sign = 1 if x in left else -1
        after = j+spent/2
    if forced:
        require(j==prefix and x==s, 'initial commitment')
        informed = blind = after
    else:
        informed = prefix+(near(s,left)+near(s,right))/2
        blind = prefix+min(d[s][i]+extra(i)/2 for i in choices)
        k,b = bellman(roads,roles,u,v)[s]
        require((k,b)==(2*(informed-prefix),2*(blind-prefix)), 'backward solution mismatch')
        require(blind>=informed+.5, 'hidden-state lower bound')
    require(0<=informed<=blind<=after<=avg<=H, 'disordered waiting times')
    result = dict(informed=informed,hidden=blind-informed,before=after-blind,
                  later=avg-after,avg=avg,restored=tr,swapped=tw,first=j,
                  directed_route=sign*spent,directed_later=sign*2*(avg-after))
    require(sum(result[k] for k in ('informed','hidden','before','later'))==avg and
            result['directed_route']+result['directed_later']==tw-tr,'identity')
    return result


def windows(row, calendar):
    state, ticks = calendar
    schedule = audit.pairs(row['seed'])
    before = []
    fact = []
    old = {}
    evidence = []
    for i,code in enumerate(row['ledger']):
        before.append(state)
        s = state[0]
        evidence.append(old.get(s))
        z = physical(state,ticks[i][0],i,code&7,(code>>3)&511)
        state = z[0]
        fact.append(audit.delivery(z[6]))
        if fact[-1]>=0:
            old[s]=(fact[-1],i)
    for b,(u,v) in enumerate(schedule):
        start = audit.WARM+b*audit.SPAN+audit.DOWN
        data = row['windows'][b]
        p = before[start]
        s = p[0]
        roads, buttons, roles = ticks[start][0][:3]
        zone = {k for k,r in enumerate(roles) if r in (u,v)}
        require(len(zone)==8 and all(p[2][k]<=start for k in zone),'station availability')
        prefix = 0
        forced = False
        while p[3]:
            i = start+prefix
            mandatory = abs(p[3])
            require((row['ledger'][i]&7)==mandatory, 'obligation not honored')
            z = physical(p,ticks[i][0],i,mandatory,0)
            p = z[0]
            if audit.delivery(z[6]) in (u,v):
                forced = True
                break
            prefix += 1
        twin = before[start]
        changed = []
        site = None
        first = H
        for step,code in enumerate(row['probes'][b*H:b*H+H]):
            i = start+step
            t0,t1 = ticks[i]
            require(t0[:3]==(roads,buttons,roles) and t0[:2]==t1[:2] and
                    not t0[3] and t0[3:]==t1[3:] and
                    all(j==(u if r==v else v if r==u else r)
                        for j,r in zip(t1[2],roles,strict=True)), 'asymmetric challenge')
            if first==H:
                require(twin==before[i] and code==row['ledger'][i], 'prior exposure')
            alt = physical(twin,t1,i,code&7,(code>>3)&511)
            got = audit.delivery(alt[6])
            changed.append(got)
            if first==H and got!=fact[i]:
                require({got,fact[i]}=={u,v},'unrelated observation')
                site,first = twin[0],step
            twin = alt[0]
        left = fact[start:start+H]
        tr,tw = (seq.index(u) if u in seq else H for seq in (left,changed))
        require((tr,tw)==(data['T'],data['swap']['T']) and
                ((first+1) if first<H else 0)==row['first'][b], 'archive disagreement')
        item = solve(roads,roles,s,u,v,prefix,forced,first,site,tr,tw)
        prior = evidence[start+first] if first<H else None
        group = 'unseen' if first<H else 'unobserved'
        if prior:
            require(prior[0]==left[first]!=changed[first] and prior[1]<start-audit.DOWN,
                    'station history does not identify a contradiction')
            group = 'contradiction'
        yield group,item,dict(forced=forced,initial_obligation=bool(before[start][3]),no_reveal=first==H,
                        first_u=tr<tw,first_v=tw<tr,no_followup=max(tr,tw)==H and first<H,
                        earliest_followup=first<H and item['later']==0)


def calculate(folder):
    archive = folder/audit.RECORDS
    rows = list(load_rows(archive))
    index = audit.validate(rows)
    per_arm = {m:[] for m in audit.ARMS}
    counters = {m:Counter() for m in audit.ARMS}
    subgroups = {m:{} for m in audit.ARMS}
    for seed in audit.SEEDS:
        clock = audit.calendar(seed)
        for m in audit.ARMS:
            block = []
            for group,item,stats in windows(index[seed,'restored',m],clock):
                block.append(item)
                counters[m].update(stats)
                subgroups[m].setdefault(group,[]).append(item)
            require(len(block)==N, 'missing fork')
            per_arm[m].append({k:fmean(x[k] for x in block) for k in block[0]})
    means = {m:{k:fmean(v[k] for v in blocks) for k in blocks[0]} for m,blocks in per_arm.items()}
    parts = {m:{g:dict(n=len(values),means={k:fmean(t[k] for t in values) for k in values[0]})
                for g,values in groups.items()} for m,groups in subgroups.items()}
    for m,x in means.items():
        c=counters[m]
        require(c['first_u']+c['first_v']+c['no_reveal']==N*len(audit.SEEDS),'fork counts')
        require(abs(x['directed_route']+x['directed_later']-x['swapped']+x['restored'])<1e-11,
                'aggregation')
    return dict(archive=digest(archive),weight=.5,horizon=H,pairs=N*len(rows)//len(audit.CASES),
                seeds=list(audit.SEEDS),means=means,counts={k:dict(v) for k,v in counters.items()},
                by_seed=per_arm,history=parts)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=HERE)
    p.add_argument('--check',action='store_true')
    opt=p.parse_args()
    result=calculate(opt.data)
    path=opt.data/'bounds220.json'
    if opt.check:
        require(json.loads(path.read_bytes())==result,'recovery bounds changed')
    else:
        save_json(path,result)
    print(result['pairs'],'paired branches')
    for m,a in result['means'].items():
        print(m,{k:round(v,5) for k,v in a.items()}, result['counts'][m])
