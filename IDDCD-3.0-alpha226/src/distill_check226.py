"""Audit of the shadow student from the personal receipt stream.

Independent onset, feature, split, permission and label calculations. Only the
two reference forecasters are shared with the experiment. Fitting is performed
in integer code units. The calendar is read strictly after every prediction.
"""
from collections import defaultdict, deque
from fractions import Fraction
from itertools import groupby
from math import floor, fsum, isclose
from random import Random
from typing import NamedTuple

from hazard226 import Empirical
from recovery226 import Duration226

_H = (1, 8, 24, 48, 96)
_FIT, _CUT, _END = 640, 1024, 2240


def _require(ok, *detail):
    if not ok:
        raise ValueError(("shadow replay", *detail))


class _Report(NamedTuple):
    t: int
    site: int
    old: int
    bits: tuple
    native: tuple
    reference: tuple


def _onsets(visits, limit=_END-max(_H)):
    """Assign episodes without consulting either reference clock for features."""
    baseline, teacher = Duration226(), Empirical()
    histories = defaultdict(list)
    open_at = {}
    switches = deque()
    last_sample = -4
    for t in range(1, limit+1):
        intake = visits.get(t)
        teacher.tick(intake)
        if intake is None:
            baseline.advance(t)
            continue
        site, value = intake
        history = histories[site]
        prev, old = history[-1] if history else (0, None)
        baseline.observe(t, site, old, value)
        changed = old is not None and value != old
        if site in open_at and t-open_at[site][0] > 144:
            del open_at[site]
        start = changed and site not in open_at
        if start:
            open_at[site] = (t, old)
        elif site in open_at and value == open_at[site][1]:
            del open_at[site]
        if changed:
            pair = frozenset((old, value))
            while switches and switches[0][0] < t-32:
                switches.popleft()
            peer = any(q != site and ab == pair for _,q,ab in switches)
            switches.append((t, site, pair))
        if start and (t > _CUT or t-last_sample >= 4):
            bits = (old == history[0][1],
                    len(history) >= 2 and old == history[-2][1],
                    value == history[0][1],
                    t-prev > 24,
                    len({k for _,k in history}) >= 2,
                    peer)
            _require(baseline.open[site][:3] == (old,value,t) and
                     teacher.active[site].start == t and teacher.active[site].old == old,
                     "reference disagreement", t)
            yield _Report(t, site, old, bits, baseline.forecast(site), teacher.predict(site, _H))
            last_sample = t
        history.append((t,value))


def _encode(probabilities):
    return tuple(floor(15*p + .5) for p in probabilities)


def _permuted(rows, codes):
    generator = Random(32669995)
    shuffled = []
    for _, positions in groupby(range(len(rows)), key=lambda i:(rows[i].t-1)//128):
        ids = list(positions)
        rotation = generator.randrange(1,len(ids)) if len(ids)>1 else 0
        shuffled.extend(codes[i] for i in ids[rotation:] + ids[:rotation])
    return shuffled


def _fit(rows, codes):
    """Least squares via differences of exact aggregate sums of squares.

    Within a group with size n and column sum z the common sum of squares of
    the targets cancels. A prediction p contributes n*p*p - 2*p*z.
    """
    def partition(ids):
        return len(ids), tuple(sum(codes[i][j] for i in ids) for j in range(5))

    def cost(group, p):
        n, z = group
        return sum(a*(n*a-2*b) for a,b in zip(p,z,strict=True))

    def shrink(group):
        n, z = group
        return tuple((b+3*a)/(n+3) for a,b in zip(mean,z,strict=True))

    train = [i for i,x in enumerate(rows) if x.t <= _FIT]
    valid = [i for i,x in enumerate(rows) if x.t > _FIT]
    n, sums = partition(train)
    mean = tuple(Fraction(b,n) if n else Fraction(15,2) for b in sums)
    best = None
    for k in range(6):
        split = [partition([i for i in train if rows[i].bits[k] == g]) for g in (0,1)]
        if min(q[0] for q in split) < 3:
            continue
        p = tuple(map(shrink,split))
        err = cost(split[0],p[0])+cost(split[1],p[1])
        if best is None or err < best[0]:
            best = (err,k,p)
    if best is not None and len(valid)>=4:
        _,k,p = best
        out = sum(cost(partition([i for i in valid if rows[i].bits[k]==g]),p[g])
                  for g in (0,1))
        if out < cost(partition(valid),mean):
            return k,p,mean
    return None,(mean,mean),mean


def _predict(table, row):
    k, values, _ = table
    return tuple(float(q/15) for q in values[row.bits[k] if k is not None else 0])


def _proxy(row, prefix):
    last, end = row.t, None
    for when, (site,value) in prefix.items():
        if when <= row.t or site != row.site:
            continue
        if when > min(_CUT,row.t+144):
            break
        if value == row.old:
            end = when
            break
        last = when
    for j,h in enumerate(_H):
        if row.t+h <= last:
            yield j,1
        elif end is not None and end <= row.t+h:
            yield j,0


def _grant(rows, table, prefix):
    counts = [0,0]
    old_error, new_error = [], []
    used = 0
    for row in rows:
        if row.t <= _FIT:
            continue
        cases = list(_proxy(row, prefix))
        used += bool(cases)
        values = _predict(table, row)
        for j,target in cases:
            counts[target] += 1
            old_error.append((target-row.native[j])**2)
            new_error.append((target-values[j])**2)
    return used >= 8 and min(counts) >= 8 and fsum(new_error) < fsum(old_error)


def _key(item, row):
    _require(type(item["t"]) is int and type(item["site"]) is int and
             (item["t"],item["site"]) == (row.t,row.site), "time/site", row.t, row.site)


def _vector(item, name, target, integer=False):
    actual = item[name]
    _require(len(actual)==len(_H), "width", item["t"], name)
    for j,(x,y) in enumerate(zip(actual,target,strict=True)):
        ok = (type(x) is int and x==y if integer else
              type(x) in (float,int) and 0 <= x <= 1 and isclose(x,y,rel_tol=0,abs_tol=2e-12))
        _require(ok, "wrong value", item["t"], name, _H[j], x, y)


def check(receipts, record, ticks):
    """Raise on discrepancy. Need one world and ordered successful receipts."""
    stream = {}
    previous = 0
    for t,s,v in receipts:
        _require(type(t) is int and previous<t<=_END and type(s) is int and 0<=s<20
                 and type(v) is int and 0<=v<5, "invalid receipt", t,s,v)
        stream[t] = (s,v)
        previous = t
    prefix = {t:q for t,q in stream.items() if t<=_CUT}
    # Neither lesson nor approval sees post-cut successes, even in the auditor.
    lessons = list(_onsets(prefix,_CUT))
    codes = [_encode(x.reference) for x in lessons]
    for actual,x,q in zip(record["training"],lessons,codes,strict=True):
        _key(actual,x)
        _vector(actual,"code",q,True)
        _vector(actual,"native",x.native)
    table = _fit(lessons,codes)
    control = _fit(lessons,_permuted(lessons,codes))
    for name,result in (("rule",table),("sham_rule",control)):
        index = record[name]
        _require(type(index) is type(result[0]) and index==result[0],"split",name,index,result[0])
    adopt = _grant(lessons,table,prefix)
    _require(record["adopt"] is adopt,"permission",adopt)
    mean = tuple(float(a/15) for a in table[2])
    held = (x for x in _onsets(stream) if x.t>_CUT)
    issued = []
    for actual,x in zip(record["test"],held,strict=True):
        _key(actual,x)
        _require(type(actual["old"]) is int and actual["old"]==x.old,"anchor",x.t)
        normal = _predict(table,x)
        for name,p in (("S",normal), ("M",mean), ("R",_predict(control,x)),
                       ("N",x.native), ("A",normal if adopt else x.native),
                       ("T",x.reference)):
            _vector(actual,name,p)
        issued.append((actual,x))

    # Attach success consistency checks and evaluator-only labels last. The
    # calendar starts at index 0, so index t is one step beyond receipt t.
    _require(len(ticks)==_END,"incomplete calendar")
    for t,(s,v) in stream.items():
        _require(ticks[t-1][2][s]==v,"nonfactual receipt",t,s,v)
    for actual,x in issued:
        first = next((j for j in range(1,97) if ticks[x.t+j-1][2][x.site]==x.old),97)
        _vector(actual,"truth",tuple(int(h<first) for h in _H),True)
    return True
