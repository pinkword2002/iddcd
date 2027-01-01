"""Numeric stress replay. No policy, simulator or study runner is instantiated.

The world is regenerated in integer coordinates; masks for the four control
arms are independently derived from paid receipts and the logged 221 lens.
"""
from base64 import b64decode
from collections import Counter
from hashlib import sha256
from math import fsum
from random import Random
from struct import pack, Struct

from audit_check221 import Calendar
from check218 import physical, require

WIRE = Struct("<HBII")
CUT, END, LENGTH = 1024, 2240, 1216
CASES = ("full", "partial")
REFERENCES = ("local", "timer", "plain", "hold")
BASE = ("adaptive224", *REFERENCES)
CANDIDATE = "adaptive225"
ALL = (*BASE, CANDIDATE)
AT = (12, 36, 72, 96)


def clock(seed, condition):
    require(condition in CASES, "stress condition")
    c = Calendar(seed)
    agenda = c.schedules["cycle"][:CUT]
    roles = c.origin
    rng = Random(f"rival225/shift/{seed}")
    homes = [[s for s in range(20) if roles[s] == k] for k in range(5)]
    for epoch in range(12):
        keys = list(range(5))
        rng.shuffle(keys)
        a, b, d, e, unused = keys
        blocked = sum(1 << s for s in (*homes[a], *homes[d]))
        swap = {a: b, b: d, d: e, e: a, unused: unused}
        changed = tuple(swap[x] for x in roles)
        relapse = list(roles)
        for key in keys[:4]:
            site = homes[key][rng.randint(0, 3)]
            relapse[site] = swap[key]
        recovery = roles if condition == "full" else tuple(relapse)
        require(all(tuple(row.count(k) for k in range(5)) == (4,)*5
                    for row in (changed, recovery)), "imbalanced replacement")
        require(sum(x != y for x, y in zip(roles, recovery)) ==
                (0 if condition == "full" else 4), "remaining switches")
        for j in range(96):
            if j < 12:
                agenda.append((roles, blocked, a))
            else:
                law = changed if j < 36 else recovery if j < 72 else roles
                agenda.append((law, 0, 5))
    agenda.extend([(roles, 0, 5)]*64)
    ticks, proof = [], sha256()
    for (law, disabled, need), (rate, wet, help_, size, faulty) in zip(agenda, c.draw, strict=True):
        proof.update(pack("<20BIB", *law, disabled, need))
        drift = tuple(v + .02 if k == need else v for k, v in enumerate(rate))
        closed = frozenset(s for s in range(20) if disabled & (1 << s))
        ticks.append((c.graph, c.button, law, closed, drift, wet, help_, size, faulty))
    return c.root, ticks, proof.hexdigest()


def unpack(raw, n):
    data = b64decode(raw, validate=True)
    require(len(data) == WIRE.size*n, "ledger length")
    return list(WIRE.iter_unpack(data))


class Witnesses:
    """Use disjoint sets of sites to check the implementation's signed count."""
    def __init__(self, policy):
        self.policy = policy
        self.records = {}
        self.epoch = {}

    def mask(self, t):
        return sum(1 << site for site, (role, stamp) in self.records.items()
                   if role in self.epoch and stamp < self.epoch[role][0] and t < self.epoch[role][1])

    def delivery(self, t, site, role):
        previous, stamp = self.records.get(site, (None, 0))
        self.records[site] = (role, t)
        if self.policy not in ("timer", "local", "hold") or previous is None:
            return
        if previous == role:
            if role in self.epoch:
                start, end, fails, valid = self.epoch[role]
                if stamp < start and end > t:
                    require(site not in fails | valid, "repeated old witness", t)
                    valid.add(site)
                    if self.policy == "timer":
                        self.epoch[role][1] = min(end, t+6)
                    if self.policy == "local" and len(fails) == len(valid):
                        del self.epoch[role]
            return
        for k in (previous, role):
            row = self.epoch.get(k)
            if row is None or row[1] <= t or row[0] <= stamp:
                row = self.epoch[k] = [t, t, set(), set()]
            require(site not in row[2] | row[3], "non-independent vote", t)
            row[1] = t + (24 if self.policy == "timer" else 32)
            row[2].add(site)


def replay(prefix, path, calendar, policy):
    initial, ticks, _ = calendar
    law = Witnesses(policy)
    state = initial
    charges = []
    delays = [0]*6
    previous_probe = -100
    prev_mask = 0
    high = cap = L = Y = 0
    counter, levels = Counter(), []
    require(len(prefix) == CUT and len(path) == LENGTH and policy in ALL, "branch extent")
    for i, (entry, flags, mask, lens) in enumerate(prefix + path):
        cmd, fee = entry & 7, (entry >> 3) & 511
        read, launched = (entry >> 12) & 7, entry >> 15
        event = flags & 7
        require(mask < 2**20 and lens < 2**20 and not (mask & lens)
                and flags < 64 and event <= 4 and read == (event == 3)
                and launched == (event == 4) and (not launched or cmd in (1,2,3))
                and (not flags & 8 or event in (2,4)), "inconsistent accounting", i)
        if event in (2, 4):
            require(i-previous_probe >= 6, "repeated probe", i)
            previous_probe = i
        charges.append((cmd == 6, read, launched))
        require(all(sum(values) <= limit for values, limit in
                    zip(zip(*charges[-32:]), (2, 10, 4), strict=True)), "rolling charge")
        site, gaps = state[:2]
        raw_roles, closed = ticks[i][2:4]
        available = sum(1 << s for s in law.records)
        require(not mask & ~available, "unseen record hidden", i)
        if i < CUT:
            require(not mask, "influenced common prefix")
        else:
            if policy in REFERENCES:
                require(mask == law.mask(i) & ~lens, "wrong reference mask", policy, i)
            counter["fee"] += fee
            counter["hidden"] += mask.bit_count()
            counter["mask_steps"] += bool(mask)
            counter["urgent_masks"] += bool(mask) and max(gaps) >= .75
            # Count only uninterrupted versions that re-enter the available
            # planning set and are not covered by an independent 221 lens.
            release = prev_mask & ~(mask | lens)
            while release:
                bit = release & -release
                s = bit.bit_length()-1
                release ^= bit
                if s not in closed:
                    wrong = int(law.records[s][0] != raw_roles[s])
                    counter["reentry"] += 1
                    counter["wrong"] += wrong
                    if max(gaps) >= .75:
                        counter["pressing"] += 1
                        counter["pressing_wrong"] += wrong
        state, average, severe, hit, *_ = physical(state, ticks[i], i, cmd, fee)
        require(flags >> 4 == severe+2*hit, "false receipt", i)
        prev_mask = mask
        if hit:
            law.delivery(i+1, site, raw_roles[site])
            prev_mask &= ~(1 << site)
        if i < CUT:
            continue
        d = state[1]
        levels.append(average)
        high += severe
        cap += max(d) >= 1.
        for j, ranking in enumerate((*d, max(d))):
            delays[j] = delays[j]+1 if ranking >= .75 else 0
        Y = max(Y, *delays[:5])
        L = max(L, delays[5])
    require(0 <= Y <= L <= high <= LENGTH and 0 <= cap <= high, "metric bounds")
    names = ("fee", "hidden", "mask_steps", "urgent_masks", "reentry",
             "wrong", "pressing", "pressing_wrong")
    return dict(S=high, C=cap, L=L, Y=Y, D=fsum(levels)/LENGTH,
                **{k: counter[k] for k in names})


def inspect(job, row, policies=ALL):
    seed, stream = job
    require(row["seed"] == seed and row["stream"] == stream and
            set(row["conditions"]) == set(CASES), "incomplete or wrong pair")
    prefix = unpack(row["prefix"], CUT)
    output, prior = {}, {}
    hist = row["checked"]
    require(sum(hist.get(route, 0) for route in ("familiar","normal","direct")) ==
            CUT*(1+int(CANDIDATE in policies)) + LENGTH*len(policies)*len(CASES),
            "incomplete structural audit")
    for case in CASES:
        scenario = row["conditions"][case]
        calendar = clock(seed, case)
        require(calendar[2] == scenario["calendar"] and
                set(scenario["arms"]) == set(policies), "calendar or branch drift")
        logs = {m: unpack(scenario["arms"][m], LENGTH) for m in policies}
        for m, items in logs.items():
            if m in prior:
                require(items[:36] == prior[m], "premature world separation", m)
            prior[m] = items[:36]
        results = {m: replay(prefix, logs[m], calendar, m) for m in policies}
        labels = [(m, "local") for m in policies if m != "local"]
        labels.extend((CANDIDATE, m) for m in ("adaptive224","timer") if CANDIDATE in policies)
        differs = {}
        for m, n in labels:
            idx = [i for i,(x,y) in enumerate(zip(logs[m],logs[n],strict=True)) if x[0]&7 != y[0]&7]
            differs[m+"-"+n] = [len(idx), CUT+1+idx[0] if idx else None]
        output[case] = dict(metrics=results, commands=differs)
    return dict(seed=seed, conditions=output)
