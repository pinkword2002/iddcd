"""Independent reader for the common-history 2x2 archive.

No 225 controller, selector, policy ledger or statistics code is imported.
Time is the number of completed actions. Station labels are integers here.
Public receipts drive the old 221 inference; the 225 hold is rebuilt below.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter, deque
from copy import deepcopy
from itertools import zip_longest
import json
from random import Random
from struct import Struct
from types import SimpleNamespace

from belief221 import Field221
from calibrate221 import calendar
from check218 import physical, require
from data219 import HERE, digest, load_rows, save_json

SEAL = "61f876969a7bf1e5dca0ab0da54e131dccf1d150955589b6c2cd7c30ea5da2a1"
DATA = HERE / "factor225.jsonl.gz"
RESULT = HERE / "factor_verify225.json"
LOCK = HERE / "factor225_lock.json"
CUT, LAST, WIDTH, FOLLOW = 1024, 2048, 12, 192
ARMS = ("H0", "H1", "R0", "R1")
EDGES = (("H0", "R0"), ("H1", "R1"), ("H1", "H0"), ("R1", "R0"))
COHORTS = (("broad", 32510000, 160), ("proposal", 32511000, 256))
WIRE = Struct("<HBI")


def assignments():
    r = Random("225/identification")
    for tag, first, n in COHORTS:
        for j in range(n):
            yield first+j, ("pair", "cycle", "split", "relay")[j%4], r.getrandbits(64), tag


def decode(encoded, n):
    data = b64decode(encoded, validate=True)
    require(len(data) == WIRE.size*n, "wrong action count", n)
    return list(WIRE.iter_unpack(data))


def mask(sites):
    return sum(1 << i for i in sites)


class Versions:
    """Index by site, expire the site's prior observation on *any* repeat intake.

    Each row carries its own identity and timer. New evidence is processed
    before the deadline for that site. An old freeze cannot block a new version.
    """
    def __init__(self):
        self.book = {}         # (role, unused, zero-based index of last receipt)
        self.active = {}       # site -> (role, version, start, due, cause, from, to)
        self.conflict = -1000

    def snapshot(self, field):
        return {(s, *v[:2]): v[2:] for s, v in self.active.items() if s not in field}

    def remaining(self, t, field, fixed):
        return mask(s for (s, r, version), (begin, end, *_) in fixed.items()
                    if s not in field and t < end and s in self.active
                    and self.active[s][:3] == (r, version, begin)
                    and t < self.active[s][3]
                    and self.book[s][0] == r and self.book[s][2]+1 == version)

    def update(self, time, site=None, role=None):
        changed = []
        def note(s, reason):
            changed.append((time, s, *self.active[s][:2], reason))
        refreshed = None
        if site in self.active:
            current, version, begin, *_ = self.active[site]
            if current == role:
                refreshed = (role, begin)
                note(site, "confirmed")
            else:
                note(site, "replaced")
            del self.active[site]
        for s, (r, stamp, start, end, *cause) in tuple(self.active.items()):
            if end <= time:
                note(s, "timeout")
                del self.active[s]
            elif (r, start) == refreshed and time+6 < end:
                self.active[s] = (r, stamp, start, time+6, *cause)
                note(s, "shorten")
        if site is None:
            return changed
        old = self.book.get(site, (None,))[0]
        self.book[site] = (role, None, time-1, None)
        if old is not None and old != role:
            self.conflict = time
            for s, (r, _, step, _) in self.book.items():
                if s == site or r not in (old, role):
                    continue
                if s not in self.active:
                    self.active[s] = (r, step+1, time, time+24, site, old, role)
                    note(s, "conflict")
                else:
                    r, stamp, start, end, *cause = self.active[s]
                    extension = min(36-(time-start), 24)
                    if end < time+extension:
                        self.active[s] = (r, stamp, start, time+extension, *cause)
                        note(s, "repeat")
        return changed


class Reader:
    def __init__(self, initial):
        self.time = 0
        self.state = initial
        self.versions = Versions()
        self.field = Field221()
        self.check = -6
        self.history = [deque() for _ in range(3)]

    def high(self):
        return max(self.state[1]) >= .75

    def scope(self):
        if self.field.eligible(self.time, "adaptive222"):
            return self.field.occasion.base
        return ()

    def eligible(self):
        if self.time < CUT or self.time-self.versions.conflict >= 64:
            return []
        scope = self.scope()
        return [s for s, row in self.versions.book.items()
                if s not in scope and row[2]+1 < self.time]

    def advance(self, record, tick):
        raw, flag, hidden = record
        t = self.time
        cmd, tokens = raw & 7, (raw >> 3) & 511
        reads, launch, event = (raw >> 12) & 7, raw >> 15, flag & 7
        require(flag < 64 and event <= 4 and reads == (event == 3)
                and launch == (event == 4) and (not launch or cmd in (1, 2, 3))
                and (not flag & 8 or event in (2, 4)), "bad event", t)
        if event in (2, 4):
            require(t-self.check >= 6, "checks overlap", t)
            self.check = t
        for q, activity, ceiling in zip(self.history, (cmd == 6, reads, launch),
                                         (2, 10, 4), strict=True):
            if activity:
                while q and t-q[0] >= 32:
                    q.popleft()
                q.append(t)
                require(len(q) <= ceiling, "excess calls", t)
        require(not hidden or not hidden & ~mask(self.eligible()), "invalid planning mask", t)
        origin, gaps, *_ = self.state
        new, _, severe, hit, closed, _, supply, expense = physical(self.state, tick, t, cmd, tokens)
        require((flag >> 4) == 2*hit+severe, "receipt flags", t)
        old_role = self.versions.book.get(origin, (None,))[0]
        if hit:
            changed = self.versions.update(t+1, origin, supply.index(max(supply)))
        else:
            changed = self.versions.update(t+1)
        receipt = SimpleNamespace(action=cmd, site=origin, after=SimpleNamespace(site=new[0]),
                                  gaps=new[1], intake=supply, expense=expense)
        self.field.step(t+1, gaps, receipt, old_role, self.versions.book, closed and not hit,
                        "adaptive222")
        self.state, self.time = new, t+1
        return severe, changed


def prefix(reader, records, ticks, cohort):
    """Necessary support test. Prior slates are not stored. Track all possible ways
    to cover earlier qualifying urgent times by non-overlapping 12-step ballots.
    Bit m = some schedule has consumed m rights draws at the next free instant.
    A proposal cohort may skip an opportunity if it had no eligible candidate.
    """
    free = [0]*(len(records)+WIDTH+1)
    free[CUT] = 1
    for t, record in enumerate(records):
        if t >= CUT and free[t]:
            if not reader.high():
                if reader.eligible():
                    free[t+WIDTH] |= (free[t] << 1) | (free[t] << 2)
                free[t+1] |= free[t]
            elif cohort != "broad" or not reader.versions.snapshot(reader.scope()):
                free[t+1] |= free[t]
        reader.advance(record, ticks[t])
    return free[len(records):]


def first_draw(paths, stream, support, reader, cohort):
    """Check common slate, draw support, and the first pre-hold decision mask."""
    offer = paths["H0"]["offer"]
    require(all(p["offer"] == offer for p in paths.values()), "unmatched opening")
    votes = {arm: paths[arm]["early"][0][3] for arm in ARMS}
    require(votes["H0"] == votes["R0"] and votes["H1"] == votes["R1"],
            "old switch changed new ballot")
    effect = votes["H1"] ^ votes["H0"]
    if offer is None:
        require(cohort == "broad" and not effect, "missing first ballot")
        return 0, 0
    ids, p, draws, z, diffs = (tuple(offer[k]) for k in ("ids", "p", "draws", "z", "diff"))
    width = len(ids)
    require(width in (1, 2) and len(set(ids)) == width and diffs[0]
            and all(type(i) is int and i > 0 for i in ids), "slate")
    eligible = reader.eligible()
    lottery = Random("IDDCD223/rights/"+str(stream))
    u = [lottery.random() for _ in range(support.bit_length()+width-1)]
    require(any(support >> j & 1 and tuple(u[j:j+width]) == draws
                for j in range(support.bit_length())), "random tape or infeasible prior window")
    changes = []
    for _, prop, draw, won, diff in zip(ids, p, draws, z, diffs, strict=True):
        require(.15 <= prop <= .8 and type(won) is bool and won == (draw < prop)
                and type(diff) is int and 0 <= diff < 1 << len(eligible), "draw or offer")
        bits = mask(s for j, s in enumerate(eligible) if diff >> j & 1)
        require(bits & votes["H0"] in (0, bits), "non-monotone single vote")
        if won:
            changes.append(bits)
    if len(changes) < 2:
        require(effect == sum(changes), "single vote effect")
    else:
        union = changes[0] | changes[1]
        require(not effect & ~union, "pair changed an unrelated station")
        if not changes[1]:
            require(effect != union, "partner did not veto")
        elif bool(changes[0] & votes["H0"]) == bool(changes[1] & votes["H0"]):
            require(effect == union, "same-direction votes did not combine")
    return width, sum(z)


def read_arm(arm, path, initial, fixed, ticks, width, totals):
    reader = deepcopy(initial)
    records = decode(path["path"], FOLLOW)
    changes = Counter()
    count = 0
    require(len(path["early"]) == WIDTH, "unobserved intervention step")
    for j, record in enumerate(records):
        t = reader.time
        if j < WIDTH:
            high, pre, held, votes, lens, allowed = path["early"][j]
            require(all(type(u) is int and 0 <= u < 2**20 for u in
                        (high, pre, held, votes, lens, allowed)), "invalid intervention marks")
            scope = reader.scope()
            eligible = reader.versions.remaining(t, scope, fixed)
            require(high == reader.high() and lens == mask(scope) and pre == eligible,
                    "wrong urgency, local scope or frozen set", arm, t)
            require(held == (pre if arm[0] == "H" and high else 0)
                    and not (held | votes) & lens and record[2] == votes | held,
                    "hold, independent veto or local scope violated", arm, t)
            if high and arm[1] == "0":
                require(not allowed, "new votes permitted while disabled", arm, t)
            else:
                require(allowed in (0, 1, 2) and (not width or allowed == width)
                        and (j or allowed == width), "wrong open proposal count", arm, t)
                width = allowed
            totals["held_version_steps"] += held.bit_count()
            totals["additional_blocks"] += (held & ~votes).bit_count()
            totals["lens_steps"] += bool(lens)
            totals["held_on_released_arm_by_vote"] += (votes & pre).bit_count() if arm[0] == "R" else 0
        severe, events = reader.advance(record, ticks[t])
        count += severe
        if j < WIDTH:
            for e in events:
                if e[1:4] in fixed:
                    changes[e] += 1
                    totals["event_"+e[4]] += 1
        if j+1 in (12, 48, 192):
            totals[arm+"_"+str(j+1)] += count
    require(changes == Counter(tuple(e) for e in path["changes"]), "version history", arm)
    return records, count


def verify_one(spec, data, totals, edge_totals):
    seed, scene, stream, cohort = spec
    state, ticks, *_ = calendar(seed, scene, 2240)
    reader = Reader(state)
    t = data["start"]
    n = LAST+1 if t is None else t
    require(type(n) is int and CUT <= n <= LAST+1, "bad event clock")
    records = decode(data["prior"], n)
    support = prefix(reader, records, ticks, cohort)
    steps = n if t is None else n+4*FOLLOW
    require(sum(data["routes"].get(k, 0) for k in ("normal", "direct", "familiar")) == steps,
            "consciousness path coverage")
    totals["worlds"] += 1
    totals["physical_steps"] += steps
    totals["prefix_steps"] += n
    paths = data["arms"]
    if t is None:
        require(not paths and not data["versions"] and any(support), "infeasible missing trigger")
        return
    fixed = reader.versions.snapshot(reader.scope())
    require(t <= LAST and support[0] and reader.high() and fixed and set(paths) == set(ARMS),
            "infeasible common history", spec)
    baseline = sorted((*key, *value) for key, value in fixed.items())
    require(baseline == sorted(tuple(x) for x in data["versions"]), "record versions at trigger")
    width, wins = first_draw(paths, stream, support[0], reader, cohort)
    totals["triggered"] += 1
    totals["trigger_"+scene] += 1
    totals["versions"] += len(fixed)
    totals["offer"] += bool(width)
    totals["draw_effective"] += bool(wins)
    totals["all_rejected"] += bool(width and not wins)
    logs, counts = {}, {}
    for arm in ARMS:
        logs[arm], counts[arm] = read_arm(arm, paths[arm], reader, fixed, ticks, width, totals)
    totals["equal_masks_12"] += len({tuple(r[2] for r in log[:12]) for log in logs.values()}) == 1
    totals["equal_actions_192"] += len({tuple(r[0]&7 for r in log) for log in logs.values()}) == 1
    totals["equal_S_192"] += len(set(counts.values())) == 1
    for a, b in EDGES:
        out = edge_totals[a+"-"+b]
        x, y = logs[a], logs[b]
        first = next((j for j in range(WIDTH) if x[j][2] != y[j][2]), WIDTH)
        require(x[:first] == y[:first], "changed command before changed view", a, b, first)
        if a[0] == b[0] and width and not wins:
            require(first == WIDTH, "rejected grant altered execution", a, b)
        changed = any((u[0] & 7) != (v[0] & 7) for u, v in zip(x, y, strict=True))
        out["first_mask"] += first == 0
        out["first_action"] += (x[0][0]&7) != (y[0][0]&7)
        out["mask_12"] += first < WIDTH
        out["action_12"] += any((u[0] & 7) != (v[0] & 7) for u, v in zip(x[:12], y[:12]))
        out["action_192"] += changed
        out["same_view_12_later_action_change"] += first == WIDTH and changed
        out["same_view_12_later_S_change"] += first == WIDTH and counts[a] != counts[b]
        out["first_ballot_fully_rejected_same_view_later_action"] += (
            bool(width) and not wins and first == WIDTH and changed)
        out["S_wins"] += counts[a] < counts[b]
        out["S_ties"] += counts[a] == counts[b]
        out["S_losses"] += counts[a] > counts[b]


def summarize(total, edges):
    total = total.copy()
    n = total["triggered"]
    scores = {}
    if n:
        for a in ARMS:
            values = [total.pop(a+"_"+str(h)) for h in (12, 48, 192)]
            scores[a] = {str(h): v/(n*h) for h, v in zip((12, 48, 192), values, strict=True)}
            scores[a]["tail"] = (values[-1]-values[-2])/(144*n)
            scores[a]["severe_steps"] = values[-1]
    rates = dict(trigger=n/total["worlds"])
    comparisons = {}

    if n:
        rates.update(offer=total["offer"]/n, any_permitted_draw=total["draw_effective"]/n)
        for a, b in EDGES:
            label = a+"-"+b
            diff = scores[a]["severe_steps"]-scores[b]["severe_steps"]
            comparisons[label] = dict(steps=diff, paired_delta_pp=100*diff/(n*192))
            rates[label+"_mask12"] = edges[label]["mask_12"]/n
            rates[label+"_action12"] = edges[label]["action_12"]/n
            rates[label+"_action192"] = edges[label]["action_192"]/n
        cross = comparisons["H1-R1"]["steps"]-comparisons["H0-R0"]["steps"]
        require(cross == comparisons["H1-H0"]["steps"]-comparisons["R1-R0"]["steps"],
                "interaction sign")
        comparisons["interaction"] = dict(steps=cross, paired_delta_pp=100*cross/(n*192))
    return dict(counts=dict(total), rates=rates, S=scores, comparisons=comparisons, edges=edges)


def verify():
    require(digest(LOCK) == SEAL, "changed protocol lock")
    for name, stamp in json.loads(LOCK.read_bytes())["files"].items():
        require(digest(HERE/name) == stamp, "changed study input", name)
    groups = {k: (Counter(), {a+"-"+b: Counter() for a, b in EDGES}) for k, *_ in COHORTS}
    for spec, row in zip_longest(assignments(), load_rows(DATA)):
        require(spec and row and tuple(row["spec"]) == spec and row["seal"] == SEAL,
                "missing or changed trial")
        verify_one(spec, row["result"], *groups[spec[3]])
    return dict(archive=digest(DATA), lock=SEAL, verified=True,
                scope="Physical receipts, 221 scope, hold timers and archived intervention effects",
                limits="Prefix grant timing is checked for feasibility, not reconstructed uniquely. "
                       "Unlogged preselection, ballot merits and later policies are not replayed.",
                groups={k: summarize(*v) for k, v in groups.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = verify()
    if args.write:
        save_json(RESULT, result)
    if args.check:
        require(json.loads(RESULT.read_bytes()) == result, "independent replay mismatch")
    print(json.dumps(result, indent=2, sort_keys=True))
