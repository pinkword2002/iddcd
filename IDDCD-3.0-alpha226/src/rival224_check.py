"""Replay masks, account for outcomes, and independently check all six intervals.

The reconstruction uses integer places, the Alpha 221 field, the 222 proposals
and its pre-existing teacher. It imports neither the rival policy nor Alpha 224.
The planner's action is taken from the ledger. This validates the realized
trajectory and vote filters, not how the planner arrived at each action.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path
from random import Random
from struct import pack
from types import SimpleNamespace as Namespace
from unittest.mock import patch
import json

import audit_check221 as numeric
import physical221 as replay
from belief221 import Field221
from check218 import physical, require
from data219 import HERE, digest, jsonline, load_rows
from network222 import Network222
from prev212 import SITES212
from rival222 import Teacher222

T, CUT = 2240, 1024
POST = T-CUT
LABELS = ("8-8", "8-32", "32-8", "32-32")
R, A, B, C, F = NAMES = ("rival224", "adaptive224", "adaptive223", "adaptive222", "nodirection224")


def clock(seed, label):
    """Rebuild a numeric calendar by truncating the full pair condition."""
    early, late = map(int, label.split("-"))
    require(label in LABELS, "duration label")
    cal = numeric.Calendar(seed)
    ticks = []
    signature = sha256()
    for t, ((roles, mask, need), draw) in enumerate(
            zip(cal.schedules["pair"], cal.draw, strict=True)):
        epoch, age = divmod(t-192, 96)
        if 0 <= epoch < 20 and 30 + (early if epoch < 9 else late) <= age < 62:
            roles = cal.origin
        signature.update(pack("<20BIB", *roles, mask, need))
        trend, weather, help_g, amount, noisy = draw
        rates = tuple(v+.02 if j == need else v for j,v in enumerate(trend))
        blocked = frozenset(s for s in range(20) if mask & (1 << s))
        ticks.append((cal.graph, cal.button, roles, blocked, rates, weather, help_g, amount, noisy))
    return cal.root, ticks, signature.hexdigest()


def duration(examples):
    """Enumerate every classifier by error count, without the policy's scan."""
    positive = sum(y for x,y in examples)
    baseline = min(positive, len(examples)-positive)
    if baseline < 5:
        return None
    errors, age = min((sum((x[5] <= k) != bool(y) for x,y in examples), k)
                      for k in range(64))
    return age if errors < baseline else None


def matches(p, x):
    for i, tests in enumerate(p.clauses):
        if p.regions and not p.regions[i].live:
            continue
        if all((x[j] <= age) == bool(left) for j, age, left in tests):
            return True
    return False


class Filter:
    """Independent arithmetic for the comparison arm. No graph state copied."""
    def __init__(self, direction):
        self.net = Network222("adaptive222")
        self.teacher = Teacher222()
        self.field = Field221()
        self.book = {}
        self.last_change = {}
        self.direction = direction
        self.age = None
        self.hash = sha256()
        self.stats = Counter()
        self.checks = Counter()

    def cast(self, x, critical, ready):
        scores = [0.]*4
        ids = [0]*4
        self.stats["tested"] += 1
        banned = critical or self.age is None
        sign = self.age is not None and x[5] <= self.age
        self.stats["emergency" if critical else "no_rule" if self.age is None else
                   "allow_hold" if sign else "allow_keep"] += 1
        for p in ready:
            self.stats["inputs"] += 1
            m = (p.good*.53-p.bad*.47)/(p.good+p.bad+3.)
            if not p.sign:
                m = -m
            if p.source:
                self.stats["scanned_external"] += 1
                if banned or m <= .055 or (self.direction and sign != bool(p.sign)):
                    continue
                self.stats["admitted_external"] += 1
            if not matches(p, x):
                continue
            j = 2*p.source+p.sign
            if max(.01,m) > scores[j]:
                ids[j], scores[j] = p.uid, max(.01,m)
        n0, n1, e0, e1 = scores
        m = (max(n1,e1)+min(n1,e1)*.2) - (max(n0,e0)+min(n0,e0)*.2)
        if e0 or e1:
            self.checks["external_votes"] += 1
            self.checks["external_pivotal"] += (m > .06) != (n1-n0 > .06)
            require(not critical, "vote during emergency")
        return tuple(ids), m

    def step(self, state, i, cmd, out, mask):
        net, book = self.net, self.book
        site = state[0]
        relevant = net.memory.recent
        suspended = 0
        voters = []
        predicted = None
        old = book.get(site)
        feature = net.memory.encode(i, old) if old else None
        if i >= CUT and relevant:
            occupied = self.field.occasion.base if self.field.eligible(i, "adaptive222") else ()
            ready = [p for p in net.nodes.values() if p.live]
            for s,rec in book.items():
                if s in occupied or rec[2]+1 >= i:
                    continue
                x = net.memory.encode(i,rec)
                # Age 64 may remain in the feature after the event leaves the deque.
                time = self.last_change.get(rec[0], -1)
                require(x[5] == (min(i-time,65) if time > rec[2]+1 else 65), "age mismatch", i)
                ids, power = self.cast(x, max(state[1]) >= .75, ready)
                if any(ids):
                    voters.append((SITES212[s], ids, power))
                if power > .06:
                    suspended |= 1 << s
                if s == site:
                    predicted = power > .06
        self.hash.update(repr((i,tuple(voters))).encode())
        require(suspended == mask, "incorrect record mask", i)
        updated,_,_,hit,done,_,intake,expense = out
        before = old[0] if old is not None else None
        if hit:
            new = intake.index(max(intake))
            if before is not None and before != new:
                self.last_change[before] = self.last_change[new] = i+1
            book[site] = (new, None, i, None)
            net.feedback(i+1, site, before, new, feature, predicted)
            if self.teacher:
                self.teacher.observe(i+1, site, before, new)
        else:
            net.advance(i+1)
        receipt = Namespace(action=cmd,gaps=updated[1],expense=expense,intake=intake,
                            site=site,after=Namespace(site=updated[0]))
        self.field.step(i+1,state[1],receipt,before,book,done and not hit,"adaptive222")
        if self.teacher:
            if (i+1) % 4 == 0 and net.memory.recent:
                suggestions = self.teacher.mask(i+1,book)
                net.demonstrate(i+1, [(net.memory.encode(i+1,r),int(s in suggestions))
                                      for s,r in book.items()])
            if i+1 == CUT:
                self.age = duration(net.examples)
                net.sever(i+1)
                self.teacher = None

    def finish(self, arm):
        require(arm["trace"] == self.hash.hexdigest(), "vote trace")
        require(arm["duration"] == self.age, "fitted age")
        for name in ("external_votes","external_pivotal"):
            require(self.checks[name] == arm["network"][name], "vote counts", name)
        if self.direction:
            expected = dict(arm["meter"])
            require(expected.pop("stopped") and expected.pop("duration") == self.age, "stop")
            require(set(expected) == {"tested","emergency","no_rule","disabled","allow_hold",
                    "allow_keep","inputs","admitted_external","scanned_external"} and
                    all(self.stats[k] == v for k,v in expected.items()), "gate ledger")
        return sum(self.stats[k] for k in ("emergency","no_rule","allow_hold","allow_keep"))


def verify_arm(name, arm, initial, ticks, full):
    check = Filter(name == R) if full and name in (R,F) else None
    ledger = replay.decode(arm["masks"], T)
    seen = {}
    masks = [0,0]
    last = [CUT-1]*6
    number = Counter()
    facts = bytearray()

    def watch(state,tick,i,cmd,tokens):
        mask = int.from_bytes(ledger[i*3:i*3+3],"little")
        require(mask < 1 << 20 and (not mask or i >= CUT), "unearned masking")
        pending = mask
        while pending:
            q = (pending & -pending).bit_length()-1
            require(q in seen and seen[q][1]+1 < i, "record missing or too recent")
            masks[seen[q][0] != tick[2][q]] += 1
            pending &= pending-1
        out = physical(state,tick,i,cmd,tokens)
        new,d,h,hit,_,cost,_,_ = out
        site = state[0]
        facts.append(tick[2][site] if hit else 5)
        if hit:
            seen[site] = tick[2][site], i
        if check:
            check.step(state,i,cmd,out,mask)
        if i >= CUT:
            number["hits"] += hit
            number["paid"] += cmd == 6
            number["fees"] += cost
            number["S"] += h
            number["late"] += h and i >= (CUT+T)//2
            number["C"] += max(new[1]) >= 1.
            number["D"] += d
            if not h:
                last[5] = i
            number["L"] = max(number["L"],i-last[5])
            for j, val in enumerate(new[1]):
                if val < .75:
                    last[j] = i
                number["Y"] = max(number["Y"],i-last[j])
        return out

    with patch.object(replay,"physical",watch):
        code = replay.replay(name, arm, initial, ticks, {})
    expected = dict(n=POST, **{k:number[k] for k in ("L","Y","hits","paid","fees")},
                    D=number["D"]/POST, C=number["C"]/POST,
                    S=number["S"]/POST, late=number["late"]/(POST//2))
    require(set(expected) == set(arm["post"]) and
            all(replay.same(v,arm["post"][k]) for k,v in expected.items()), "post metrics")
    count = check.finish(arm) if check else 0
    end, mid = arm["network"], arm["cut"]
    require(sum(arm["routes"].get(k,0) for k in ("normal","direct","familiar")) == T,
            "missing routes")
    require(masks == [arm["masked_valid"],arm["masked_stale"]] and
            sum(masks) == end["masked"] and not mid["votes"] and not mid["teacher_live"]
            and not end["teacher_live"] and not end["teacher_rejections"] and end["peak"] <= 20
            and not mid["raw_labels"] and not end["raw_labels"], "demonstrator or vote anomaly")
    for metric in ("teacher_labels","teacher_calls","teacher_receipts","teacher_positive"):
        require(end[metric] == mid[metric], "late demonstration")
    return code, facts, count


def verify_block(rows, full=False):
    require([r["case"] for r in rows] == list(LABELS), "case order")
    conditions = {}
    audit = Counter()
    for row in rows:
        case = row["case"]
        prefix = case.split("-")[0]
        start, ticks, h = clock(row["seed"],case)
        require(h == row["calendar"], "changed clock", case)
        arms = row["arms"]
        warm = set()
        for metric in ("teacher_labels","teacher_calls","teacher_receipts","teacher_positive"):
            require(len({a["cut"][metric] for a in arms.values()}) == 1, "different teaching")
        for m in (C,F):
            require(arms[m]["cut"] == arms[R]["cut"] and arms[m]["export"] == arms[R]["export"],
                    "different graph or authority")
        require(arms[R]["duration"] == arms[F]["duration"], "unmatched fit")
        for m,arm in arms.items():
            raw, facts, count = verify_arm(m, arm, start, ticks, full)
            warm.add(raw[:3*CUT])
            audit["steps"] += T
            audit["reconstructed_gates"] += count
            audit["masks"] += arm["network"]["masked"]
            if (prefix,m) in conditions:
                other, known = conditions[prefix,m]
                first = next((i for i,(q,p) in enumerate(zip(known,facts,strict=True)) if q != p), T)
                require(first >= 1094 and raw[:3*first] == other[:3*first] and
                        (first == T or raw[3*first:3*first+2] == other[3*first:3*first+2]),
                        "response before distinct delivery")
                audit["branches"] += 1
                audit["branches_with_signal"] += first < T
                audit["branches_with_action_change"] += any(
                    (x&7) != (y&7) for x,y in zip(other[::3],raw[::3],strict=True))
            else:
                conditions[prefix,m] = raw,facts
        require(len(warm) == 1, "policy acted in teaching prefix")
    return audit


def check_intervals(path, root):
    """Integer verification of all six primary CIs using post-cut ledger flags."""
    counts = {}
    rng = Random(52419001)
    stamps = digest(root/"rival224_lock.json")
    profile = Counter()
    stream = load_rows(path)
    for i in range(40):
        stream_id = rng.getrandbits(64)
        rows = []
        for j,case in enumerate(LABELS):
            row = next(stream)
            seed = 52410000+i
            require((row["seed"],row["case"],row["stream"],row["order"],row["lock"]) ==
                    (seed,case,stream_id,(4*i+j)%5,stamps) and set(row["arms"]) == set(NAMES),
                    "row identity")
            rows.append(row)
            for m,arm in row["arms"].items():
                data = replay.decode(arm["actions"], T)
                counts[seed,case,m] = sum((v>>4)&1 for v in data[3*CUT+2::3])
        profile.update(verify_block(rows,True))
    require(next(stream,None) is None, "unexpected trailing row")
    stats = json.loads(path.with_name("rival224.json").read_bytes())
    require(stats["archive"] == digest(path) and stats["lock"] == stamps, "unmatched study")
    reb = Random(52419002)
    draws = [bytes(reb.randrange(40) for _ in range(40)) for _ in range(50000)]
    pairs = ((R,A),(R,B),(R,C),(R,F),(A,B),(R,A))
    for j,(left,right) in enumerate(pairs):
        delta = []
        for seed in range(52410000,52410040):
            values = [counts[seed,k,left]-counts[seed,k,right] for k in LABELS]
            delta.append(values[1]+values[2] - (values[0]+values[3] if j == 5 else 0))
        ordered = sorted(sum(map(delta.__getitem__,draw)) for draw in draws)
        divisor = 40*2*POST
        expected = [sum(delta)/divisor]
        for p in (1,239):
            idx, offset = divmod(p*49999,240)
            expected.append(((240-offset)*ordered[idx]+offset*ordered[idx+1])/(240*divisor))
        key = left+"-"+right if j < 5 else "interaction"
        saved = stats["primary"][key]
        require(all(isclose(a,b,rel_tol=0,abs_tol=1.e-13) for a,b in zip(
                expected,[saved["mean"],*saved["interval"]],strict=True)), "interval", key)
        stable = sum(v != 0 for v in delta) >= 12 and all(
            (sum(delta)-v)*sum(delta)>0 for v in delta)
        require(saved["confirmed"] == (stable and (expected[1] > 0 or expected[2] < 0))
                and saved["equal"] == delta.count(0) and saved["lower"] == sum(z < 0 for z in delta),
                "primary decision", key)
        profile["independent_intervals"] += 1
    return dict(profile)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--out",type=Path,default=HERE)
    args = cli.parse_args()
    print(jsonline(check_intervals(args.out/"rival224.jsonl.gz", HERE)))
