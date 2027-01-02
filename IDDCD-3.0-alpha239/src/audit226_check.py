"""Independent replay of the 226 restoration challenge. No learner imports.

Reconstruct physical histories, time limits, the 225 version mask and the
independent timer. Treat the learned program and its releases as observations,
not independently computed predictions. Only this evaluator sees true roles.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
import gzip
from hashlib import sha256
from itertools import combinations, repeat
import json
from math import fsum, sumprod
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct, pack

from audit_check221 import charges, ensure, signature, step
from audit225_check import Expiry, WIRE, calendar as original, itinerary, quantile

ROOT = Path(__file__).resolve().parent
SEEDS = tuple(range(32680000, 32680096))
MAIN, BASE, TIMER, CLOSED, OFF = "adaptive226", "adaptive225", "timer", "noopen226", "nohold225"
PARENTS = (MAIN, BASE, TIMER)
ARMS = {MAIN: (MAIN, CLOSED), BASE: (BASE, OFF), TIMER: (TIMER,)}
KINDS = ("quick16", "long16", "island", "other8", "mixed8", "relapse")
PHYSICAL = 2692992
DETAIL = Struct("<4IB")
UNITS = dict(S40=400, R40=400, S94=940, C94=940, D94=4700)
MARGINS = dict(S94=.010, C94=.005, D94=.005)
FAMILIES = dict(whole=12, intervention=8, replication=3, protection=36)


def calendar(seed):
    """Integer locations. Construct each future by its individual restoration dates."""
    plant, training, trials = original(seed)
    urn = Random("226/restore/"+str(seed))
    order = [KINDS[j % 2] for j in range(10)]
    Random(f"225/continue/{seed}").shuffle(order)
    ensure(Counter(order) == {k: 5 for k in KINDS[:2]}, "unbalanced carry")
    old = plant.origin
    episodes = []
    for (u, denied, choices, _), carry in zip(trials, order, strict=True):
        switched = choices["long16"][0][0]
        groups = {j: [i for i, a in enumerate(old) if a == j and a != switched[i]]
                  for j in sorted(set(old))}
        v = switched[groups[u][0]]
        early = [urn.choice(groups[u]), urn.choice(groups[v])]
        mixed = [i for g in groups.values() if g for i in urn.sample(g, 2)]
        front = groups[u] + groups[v]
        dates = {"island": [8 if i in early else 48 for i in range(20)],
                 "other8": [53 if i in front else 8 for i in range(20)],
                 "mixed8": [8 if i in mixed else 53 for i in range(20)]}
        epochs = {k: choices[k] for k in KINDS[:2]}
        for name, deadlines in dates.items():
            epochs[name] = [(tuple(switched[i] if j < deadlines[i] else old[i]
                                   for i in range(20)), 0, 5) for j in range(94)]
        epochs["relapse"] = [(switched if j < 8 or 19 <= j < 59 else old, 0, 5)
                             for j in range(94)]
        for name, changed in zip(KINDS, (0, 16, 14, 8, 8, 0), strict=True):
            ensure(epochs[name][:8] == epochs["quick16"][:8] and
                   sum(x != y for x, y in zip(epochs[name][8][0], old, strict=True)) == changed,
                   "unmatched future", name)
        episodes.append((denied, epochs, carry))
    return plant, training, episodes


class Book(Expiry):
    """Independent 225 version ledger plus role-specific timer reconstruction."""
    def __init__(self):
        super().__init__()
        self.alarm = [(0, 0)]*5

    def intake(self, end, s, now):
        old = self.role.get(s)
        if now >= 0 and old is not None:
            when = self.last[s]
            if now == old:
                cutoff, until = self.alarm[old]
                if when < cutoff and end < until:
                    self.alarm[old] = cutoff, min(until, end+6)
            else:
                for k in (old, now):
                    cutoff, until = self.alarm[k]
                    start = end if end >= until or when >= cutoff else cutoff
                    self.alarm[k] = start, end+24
        super().intake(end, s, now)

    def timer(self, t, lens):
        return sum(1 << s for s, k in self.role.items()
                   if self.last[s] < self.alarm[k][0] and t < self.alarm[k][1]) & ~lens

    def check(self, t, arm, row):
        code, mask, lens, hold, added, votes, before, release, legacy, proposal, rights = row
        ensure(mask == (hold | votes) and added == hold & ~votes and not mask & lens,
               "invalid shield", t)
        known = sum(1 << k for k in self.role)
        ensure(not (mask | lens | before | proposal | legacy) & ~known,
               "missing personal evidence", t)
        for k, stamp in self.last.items():
            if stamp == t:
                ensure(not (mask | before | proposal | legacy) & (1 << k),
                       "masked latest receipt", t)
        if t < 1024:
            ensure(not mask and not any(row[6:]), "unauthorized teacher action", t)
            return
        if arm == TIMER:
            ensure(mask == self.timer(t, lens) and not hold and not any(row[6:]),
                   "timer mismatch", t)
            return
        expected = self.required(t, lens, BASE, False)
        if arm in (MAIN, CLOSED):
            program = bool(rights & 8)
            ensure(0 <= rights <= 31 and (not rights or rights & 1)
                   and (not rights & 4 or rights & 2) and (not program or rights & 4)
                   and (not proposal or rights & 4)
                   and (not program or not votes and (not release or rights & 16)),
                   "invalid decision rights", t)
            ensure(legacy == expected and not proposal & lens and
                   before == (proposal if program else legacy) and hold == before & ~release
                   and not release & ~before and (arm == MAIN or not release),
                   "unmatched adaptive mask", t)
        else:
            ensure(arm in (BASE, OFF) and not any(row[6:]) and
                   hold == (expected if arm == BASE else 0), "unmatched reference mask", t)


@dataclass(frozen=True, slots=True)
class Moment:
    wire: tuple
    site: int
    served: int
    stale: int


def unpack(raw, count, adaptive):
    encoded = b64decode(raw["log"], validate=True)
    ensure(len(encoded) == WIRE.size * count, "missing actions")
    if adaptive:
        details = b64decode(raw["policy"], validate=True)
        ensure(len(details) == DETAIL.size * count, "missing intervention fields")
        fields = DETAIL.iter_unpack(details)
    else:
        ensure("policy" not in raw, "unexpected intervention fields")
        fields = repeat((0, 0, 0, 0, 0), count)
    for row, more in zip(WIRE.iter_unpack(encoded), fields, strict=True):
        yield row + more


def replay(plant, state, book, t0, ticks, raw, arm):
    """Rebuild one path using only the external calendar and recorded commands."""
    n = len(ticks)
    ensure(itinerary(ticks) == raw["calendar"], "changed calendar", t0)
    plant.schedules[0] = [None]*t0 + ticks
    bill, physical = Counter(), sha256()
    trace, stats = [], Counter()
    gaps = []
    for j, row in enumerate(unpack(raw, n, t0 >= 1024 and arm in (MAIN, CLOSED))):
        t = t0+j
        site = state[0]
        code, mask, lens, hold, _, votes, before, release, legacy, proposal, rights = row
        program = bool(rights & 8)
        book.check(t, arm, row)
        cmd, tokens = charges(code, book.log, bill, t)
        state, served, fill, fee = step(plant, 0, t, state, cmd, tokens)
        physical.update(pack("<IBb7d", code, site, served, *state[1], fill, fee))
        if n == 94:
            # True site roles are read only here, after the policy run.
            stale = sum(1 << s for s, k in book.role.items() if k != ticks[j][0][s]) & ~lens
            passed = release & ~mask
            high = max(state[1]) >= .75
            gaps.append(fsum(state[1]))
            trace.append(Moment(row, site, served, stale))
            stats["S94"] += high
            stats["C94"] += max(state[1]) >= 1.
            stats["R40"] += high and 19 <= j < 59
            stats["programSteps"] += program
            stats["programChanged"] += program and proposal != legacy
            stats["held"] += hold.bit_count()
            stats["released"] += release.bit_count()
            stats["vetoed"] += (release & votes).bit_count()
            stats["opened"] += passed.bit_count()
            stats["wrongOpen"] += (passed & stale).bit_count()
            if 8 <= j < 48:
                stats["S40"] += high
                stats["hidden40"] += mask.bit_count()
                stats["wrongHide40"] += (mask & ~stale).bit_count()
                stats["stale40"] += stale.bit_count()
                stats["wrongVisible40"] += (stale & ~mask).bit_count()
        book.intake(t+1, site, served)
    ensure(physical.hexdigest() == raw["physical"], "physical ledger mismatch", t0)
    if n == 94:
        stats["D94"] = fsum(gaps)
        stats["windows"] = 1
        stats["openedWindow"] = int(bool(stats["opened"]))
        stats["activeWindow"] = int(bool(stats["released"]))
        stats["wrongWindow"] = int(bool(stats["wrongOpen"]))
        ensure((stats["S40"], stats["S94"], stats["C94"]) ==
               (raw["acute"], raw["severe"], raw["limit"]), "incorrect outcomes")
        ensure(stats["released"] == stats["vetoed"] + stats["opened"] and
               stats["hidden40"] + stats["wrongVisible40"] ==
               stats["stale40"] + stats["wrongHide40"], "incorrect decomposition")
    return state, trace, stats


def first(left, right, calendars):
    """Check the decision that yielded the first distinguishing receipt too."""
    ensure(len(left) == len(right) == 94, "incomplete matched histories")
    a, b = calendars
    for j, (x, y) in enumerate(zip(left, right, strict=True)):
        ensure(x.wire == y.wire and x.site == y.site, "premature differentiation", j+1)
        if x.served != y.served:
            ensure(j >= 8 and x.wire[0] & 7 in (4, 5) and
                   (x.served, y.served) == (a[j][0][x.site], b[j][0][x.site]),
                   "unexpected distinguishing receipt", j+1)
            return j+1
    return 0


def dilemma(short, relapse, first_receipt):
    """A binary decision must be wrong in exactly one of two matched worlds."""
    totals = Counter()
    ensure(first_receipt == 0 or 20 <= first_receipt <= 59, "impossible divergence")
    for j in range(19, first_receipt or 59):
        a, b = short[j], relapse[j]
        ensure(a.wire == b.wire, "different decisions before informative evidence")
        _, mask, _, _, _, votes, before, release, *_ = a.wire
        cases = (a.stale ^ b.stale) & before & ~votes
        opened = cases & release
        closed = cases & mask
        ensure(cases == opened | closed and not opened & closed, "unassigned ambiguity")
        totals["records"] += cases.bit_count()
        totals["opened"] += opened.bit_count()
        totals["held"] += closed.bit_count()
        totals["wrongOpenRelapse"] += (opened & b.stale).bit_count()
        totals["wrongOpenShort"] += (opened & a.stale).bit_count()
        totals["wrongHideRelapse"] += (closed & ~b.stale).bit_count()
        totals["wrongHideShort"] += (closed & ~a.stale).bit_count()
    totals["windows"] = int(bool(totals["records"]))
    totals["openWindows"] = int(bool(totals["opened"]))
    return totals


def onset(parent, control):
    """First intervention, first actual mask change and first command change."""
    ensure(len(parent) == len(control) == 94, "window missing")
    def when(field):
        return next((i for i, (a, b) in enumerate(zip(parent, control, strict=True), 1)
                     if field(a.wire) != field(b.wire)), 0)
    hold = when(lambda x: x[3])
    mask = when(lambda x: x[1])
    command = when(lambda x: x[0] & 7)
    ensure(hold == when(lambda x: x), "difference before isolated treatment")
    out = dict(hold=hold, mask=mask, command=command)
    if hold:
        row = parent[hold-1]
        left, right = row.wire, control[hold-1].wire
        ensure(left[2] == right[2] and left[5:7] == right[5:7] and left[8:] == right[8:],
               "another policy changed at first intervention")
        out.update(opened=(left[7] & ~left[1]).bit_count(),
                   wrong=(left[7] & ~left[1] & row.stale).bit_count())
    return out


def reconstruct(seed, arm, data):
    plant, training, episodes = calendar(seed)
    book = Book()
    state, _, _ = replay(plant, plant.root, book, 0, training, data["training"], arm)
    total = len(training)
    scores = {rule: {k: Counter() for k in (KINDS[:2] if rule == OFF else KINDS)}
              for rule in ARMS[arm]}
    prefix = {}
    detail = dict(ambiguity=Counter(), worst={})
    for i, ((block, paths, carry), row) in enumerate(zip(episodes, data["episodes"], strict=True)):
        ensure(carry == row["keep"] and set(row["output"]) == set(ARMS[arm]),
               "changed continuation or control")
        t0 = 1024+i*112
        state, _, _ = replay(plant, state, book, t0, block, row["block"], arm)
        total += len(block)
        next_state, parents = None, {}
        for rule in ARMS[arm]:
            out = row["output"][rule]
            ensure(set(out["paths"]) == set(scores[rule]), "unexpected future")
            histories = {}
            for kind, combined in scores[rule].items():
                counter = deepcopy(book)
                result, trace, metrics = replay(plant, state, counter, t0+18, paths[kind],
                                                out["paths"][kind], rule)
                total += len(trace)
                histories[kind] = trace
                combined.update(metrics)
                if rule == arm:
                    parents[kind] = trace, metrics
                    if kind == carry:
                        next_state = result, counter
                else:
                    parent_trace, base = parents[kind]
                    start = onset(parent_trace, trace)
                    treated = bool(base["released"] if rule == CLOSED else base["held"])
                    ensure(treated == bool(start["hold"]), "missing manipulation")
                    scores[arm][kind].update(holdDiff=int(bool(start["hold"])),
                                             maskDiff=int(bool(start["mask"])),
                                             commandDiff=int(bool(start["command"])))
                    if rule == CLOSED:
                        diff = base["S40"] - metrics["S40"]
                        if kind not in detail["worst"] or diff > detail["worst"][kind]["extra"]:
                            detail["worst"][kind] = dict(seed=seed, episode=i+1, extra=diff,
                                actual=base["S40"], closed=metrics["S40"], first=start,
                                opened=base["opened"], wrong=base["wrongOpen"])
            first_seen = {x+"/"+y: first(histories[x], histories[y], (paths[x], paths[y]))
                          for x, y in combinations(scores[rule], 2)}
            ensure(out["first"] == first_seen, "unreproducible receipt date")
            for name, when in first_seen.items():
                prefix.setdefault(rule+"/"+name, Counter())[when] += 1
            if rule == MAIN:
                detail["ambiguity"].update(dilemma(histories["quick16"], histories["relapse"],
                                                   first_seen["quick16/relapse"]))
        ensure(next_state is not None, "missing continuation")
        state, book = next_state
    ensure(total == {MAIN: 12484, BASE: 8724, TIMER: 6844}[arm], "execution count")
    if arm == MAIN:
        d = detail["ambiguity"]
        d["worlds"] = int(bool(d["records"]))
        d["openWorlds"] = int(bool(d["opened"]))
        ensure(d["records"] == d["opened"] + d["held"] and
               d["opened"] == d["wrongOpenRelapse"] + d["wrongOpenShort"] and
               d["held"] == d["wrongHideRelapse"] + d["wrongHideShort"], "ambiguous cases")
    return scores, prefix, detail, total


def weights(n, repetitions=50000):
    rng = Random(32689997)
    for _ in range(repetitions):
        freq = bytearray(n)
        for _ in range(n):
            freq[rng.randrange(n)] += 1
        yield bytes(freq)


def estimate(values, unit, draws, size, margin=None):
    scale = len(values)*unit
    ordered = sorted(sumprod(values, sample)/scale for sample in draws)
    q = .025/size
    lo, hi = quantile(ordered, q), quantile(ordered, 1-q)
    entry = dict(mean=fmean(values)/unit, interval=[lo, hi], improved=hi < 0,
                 worse=lo > 0, lower=sum(v < 0 for v in values), same=values.count(0),
                 higher=sum(v > 0 for v in values))
    if margin is not None:
        entry.update(margin=margin, passed=hi <= margin, excessive=lo > margin)
    return entry


def summarize(rows, draws):
    """Paired world bootstrap. All contrasts use precisely the same resamples."""
    ensure(len(rows) == 96 and [x["seed"] for x in rows] == list(SEEDS),
           "wrong number or order of worlds")
    tests = {family: {} for family in FAMILIES}
    rates, counts, worst = {}, {}, {}
    ambiguity = Counter()
    for row in rows:
        ambiguity.update(row["ambiguity"])

    def compare(family, x, y, kind, metric="S40", other=None):
        def diff(r, scenario):
            return r["scores"][x][scenario][metric] - r["scores"][y][scenario][metric]
        values = [diff(r, kind) - (diff(r, other) if other else 0) for r in rows]
        name = (kind+"-"+other if other else kind)+"/"+x+"-"+y+"/"+metric
        margin = MARGINS[metric] if family == "protection" else None
        tests[family][name] = estimate(values, UNITS[metric], draws, FAMILIES[family], margin)

    for kind in KINDS:
        rates[kind], counts[kind] = {}, {}
        for arm in (MAIN, BASE, TIMER, CLOSED, OFF):
            if arm == OFF and kind not in KINDS[:2]:
                continue
            group = [r["scores"][arm][kind] for r in rows]
            ensure(all(g["windows"] == 10 for g in group), "missing episode")
            rates[kind][arm] = {k: fmean(g[k] for g in group)/v for k, v in UNITS.items()}
            counts[kind][arm] = {k: sum(g[k] for g in group) for k in group[0] if k not in UNITS}
        for control in (BASE, TIMER):
            compare("whole", MAIN, control, kind)
        compare("intervention", MAIN, CLOSED, kind)
        if kind in KINDS[:2]:
            compare("replication", BASE, OFF, kind)
        for control in (BASE, CLOSED):
            for k in MARGINS:
                compare("protection", MAIN, control, kind, k)
        def delta(r):
            return r["scores"][MAIN][kind]["S40"] - r["scores"][CLOSED][kind]["S40"]
        peak = max(rows, key=delta)
        worst[kind] = dict(worldDelta=delta(peak)/400, **peak["worst"][kind])
    compare("intervention", MAIN, CLOSED, "relapse", "R40")
    compare("intervention", MAIN, CLOSED, "quick16", other="long16")
    compare("replication", BASE, OFF, "quick16", other="long16")
    ensure({k: len(v) for k, v in tests.items()} == FAMILIES, "incomplete comparisons")
    guard = tests["protection"].values()
    return dict(rates=rates, counts=counts, worst=worst, ambiguity=dict(ambiguity),
                tests=tests, passed=sum(q["passed"] for q in guard),
                excessive=sum(q["excessive"] for q in guard))


def verify(source, lock):
    meta = json.loads(lock.read_bytes())
    seal = signature(lock)
    ensure(meta["worlds"] == list(SEEDS) and meta["key"] == 32689991
           and meta["development"] == list(range(32689000, 32689008))
           and meta["draws"] == [32689997, 50000] and meta["arms"] == list(PARENTS)
           and meta["intervention"] == {MAIN: CLOSED, BASE: OFF}
           and meta["futures"] == list(KINDS) and meta["physical"] == PHYSICAL
           and meta["prior"] == signature(ROOT / "audit225_lock.json"), "wrong protocol")
    for name, value in meta["files"].items():
        ensure((ROOT / name).resolve().is_relative_to(ROOT)
               and signature(ROOT / name) == value, "changed frozen source", name)
    keys, rows, dates, total = Random(32689991), [], {}, 0
    with gzip.open(source, "rt", encoding="utf8") as fp:
        for seed in SEEDS:
            item = json.loads(next(fp))
            ensure(item["seed"] == seed and item["key"] == keys.getrandbits(64)
                   and item["lock"] == seal and set(item["history"]) == set(PARENTS),
                   "wrong world assignment")
            row = dict(seed=seed, scores={})
            for arm in PARENTS:
                history = item["history"][arm]
                ensure(history["training"] == item["history"][MAIN]["training"],
                       "unmatched prefix")
                scores, prefix, detail, number = reconstruct(seed, arm, history)
                row["scores"].update(scores)
                total += number
                if arm == MAIN:
                    row.update(detail)
                for key, values in prefix.items():
                    dates.setdefault(key, Counter()).update(values)
            rows.append(row)
        ensure(next(fp, None) is None, "extra data")
    ensure(total == PHYSICAL and len(dates) == 61 and
           all(sum(d.values()) == 960 for d in dates.values()), "missing histories")
    prefixes = {k: dict(total=sum(v.values()), never=v[0], latest=max(v),
                        earliest=min((n for n in v if n), default=0)) for k, v in dates.items()}
    report = summarize(rows, list(weights(len(rows))))
    return dict(report, study=meta["study"], physical=total, seeds=list(SEEDS), lock=seal,
                archive=signature(source), prefixes=prefixes, worlds=len(rows), by_world=rows,
                comparisons=sum(q["total"] for q in prefixes.values()), windows=960*26)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "audit226.jsonl.gz")
    parser.add_argument("--report", type=Path, default=ROOT / "audit226.json")
    args = parser.parse_args()
    result = verify(args.data, ROOT / "audit226_lock.json")
    ensure(result == json.loads(args.report.read_bytes()), "changed summary")
    print(result["physical"], "steps and", result["comparisons"], "paired histories matched")
