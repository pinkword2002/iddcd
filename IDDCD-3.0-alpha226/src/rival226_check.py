"""Offline replay from integer stations, actions and fees, without policies."""
from collections import Counter, defaultdict
from hashlib import sha256
from math import fsum
from random import Random
from struct import pack

from audit_check221 import Calendar
from check218 import physical, require
from rival225_check import CUT, LENGTH, Witnesses, unpack

CASES = ("return", "remap")
NEW, OLD, BASE = "adaptive226", "adaptive225", "adaptive224"
ABLATE = ("mute226", "noopen226")
DIRECT = ("anchor", "timer", "plain", "local")
CONTROLS = (BASE, OLD, *DIRECT)
ARMS = (*CONTROLS, NEW, *ABLATE)
EXTRA = ("tokens", "meter", "reads", "cross", "hidden", "mask_steps",
         "reentry", "wrong", "urgent", "urgent_wrong")


def clock(seed, case):
    """Independent numeric calendar. The late group changes exactly ten sites."""
    require(case in CASES, "condition")
    env = Calendar(seed)
    table = env.schedules["cycle"][:CUT]
    current = env.origin
    random = Random(seed + 3000)
    lengths = [5, 13, 23, 41, 61] * 2
    random.shuffle(lengths)
    for width in lengths:
        ring = list(range(5))
        random.shuffle(ring)
        disabled = sum(1 << j for j, k in enumerate(current) if k in (ring[0], ring[2]))
        fast = set()
        for k in range(5):
            fast.update(random.sample([j for j, x in enumerate(current) if x == k], 2))
        nxt = dict(zip(ring, ring[1:] + ring[:1], strict=True))
        changed = tuple(nxt[k] for k in current)
        half = tuple(x if j in fast else y for j, (x,y) in enumerate(zip(current, changed)))
        other = tuple(x if j in fast or case == "return" else nxt[y]
                      for j, (x,y) in enumerate(zip(current, changed)))
        require(disabled.bit_count() == 8 and len(fast) == 10, "wrong stage size")
        require(all(Counter(record) == Counter(env.origin) for record in (changed, half, other)),
                "role supply drift")
        for i in range(114):
            if i < 18:
                table.append((current, disabled, ring[0]))
            else:
                roles = changed if i < 18+width else half if i < 29+width else other
                table.append((roles, 0, 5))
        current = other
    table.extend([(current, 0, 5)] * 76)
    sign, ticks = sha256(), []
    for (roles, off, role), (growth, wet, helps, cap, bad) in zip(table, env.draw, strict=True):
        sign.update(pack("<20BIB", *roles, off, role))
        rates = tuple(x+.02 if k == role else x for k,x in enumerate(growth))
        closed = frozenset(j for j in range(20) if off & 1 << j)
        ticks.append((env.graph, env.button, roles, closed, rates, wet, helps, cap, bad))
    return env.root, ticks, sign.hexdigest(), CUT + 29 + lengths[0]


class Reference:
    """Recalculate the anchor exception with frequency tables and sets."""
    def __init__(self, name):
        self.name = name
        self.timer = Witnesses("timer" if name == "anchor" else name)
        self.freq = defaultdict(Counter)
        self.last_return = None

    def unique(self, site, role):
        freq = self.freq[site]
        return all(freq[role] > freq[k] for k in range(5) if role != k)

    def deliver(self, t, site, role):
        known = self.timer.records
        if self.name == "anchor":
            if site in known and known[site][0] != role:
                self.last_return = t if self.unique(site, role) else None
            self.freq[site][role] += 1
        self.timer.delivery(t, site, role)

    def mask(self, t):
        value = self.timer.mask(t)
        if self.last_return is not None and t - self.last_return < 12:
            for s, (role, _) in self.timer.records.items():
                if value & 1 << s and self.unique(s, role):
                    value ^= 1 << s
        return value


def replay(prefix, path, calendar, name):
    """Recompute measures from the actual pre-action site and verified outcomes."""
    state, ticks = calendar[:2]
    judge = Reference(name if name in DIRECT else "timer" if name == NEW else "plain")
    known = judge.timer.records
    timer, observed, levels, counts = [], bytearray(), [], Counter()
    severe = capped = longest = same = 0
    run = [0]*6
    prev_mask = available = meters = recalls = checks = 0
    old_probe = -100
    keep = (1 << 32)-1
    for i, ((entry, flags, mask, lens), clock_tick) in enumerate(
            zip(prefix + path, ticks, strict=True)):
        act, fee, read, check = entry & 7, (entry >> 3) & 511, (entry >> 12) & 7, entry >> 15
        kind = flags & 7
        require(mask < 1 << 20 and lens < 1 << 20 and not mask & (lens | ~available)
                and flags < 64 and kind <= 4 and read == (kind == 3)
                and check == (kind == 4) and (not check or act in (1,2,3))
                and (not flags & 8 or kind in (2,4)), "view or query", i)
        meters = (meters << 1 | (act == 6)) & keep
        recalls = (recalls << 1 | read) & keep
        checks = (checks << 1 | check) & keep
        require(meters.bit_count() <= 2 and recalls.bit_count() <= 10
                and checks.bit_count() <= 4, "rolling budget", i)
        if kind in (2,4):
            require(i-old_probe >= 6, "probe overlap", i)
            old_probe = i
        site, gaps = state[:2]
        roles, closed = clock_tick[2:4]
        if i < CUT:
            require(not mask, "mask before withdrawal", i)
        else:
            if name in DIRECT:
                require(mask == judge.mask(i) & ~lens, "wrong reference", name, i)
            elif name == NEW:
                timer.append(judge.mask(i) & ~lens)
            counts["tokens"] += fee
            counts["meter"] += act == 6
            counts["reads"] += read
            counts["cross"] += check
            counts["hidden"] += mask.bit_count()
            counts["mask_steps"] += bool(mask)
            fresh = prev_mask & ~(mask | lens)
            while fresh:
                bit = fresh & -fresh
                fresh ^= bit
                s = bit.bit_length()-1
                if s not in closed:
                    wrong = known[s][0] != roles[s]
                    counts["reentry"] += 1
                    counts["wrong"] += wrong
                    if max(gaps) >= .75:
                        counts["urgent"] += 1
                        counts["urgent_wrong"] += wrong
        state, avg, high, hit, *_ = physical(state, clock_tick, i, act, fee)
        require(flags >> 4 == high + 2*hit, "wrong severe or delivery marker", i)
        prev_mask = mask
        if hit:
            judge.deliver(i+1, site, roles[site])
            available |= 1 << site
            prev_mask &= ~(1 << site)
        if i >= CUT:
            observed.append(roles[site]+1 if hit else 0)
            severe += high
            capped += max(state[1]) >= 1
            levels.append(avg)
            for k, gap in enumerate((*state[1], max(state[1]))):
                run[k] = run[k]+1 if gap >= .75 else 0
            same = max(same, *run[:5])
            longest = max(longest, run[5])
    require(len(levels) == LENGTH and 0 <= same <= longest <= severe <= LENGTH
            and 0 <= capped <= severe, "invalid outcome")
    result = dict(S=severe, C=capped, D=fsum(levels)/LENGTH, L=longest, Y=same,
                  **{k: counts[k] for k in EXTRA})
    return result, observed, timer


def unblinding(first, other, start):
    """Return the first different receipt time, verifying decisions through it."""
    a, x = first
    b, y = other
    for j, (u,v) in enumerate(zip(x,y,strict=True)):
        left, right = a[j], b[j]
        if u != v:
            require(CUT+j >= start and left[0] == right[0] and left[1]&15 == right[1]&15
                    and left[2:] == right[2:], "decision before first evidence", j)
            return CUT+j+1
        require(left == right, "unearned difference", j)
    return None


def movement(a, b, shadow=None):
    """Compare two interventions before any disagreement in logged inputs."""
    commands = [j for j, (x,y) in enumerate(zip(a,b,strict=True)) if x[0]&7 != y[0]&7]
    first = next((j for j, (x,y) in enumerate(zip(a,b,strict=True)) if x != y), None)
    result = dict(commands=len(commands), first=commands[0]+CUT+1 if commands else None,
                  difference=first+CUT+1 if first is not None else None)
    if shadow is not None and first is not None:
        x, y = a[first], b[first]
        if x[2] != y[2] and x[3] == y[3]:
            result["distance"] = [(z[2] ^ shadow[first]).bit_count() for z in (x,y)]
    return result


def inspect(job, row, policies=ARMS):
    seed, stream = job
    require((row["seed"], row["stream"]) == job and set(row["branches"]) == set(CASES),
            "wrong pair")
    prefix = unpack(row["prefix"], CUT)
    total = (2 + int(NEW in policies))*CUT + len(CASES)*LENGTH*len(policies)
    require(sum(row["routes"].get(k, 0) for k in ("normal", "direct", "familiar")) == total,
            "structural checks missing")
    saved, reveal, data = {}, {}, {}
    for case in CASES:
        scenario = row["branches"][case]
        clockwork = clock(seed, case)
        require(scenario["calendar"] == clockwork[2] and set(scenario["logs"]) == set(policies),
                "branch mismatch", case)
        logs = {m:unpack(scenario["logs"][m], LENGTH) for m in policies}
        stats, pairs, reference = {}, {}, None
        for m, log in logs.items():
            stats[m], events, rule = replay(prefix, log, clockwork, m)
            if m == NEW:
                reference = rule
            if m in saved:
                reveal[m] = unblinding(saved[m], (log,events), clockwork[3])
            else:
                saved[m] = log,events
        if NEW in policies:
            pairs = {m:movement(logs[NEW], logs[m], reference if m == ABLATE[0] else None)
                     for m in policies if m != NEW}
        data[case] = dict(metrics=stats, moves=pairs)
    return dict(seed=seed, reveal=reveal, branches=data)
