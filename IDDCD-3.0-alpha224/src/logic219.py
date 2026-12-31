"""Six counterfactual paths in the *evaluator only*. No intervention is a live input.

I(A)-I(S) is the additional report-channel effect of taking the detour.
It does not measure the value of all information carried by a service outcome.
"""
from argparse import ArgumentParser
from collections import Counter, namedtuple
from copy import copy, deepcopy
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import floor, fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean

from mind218 import Individual218
from check218 import calendar, physical
from prev212 import SITES212
from scenes217 import SCENES, World217
from scope217 import Scope217

HERE = Path(__file__).resolve().parent
PLAN = '9cec26d068d023f78fcd06d5a05fcb015d481dc6559cf390454bc3db4a326de8'
ARMS = ('A+', 'A-', 'S+', 'S-', 'Q+', 'Q-')
VIEWS = ('A', 'S', 'Q')
TIMES = (12, 32)
WINDOW, H, STEPS, REPS = 6, 32, 1024, 100000
VERSIONS = (218, 219)
INDEX = {u: i for i, u in enumerate(SITES212)}
ALPHA = 'abcdefghijklmnopqrst'
LABEL = {'global':'g','local':'l','clear':'c','unknown':'u'}
FAMILY = tuple(f'{k}{n}' for n in TIMES for k in ('total', 'IA', 'extra', 'slot', 'other')) + ('accA', 'accExtra')
MULTIPLE = len(VERSIONS) * len(FAMILY)
BUDGET = 32
# Slots in an actual tick. truth and noise are for the evaluator alone.
Tick = namedtuple('Tick', 'r o d rates noise truth action tokens event launch timing close '
                           'label pglobal loss usable spill fee base')
CORE = ('prev212', 'world213', 'world214', 'models214', 'monitor214', 'trust214',
        'letta215', 'memory215', 'mind215', 'regulator216', 'mind216',
        'scenes214', 'scenes217', 'scope217', 'benefit217', 'mind217', 'foresight218', 'mind218', 'check218')


def require(ok, *why):
    if not ok:
        raise ValueError(why)


def near(a, b):
    require(isclose(a, b, abs_tol=3.e-13, rel_tol=0.), 'inexact identity', a, b)


def dump(data):
    return json.dumps(data, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(',', ':'))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def example():
    """Two exactly observationally identical policies, different masked effects."""
    b0, amount, threshold = Fraction(1, 2), Fraction(2, 5), Fraction(1, 4)
    data = []
    for bit in (0, 1):
        after = b0 - bit*amount
        explicit, physical = bit, int(after < threshold)
        require(explicit == physical, 'not observationally equivalent')
        loss = lambda act: b0 - act*bit*amount
        data.append(dict(bit=bit, gap=after, act=explicit, natural=loss(explicit),
                         hidden_receipt_policy=loss(0), hidden_gap_policy=loss(physical)))
    means = {k: sum(x[k] for x in data)/2 for k in
             ('natural', 'hidden_receipt_policy', 'hidden_gap_policy')}
    return dict(histories=[{k:str(v) for k,v in x.items()} for x in data],
                expected_loss={k:str(v) for k,v in means.items()},
                value=[str(means[k]-means['natural']) for k in
                       ('hidden_receipt_policy', 'hidden_gap_policy')])


def controller(v):
    if v == 218:
        return Individual218
    if v == 219:
        from mind219 import Individual219
        return Individual219
    raise ValueError(v)


def sources(v):
    require(digest(HERE / 'logic_plan219.md') == PLAN, 'plan changed')
    controller(v)
    files = [name+'.py' for name in CORE]
    # Include runtime dependencies newly imported by 219 and no other trial files.
    if v == 219:
        import ast
        todo, seen = ['mind219'], set()
        while todo:
            key = todo.pop()
            if key in seen or not key.endswith('219') or not (HERE/(key+'.py')).is_file():
                continue
            seen.add(key)
            for node in ast.walk(ast.parse((HERE/(key+'.py')).read_text())):
                if isinstance(node, ast.ImportFrom) and node.module:
                    todo.append(node.module)
                elif isinstance(node, ast.Import):
                    todo.extend(x.name for x in node.names)
        files += [key+'.py' for key in sorted(seen)]
    files += ['vendor/mem0/scoring.py', 'logic_plan219.md', 'logic219.py',
              'IDDCD-core-designs.md', 'IDDCD-six-way-interaction.md']
    return {name:digest(HERE/name) for name in files}


def design(v):
    offset = VERSIONS.index(v)
    rng = Random(2196900 + offset)
    k = 2196000 + 100*offset
    return [(v,seed,s,rng.getrandbits(64)) for seed in range(k, k+64) for s in SCENES]


class WithoutVote(Scope217):
    """Only the report's view is filtered. Its input ledger is never erased."""
    def __init__(self, src, start, origin):
        require(type(src) is Scope217 and src.clock < start, 'not a fresh Scope217')
        self.__dict__.update(deepcopy(vars(src)))
        self.hidden, self.start, self.origin = None, start, origin

    def observe(self, t, site, failed):
        if self.hidden is None and site != self.origin and self.start <= t < self.start+WINDOW:
            self.hidden = t
        return super().observe(t, site, failed)

    def report(self, t, site):
        if self.hidden is None or t-self.hidden >= self.LOOKBACK:
            return super().report(t, site)
        view = copy(self)
        view.events = tuple(e for e in self.events if e[0] != self.hidden)
        return Scope217.report(view, t, site)


def tick(a, w, forced=None):
    o, d, rates, old, noise = w.public, w.gaps, w.rates, a.provisional, w.draw
    t = w.t+1
    truth = None
    if w.schedule in ('patch', 'outage'):
        truth = 'g' if len(w.affected) == len(SITES212) else 'l' if w.affected else 'c'
    prev_reads = a.queries215
    slots = tuple(i for i in a.benefit.cross_ticks if i > t-BUDGET)
    lock = a.timing218.until
    action = a.decide(o, d, force217=forced)
    detail = a.last
    require(not a.scanned and detail['expanded'] <= 6 and detail['valued'] <= 7 and
            detail['calls'] <= 1 and len(a.refs) <= 4, 'planning budget')
    if o.ready and o.meter is not None:
        require(action == 4+o.meter, 'meter')
    elif o.ready and old is not None and old[0] == o.site:
        require(action == 5-old[1] and detail['kind'] == 'trial', 'unfinished second key')
    if action in (4,5):
        require(o.ready, 'ineligible command')
    event = a._view['offer']
    bid = a._choice218
    require(a.queries215-prev_reads == int(bool(event and event['kind']=='recall' and event['chosen'])),
            'unassigned recall')
    require(bool(bid) == bool(event and event['kind']=='cross'), 'offer')
    launched = bool(bid and event['chosen'])
    if bid:
        require(t > lock and bid['start'] == t and bid['origin'] == o.site and
                event['start'] == t and bid['chosen'] == event['chosen'] and
                bid['p'] == event['p'] and a.timing218.until == t+WINDOW-1 and len(slots) < 4,
                'cross eligibility')
    if launched:
        require(action in (1,2,3), 'no launch')
        slots += (t,)
    require(tuple(a.benefit.cross_ticks) == slots, 'slot rolling limit')
    tokens = detail['tokens']
    r = w.step(action, tokens)
    charge = .0013*(action in (1,2,3)) + .003*(action in (4,5)) + .009*(action==6) + .000012*tokens
    fee = (charge,.008*o.weather,.0,.0,.005*(o.help==1))
    before = tuple(x+g+c for x,g,c in zip(d,rates,fee,strict=True))
    actual = tuple(min(1.,max(0.,b-u)) for b,u in zip(before,r.intake,strict=True))
    require(r.serial == t and r.site == o.site and r.action == action and fee == r.expense and
            actual == r.gaps, 'physical accounting')
    a.receive(r)
    closed = detail['kind'] == 'trial' or any(r.intake)
    require(bool(a._judgment217) == closed and a.t == w.t == t, 'receipt')
    report = a.scope217.report(t, o.site)
    if closed:
        require(a.scope217.events[-1] == (t, o.site, not any(r.intake)), 'deleted raw evidence')
    usable = sum(min(b,u) for b,u in zip(before,r.intake,strict=True))/5.
    spill = sum(max(0.,b-u-1.) for b,u in zip(before,r.intake,strict=True))/5.
    return Tick(r,o,d,rates,noise,truth,action,tokens,event,launched,bid,
                2 if any(r.intake) else int(closed),LABEL[report['label']],report['p_global'],
                sum(r.gaps)/5., usable, spill, charge/5., (sum(rates)+sum(fee[1:]))/5.)


def clone(a, w):
    agent, world = deepcopy((a,w), {id(a.port.bank):a.port.bank})
    require(agent.scope217.events is not a.scope217.events and
            agent.benefit.coins is not a.benefit.coins and world._shocks is not w._shocks,
            'nonisolated branch')
    return agent, world


def issue_slot(a, n):
    require(a.t == n and a.pending is None and a._choice218['start'] == n and
            not a._choice218['chosen'] and a.timing218.until == n+WINDOW-1,
            'slot requires a real decline')
    q = a.benefit.cross_ticks
    require(len(q) < 4 and n not in q, 'slot unavailable')
    q.append(n)


def trace(events):
    return dict(cmd=''.join(str(x.action) for x in events), tok=[x.tokens for x in events],
                site=''.join(ALPHA[INDEX[x.r.site]] for x in events),
                close=''.join(str(x.close) for x in events),
                labels=''.join(x.label for x in events),
                calls=''.join('0' if not x.event else str((3 if x.timing else 1)+int(x.event['chosen']))
                              for x in events))


def first(trace):
    return next((j+1 for j,(s,c) in enumerate(zip(trace['site'],trace['close'],strict=True))
                 if s != trace['site'][0] and c != '0'), H+1)


def amounts(events, h):
    z = events[:h]
    def weighted(field):
        return fsum(getattr(e, field)*(h-i) for i,e in enumerate(z))/h
    baseline = sum(z[0].d)/5.+weighted('base')
    income, ceiling, cost = weighted('usable'), weighted('spill'), weighted('fee')
    D = fmean(e.loss for e in z)
    near(D,baseline + cost-income-ceiling)
    return dict(D=D, intake=income, cap=ceiling, fee=cost, base=baseline)


def record(events):
    obj = trace(events)
    obj.update({str(h):amounts(events,h) for h in TIMES})
    return obj


def pair(a, w, facts):
    n = w.t+1
    inv = facts[0]
    require(len(facts)==H and inv.timing is not None, 'not an invitation')
    z = inv.timing
    result = dict(n=n, chosen=z['chosen'], p=z['p'], target=INDEX[z['target']],
                  due=z['deadline'], truth=facts[WINDOW-1].truth, branches={})
    positive = {}
    for name in ARMS:
        b, world = clone(a,w)
        masked = name[1] == '-'
        yes = name[0] == 'A'
        if masked:
            b.scope217 = WithoutVote(b.scope217, n, z['origin'])
        path = []
        for j in range(H):
            x = tick(b, world, yes if j == 0 else None)
            require(x.noise == facts[j].noise and x.rates == facts[j].rates and
                    x.truth == facts[j].truth and x.base == facts[j].base, 'exogenous divergence')
            if not j:
                require(x.timing == dict(z,chosen=yes) and x.event == dict(inv.event,chosen=yes),
                        'assignment changed proposal')
                if name[0] == 'Q':
                    issue_slot(b, n)
                    require(x == positive['S'][0], 'quota purchase changed the initial receipt')
            if 0 < j < WINDOW:
                require(not x.timing, 'exclusion')
            path.append(x)
        if not masked:
            positive[name[0]] = path
            if (yes and z['chosen']) or (name[0] == 'S' and not z['chosen']):
                require(path == facts, 'failed to reproduce factual action, receipt, and learning', n)
        else:
            unmasked = positive[name[0]]
            observed = next((n+i for i,e in enumerate(unmasked[:WINDOW])
                             if e.close and e.r.site != z['origin']), None)
            require(b.scope217.hidden == observed, 'mistimed diagnostic mask')
            if observed is None:
                require(path == unmasked, 'unexposed trajectory altered')
            else:
                k = observed-n
                require(path[:k] == unmasked[:k] and
                        path[k]._replace(label=unmasked[k].label,pglobal=unmasked[k].pglobal) ==
                        unmasked[k], 'intervention preceded evidence')
        result['branches'][name] = record(path)
    return result


def world(job, steps=STEPS):
    v, seed, scene, stream = job
    def fresh():
        return controller(v)(714,stream=stream), World217(seed,scene)
    a,w = fresh()
    events = [tick(a,w) for _ in range(steps)]
    a,w = fresh()
    pairs = []
    for i, e in enumerate(events):
        if e.timing and i+H <= steps:
            pairs.append(pair(a,w,events[i:i+H]))
        require(tick(a,w)==e, 'copy contaminated the original', i+1)
    row = dict(version=v,seed=seed,scene=scene,stream=stream,history=trace(events),pairs=pairs)
    validate(row,steps)
    return row


FIELDS = ('cmd', 'tok', 'site', 'close', 'labels', 'calls')


def prefix(trace, k):
    return {x:trace[x][:k] for x in FIELDS}


def code(trace, i):
    return (i + 1, SITES212[ALPHA.index(trace['site'][i])], trace['close'][i] == '1')


def reconstruct(trace, ticks, state, start=0, previous=None, branch=None):
    """Independent physical clock from the numeric seed. Rebuild the full ledger."""
    n = len(trace['cmd'])
    require(all(len(trace[k]) == n for k in FIELDS) and set(trace['calls']) <= set('01234'),
            'truncated path')
    cut = max(0, start-BUDGET+1)
    cmds = (previous['cmd'][cut:start] if previous else '')+trace['cmd']
    calls = (previous['calls'][cut:start] if previous else '')+trace['calls']
    quota = calls
    if branch and branch[0] == 'Q':
        quota = calls[:start-cut]+'4'+calls[start-cut+1:]
    seen = Scope217()
    if previous:
        for j in range(max(0,start-seen.LOOKBACK), start):
            if previous['close'][j] != '0':
                seen.events.append(code(previous, j))
    skip = first(trace) if branch and branch[1] == '-' else H+1
    if skip > WINDOW:
        skip = n+1
    states, ledgers = [], []
    d0 = fmean(state[1])
    for j, (action, tokens) in enumerate(zip(map(int,trace['cmd']),trace['tok'],strict=True)):
        i = j + start
        if not branch:
            states.append(state)
        before = state[1]
        s = state[0]
        b = ticks[i]
        state, loss, _, hit, closed, fee, intake, cost = physical(state,b,i,action,tokens)
        require(trace['site'][j] == ALPHA[s] and int(trace['close'][j]) == hit+closed,
                'physical replay mismatch')
        k = i-cut+1
        left = max(0,k-BUDGET)
        require(cmds.count('6',left,k)<=2 and calls.count('2',left,k)<=10 and
                quota.count('4',left,k)<=4, 'excessive consumption')
        if calls[k-1] in '34':
            require(set(calls[max(0,k-WINDOW):k-1]).isdisjoint('34') and
                    (calls[k-1]!='4' or action in (1,2,3)), 'invitation timing')
        if closed and j+1 != skip:
            seen.events.append((i+1,SITES212[s],not hit))
        report = seen.report(i+1,SITES212[s])
        require(trace['labels'][j] == LABEL[report['label']], 'unreproducible diagnostic')
        if branch:
            base = tuple(a+g+c for a,g,c in zip(before,b[4],cost,strict=True))
            effective = sum(min(a,u) for a,u in zip(base,intake,strict=True))/5.
            cap = sum(max(0.,a-u-1.) for a,u in zip(base,intake,strict=True))/5.
            ledgers.append((loss,effective,cap,fee/5.,(sum(b[4])+sum(cost[1:]))/5.))
            if j+1 in TIMES:
                info = trace[str(j+1)]
                near(info['D'],fmean(x[0] for x in ledgers))
                for ix,key in enumerate(('intake','cap','fee','base'),1):
                    cost0 = d0 if key=='base' else 0.
                    near(info[key],cost0+fsum(x[ix]*(j+1-k) for k,x in enumerate(ledgers))/(j+1))
                near(info['D'],info['base']+info['fee']-info['cap']-info['intake'])
    return states


def effects(case, h):
    branches = case['branches']
    values = {name:b[str(h)] for name,b in branches.items()}
    d = {k:v['D'] for k,v in values.items()}
    ia, iq, iskip = (d[k+'-']-d[k+'+'] for k in ('A','Q','S'))
    total, extra = d['S+']-d['A+'], ia-iskip
    slot, other = d['S-']-d['Q-'], d['Q-']-d['A-']
    slot_plus, other_plus = d['S+']-d['Q+'], d['Q+']-d['A+']
    near(total,extra+slot+other)
    near(total,slot_plus+other_plus)
    near(other_plus-other,ia-iq)
    near(slot_plus-slot,iq-iskip)
    diff = lambda key: values['A+'][key]-values['S+'][key]
    near(diff('base'),0.)
    income, expense, ceiling = diff('intake'), -diff('fee'), diff('cap')
    near(total, income+expense+ceiling)
    return dict(total=total,IA=ia,IQ=iq,IS=iskip,extra=extra,slot=slot,other=other,
                slot_plus=slot_plus,other_plus=other_plus,
                usable=income,expense=expense,ceiling=ceiling)


def validate(row, steps=STEPS):
    history = row['history']
    require(len(history['cmd']) == steps, 'bad factual length')
    agenda = [i+1 for i,c in enumerate(history['calls']) if c in '34' and i+H <= steps]
    require(agenda == [q['n'] for q in row['pairs']], 'selected invitations')
    init, ticks = calendar(row['seed'],row['scene'],steps)
    states = reconstruct(history,ticks,init)
    for q in row['pairs']:
        offset = q['n']-1
        branches = q['branches']
        require(q['chosen']==(history['calls'][offset]=='4') and set(branches)==set(ARMS)
                and .1<=q['p']<=.9 and 2<=q['due']<=6 and offset>0 and
                history['close'][offset-1]=='1' and 0<=q['target']<len(SITES212) and
                states[offset][0]!=q['target'], 'cross identity')
        real = branches['A+' if q['chosen'] else 'S+']
        require(all(history[k][offset:offset+H] == real[k] for k in FIELDS), 'realized path drift')
        truth = None
        if row['scene'] in ('patch', 'outage'):
            blocked = len(ticks[offset+WINDOW-1][3])
            truth = 'g' if blocked==len(SITES212) else 'l' if blocked else 'c'
        require(q['truth']==truth, 'assessed against the wrong clock')
        for arm,b in branches.items():
            require(len(b['cmd'])==H and b['calls'][0]==('4' if arm[0]=='A' else '3'),
                    'wrong assignment')
            reconstruct(b,ticks,states[offset],offset,history,arm)
        for arm in VIEWS:
            pos, neg = branches[arm+'+'],branches[arm+'-']
            pr, nr = first(pos),first(neg)
            require(pr == nr, 'suppression changed its own triggering closure')
            k = pr if pr <= WINDOW else H
            require(all(pos[f][:k]==neg[f][:k] for f in FIELDS if f!='labels')
                    and pos['labels'][:k-1]==neg['labels'][:k-1], 'pre-evidence difference')
            if pr > WINDOW:
                require(pos==neg, 'change without exposure')
        for sign in '+-':
            require(prefix(branches['Q'+sign],WINDOW)==prefix(branches['S'+sign],WINDOW),
                    'premature quota displacement')
        for h in TIMES:
            effects(q,h)


def accuracy(q):
    y = q['truth']
    if y is None:
        return {}
    hit = {k:int(b['labels'][WINDOW-1]==y) for k,b in q['branches'].items()}
    ia = hit['A+']-hit['A-']
    return {**hit,'accA':ia,'accExtra':ia-(hit['S+']-hit['S-'])}


def first_change(s,t):
    return next((j for j,(x,y) in enumerate(zip(s,t,strict=True),1) if x!=y),H+1)


def detail(q,h):
    b = q['branches']
    a, s = b['A+'],b['S+']
    i, j = first(a),first(s)
    diff = first_change(a['cmd'],s['cmd'])
    earlier = min(i,WINDOW+1) < min(j,WINDOW+1)
    y = effects(q,h)['total']
    r = dict(authorized=q['chosen'], receipt_A=i<=WINDOW, receipt_S=j<=WINDOW,
             earlier=earlier, earlier_harm=earlier and y<0, earlier_gain=earlier and y>0,
             first_action=diff==1, later_actions=a['cmd'][1:h]!=s['cmd'][1:h],
             pre_or_at_receipt=diff<=h and diff<=min(i,j), post_only=min(i,j)<diff<=h,
             unchanged=diff>h, favorable=y>0, harmful=y<0, no_effect=y==0)
    for arm in VIEWS:
        on, off = b[arm+'+'],b[arm+'-']
        changed = first_change(on['cmd'],off['cmd'])
        gain = off[str(h)]['D'] - on[str(h)]['D']
        labels = on['labels'][:h]!=off['labels'][:h]
        require(changed>first(on) or changed>h, 'action before intervention')
        if changed>h and on['tok'][:h]==off['tok'][:h]:
            require(gain==0, 'different gain for identical physical commands')
        r.update({arm+'_'+k:v for k,v in dict(shift_label=labels,
                  shift_action=changed<=h,shift_both=changed<=h and labels,
                  shift_D=gain!=0,gain=gain>0,harm=gain<0).items()})
    if q['truth'] is not None:
        c = accuracy(q)
        r.update(known=1,A_scope_improved=c['accA']>0,A_scope_worse=c['accA']<0,
                 A_scope_improved_same_action=c['accA']>0 and not r['A_shift_action'],
                 A_scope_improved_needs_worse=c['accA']>0 and r['A_harm'],
                 earlier_more_accurate_costlier=earlier and c['A+']>c['S+'] and y<0)
    return r


def summarize_cases(cases):
    if not cases:
        return {'n':0}
    rates = [accuracy(q) for q in cases if q['truth'] is not None]
    report = dict(n=len(cases),clock_n=len(rates),
                  accuracy_at_6={k:fmean(x[k] for x in rates) for k in rates[0]} if rates else {})
    for h in TIMES:
        vals = [effects(q,h) for q in cases]
        counts = Counter()
        for q in cases:
            counts.update(detail(q,h))
        arms = {k:fmean(q['branches'][k][str(h)]['D'] for q in cases) for k in ARMS}
        report[str(h)] = dict(D=arms,counts={k:int(x) for k,x in counts.items()},
                         effects={k:fmean(x[k] for x in vals) for k in vals[0]})
    return report


def quantile(x, p):
    loc = p*(len(x)-1)
    k = floor(loc)
    return x[k]+(x[k+1]-x[k])*(loc-k)


def inference(rows,v):
    per = {}
    for row in rows:
        per.setdefault(row['seed'],[]).extend(row['pairs'])
    blocks = []
    for seed,cases in per.items():
        block = dict(seed=seed,n=len(cases),known=sum(q['truth'] is not None for q in cases))
        for h in TIMES:
            vals = [effects(q,h) for q in cases]
            for k in ('total','IA','extra','slot','other'):
                block[k+str(h)] = fsum(x[k] for x in vals)
        acc = [accuracy(q) for q in cases if q['truth'] is not None]
        for k in ('accA','accExtra'):
            block[k] = sum(x[k] for x in acc)
        blocks.append(block)
    return blocks


def bootstrap(blocks,v):
    """The unit of resampling is a whole world seed across all five conditions."""
    rng = Random(2196910 + VERSIONS.index(v))
    size = len(blocks)
    idx = [tuple(rng.randrange(size) for j in range(size)) for _ in range(REPS)]
    out = {}
    for kind in ('n','known'):
        n = [r[kind] for r in blocks]
        totals = [sum(n[j] for j in draw) for draw in idx]
        for key in FAMILY:
            if key.startswith('acc') != (kind == 'known'):
                continue
            values = [r[key] for r in blocks]
            mean = fsum(values)/sum(n) if sum(n) else None
            verdict = 'uncertain'
            bounds = None
            if min(totals)>0:
                stats = sorted(fsum(values[j] for j in draw)/m for draw,m in zip(idx,totals))
                bounds = [quantile(stats,.025/MULTIPLE),quantile(stats,1.-.025/MULTIPLE)]
                if bounds[0]>0:
                    verdict = 'gain'
                elif bounds[1]<0:
                    verdict = 'harm'
            out[key] = dict(n=sum(n),mean=mean,interval=bounds,verdict=verdict)
    return out


def examples(rows):
    examples = {}
    want = ('earlier_harm','earlier_more_accurate_costlier','A_scope_improved_same_action',
            'A_scope_improved_needs_worse','A_gain','A_harm')
    for row in rows:
        for q in row['pairs']:
            stats = detail(q,12)
            for key in want:
                if key in examples or not stats.get(key):
                    continue
                raw = {name:dict(cmd=x['cmd'][:12],first=min(13,first(x)),
                                 scope=x['labels'][5],D=x['12']['D'])
                       for name,x in q['branches'].items()}
                examples[key] = dict(seed=row['seed'],scene=row['scene'],start=q['n'],
                                     truth=q['truth'],chosen=q['chosen'],branches=raw)
            if len(examples)==len(want):
                return examples
    return examples


def study(rows,v,full=True):
    require([(r['version'],r['seed'],r['scene'],r['stream']) for r in rows]==design(v),
            'incomplete or reordered cohort')
    cases = [q for row in rows for q in row['pairs']]
    censored = sum(sum(code in '34' for code in r['history']['calls'][-(H-1):]) for r in rows)
    blocks = inference(rows,v)
    summary = dict(sources=sources(v),version=v,episodes=len(rows),factual_steps=len(rows)*STEPS,
                   paired_steps=len(cases)*len(ARMS)*H,censored=censored,
                   overall=summarize_cases(cases),examples=examples(rows),blocks=blocks,
                   scenes={s:summarize_cases([q for row in rows if row['scene']==s
                                              for q in row['pairs']]) for s in SCENES})
    if full:
        summary['tests'] = bootstrap(blocks,v)
        for key, stat in summary['tests'].items():
            if stat['mean'] is None:
                continue
            if key.startswith('acc'):
                observed = summary['overall']['accuracy_at_6'][key]
            else:
                observed = summary['overall'][key[-2:]]['effects'][key[:-2]]
            near(observed,stat['mean'])
    return summary


def write_json(path,obj):
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(dump(obj)+'\n',encoding='utf-8')
    tmp.replace(path)


def produce(root,v):
    path = root/str(v)
    path.mkdir(parents=True,exist_ok=True)
    expected = sources(v)
    meta = path/'sources.json'
    if meta.exists():
        require(json.loads(meta.read_bytes())==expected,'cached files use another source tree')
    else:
        write_json(meta,expected)
    n = 0
    for i,job in enumerate(design(v),1):
        f = path/f'{i:03d}.json'
        if f.is_file():
            raw = json.loads(f.read_bytes())
            require(tuple(raw[k] for k in ('version','seed','scene','stream'))==job,'cache key')
        else:
            raw = world(job)
            write_json(f,raw)
        n += len(raw['pairs'])
        if i%10 == 0:
            print(v,'worlds',i,'pairs',n,flush=True)
    require(expected==sources(v),'controller changed during the trial')
    print(v,'all pairs',n,flush=True)


def head():
    return dict(plan=PLAN,steps=STEPS,window=WINDOW,horizons=list(TIMES),family=MULTIPLE,
                bootstrap=REPS,exact_example=example())


def collect(root,out):
    summary = head()
    archive = out/'logic219.jsonl.gz'
    partial = archive.with_suffix('.part')
    with partial.open('wb') as sink,gzip.GzipFile(filename='',fileobj=sink,mode='wb',
                                                 compresslevel=7,mtime=0) as gz:
        for v in VERSIONS:
            path = root/str(v)
            require(json.loads((path/'sources.json').read_bytes())==sources(v),'sources',v)
            rows = []
            for i,job in enumerate(design(v),1):
                row = json.loads((path/f'{i:03d}.json').read_bytes())
                validate(row)
                gz.write((dump(row)+'\n').encode('ascii'))
                rows.append(row)
            summary[str(v)] = study(rows,v)
            print('summarized',v,flush=True)
    partial.replace(archive)
    summary['archive_sha256'] = digest(archive)
    write_json(out/'logic219.json',summary)


def review(out,full=True):
    summary = json.loads((out/'logic219.json').read_bytes())
    archive = out/'logic219.jsonl.gz'
    require(digest(archive)==summary['archive_sha256'] and
            all(summary[k]==x for k,x in head().items()),'archive or study header changed')
    with gzip.open(archive,'rt',encoding='ascii') as f:
        for v in VERSIONS:
            rows = []
            for job in design(v):
                row = json.loads(next(f))
                validate(row)
                rows.append(row)
            actual = study(rows,v,full)
            ref = summary[str(v)]
            if not full:
                ref.pop('tests')
            require(actual==ref,'results do not reproduce',v)
            print('verified',v,actual['overall']['n'],'pairs',
                  'full' if full else 'without bootstrap',flush=True)
        require(f.read(1)=='','extra rows')


def main():
    p = ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--run',type=int,choices=VERSIONS,help='one locked cohort, resume local cache')
    g.add_argument('--collect',action='store_true',help='assemble both cached cohorts')
    g.add_argument('--check',action='store_true',help='replay archived actions, bootstrap, and verify')
    g.add_argument('--quick',action='store_true',help='replay and verify, skipping interval resampling')
    p.add_argument('--cache',type=Path,default=HERE/'.runtime'/'logic219')
    p.add_argument('--out',type=Path,default=HERE)
    args = p.parse_args()
    if args.quick or args.check:
        review(args.out,full=args.check)
        return
    if args.run:
        produce(args.cache,args.run)
        return
    if not args.collect:
        for version in VERSIONS:
            produce(args.cache,version)
    args.out.mkdir(parents=True,exist_ok=True)
    collect(args.cache,args.out)


if __name__ == '__main__':
    main()
