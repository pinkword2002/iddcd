"""Paired out-of-distribution challenge. See shift_plan216.md.

The scheduler below belongs to the evaluator. No scene label, controller
instance reference, clock boundary or unchosen outcome enters the agent.
Only an actual action can change its observation or earn a receipt.
"""
from __future__ import annotations

from collections import deque
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from math import floor, isfinite
from random import Random
from statistics import fmean

from lean210 import Lean210
from mind215 import Individual215
from prev212 import Habitat212


SEEDS = range(2167101, 2167125)
AGENT_SEED = 714
WARM = 288
SPAN = 96
TOTAL = WARM + 5 * SPAN
PHASES = {"prefix": WARM, "reverse": SPAN, "common": SPAN,
          "return": SPAN, "settled": 2 * SPAN}
LINES = ("stable", "changed")
NEW = ("adaptive", "unguarded")
INTERVENE = (*NEW, "full")
POLICIES = (*INTERVENE, "recent", "base", "lean")
B = 16_000
BOOT_SEED = 2167491


def check(ok, msg):
    if not ok:
        raise AssertionError(msg)


class Shift216(Habitat212):
    """Site hazard is unrelated to visible feature order and balanced per role."""
    def __init__(self, seed, line):
        if line not in LINES:
            raise ValueError(line)
        super().__init__(seed, "pristine")
        order = Random("shift216/groups/" + str(seed))
        self._exposed = set()
        for j in range(5):
            peers = [site for site, (role, _) in self.law.items() if role == j]
            check(len(peers) == 4, "a required role is missing")
            self._exposed.update(order.sample(peers, 2))
        self._line = line
        self._fail = Random("shift216/failure/" + str(seed))

    def hazard(self, site):
        """Private evaluator function. Clock is zero-based before each action."""
        high = site in self._exposed
        if self._line == "changed":
            if WARM <= self.t < WARM + SPAN:
                high = not high
            elif WARM + SPAN <= self.t < WARM + 2 * SPAN:
                return .38
        return .74 if high else .02

    def step(self, a, tokens=0):
        if (type(a) is not int or not 0 <= a <= 6 or
                type(tokens) is not int or not 0 <= tokens <= 256):
            raise ValueError("invalid command")
        outage = self._fail.random() < self.hazard(self.site)
        if a in (4, 5) and outage:
            # Replace the simulator's private copy only. The agent saw the
            # original lamp state. No separate fault indicator is sent back.
            self.public = replace(self.public, ready=False)
        return super().step(a, tokens)


def make(policy):
    if policy in NEW:
        from mind216 import Individual216
        return Individual216(AGENT_SEED, mode=policy)
    if policy == "lean":
        return Lean210(AGENT_SEED)
    if policy not in POLICIES:
        raise ValueError(policy)
    return Individual215(AGENT_SEED, mode=policy)


def window(a, w, policy, steps, paid, *, reads=None, match=False, cleared=False):
    check(a.t == w.t, "misaligned clocks")
    if reads is None:
        reads = deque(maxlen=11)
    old_n = getattr(a, "queries215", 0)
    gap = fees = 0.
    severe = delivered = old_uses = mentioned = withheld = switches = 0
    actions = bytearray()
    prefix = sha256()
    if match:
        prefix.update(repr((w.public, w.gaps)).encode())
    for _ in range(steps):
        obs = w.public
        initial_queries = getattr(a, "queries215", 0)
        action = a.decide(obs, w.gaps)
        info = a.last
        tokens = info["tokens"]
        check(info["calls"] <= 1 and info["expanded"] <= 6 and
              info["valued"] <= 7 and not info.get("scanned", 0)
              and not (action in (4, 5) and not obs.ready), "access contract")
        if action == 6:
            paid.append(w.t)
            check(len(paid) < 3 or paid[-1] - paid[0] >= 32, "measurement budget")
        if policy in NEW:
            delta = a.queries215 - initial_queries
            meta = a.trace216
            check(delta in (0, 1) and meta["read"] == delta, "retrieval budget")
            check(len(a.refs) <= 4, "too many fetched experiences")
            if delta and policy == "adaptive":
                reads.append(w.t)
                check(len(reads) < 11 or reads[-1] - reads[0] >= 32, "rolling access")
            withheld += int(bool(meta["blocked"]))
            switches += int(bool(meta["switched"]))
        if policy != "lean":
            refs = set(a.refs)
            if refs:
                check(refs <= {e["seq"] for e in a.episodes}, "invalid reference")
                check(max(refs) <= w.t, "future observation")
                mentioned += len(refs)
                if w.t >= WARM and min(refs) <= WARM:
                    check(not cleared, "cleared event came back")
                    old_uses += 1
        r = w.step(action, tokens)
        check((r.serial, r.action, r.site) == (w.t, action, obs.site), "wrong receipt")
        if match:
            prefix.update(repr((action, tokens, r)).encode())
        a.receive(r)
        actions.append(action)
        gap += sum(r.gaps) / 5
        severe += int(max(r.gaps) >= .75)
        delivered += int(any(r.intake))
        fees += sum(r.expense)
    check(w.t == a.t, "unfinished receipt")
    row = dict(gap=gap / steps, severe=severe / steps, service=delivered / steps,
               cost=fees / steps, searches=getattr(a, "queries215", 0)-old_n,
               with_prefix_refs=old_uses, refs=mentioned)
    if policy in NEW:
        row.update(blocked_steps=withheld, switches=switches)
    if match:
        row["public_sha256"] = prefix.hexdigest()
    return row, bytes(actions)


def episode(seed, line, policy):
    a = make(policy)
    w = Shift216(seed, line)
    paid = deque(maxlen=3)
    reads = deque(maxlen=11)
    rows, acts = {}, bytearray()
    cleared_actions = None
    for phase, steps in PHASES.items():
        if phase == "reverse" and policy in INTERVENE:
            # Snapshot before the shift. Existing predictors and gating scores
            # remain intact. No branch-specific outcome is shared on return.
            check(a.pending is None and len(a.episodes) > 0, "not an exposed origin")
            origin = len(a.episodes)
            branch = deepcopy(a, {id(a.port.bank): a.port.bank})
            branch.episodes.clear()
            other = deepcopy(w)
            check(a.rng.getstate() == branch.rng.getstate(), "agent RNG changed")
            rows["clear"], cleared_actions = window(
                branch, other, policy, SPAN, paid.copy(), reads=reads.copy(), cleared=True)
            check(w.t == WARM and len(a.episodes) == origin, "fork affected origin")
            rows["removed"] = origin
        rows[phase], actions = window(a, w, policy, steps, paid, reads=reads, match=phase=="prefix")
        if phase == "reverse" and cleared_actions is not None:
            rows["first_difference"] = next((i for i, (x, y) in enumerate(
                zip(actions, cleared_actions, strict=True), 1) if x != y), None)
        acts.extend(actions)
    check(w.t == TOTAL == len(acts), "wrong horizon")
    rows["actions_sha256"] = sha256(acts).hexdigest()
    return rows


def pair(seed, policy):
    row = {line:episode(seed, line, policy) for line in LINES}
    check(row["stable"]["prefix"] == row["changed"]["prefix"], "different prefix")
    return row


def weighted(row, phases, key):
    return sum(PHASES[p]*row[p][key] for p in phases) / sum(PHASES[p] for p in phases)


def cost_old(x):
    return x["reverse"]["gap"] - x["clear"]["gap"]


def theta(row):
    return cost_old(row["changed"]) - cost_old(row["stable"])


def effects(case):
    a, b = (case[m] for m in NEW)
    def diff(line, phases, key="gap"):
        return weighted(a[line], phases, key)-weighted(b[line], phases, key)
    post = tuple(PHASES)[1:]
    return (theta(b), theta(a)-theta(b), diff("changed", ("reverse",)),
            diff("stable", post), diff("changed", post, "severe"),
            diff("changed", ("return", "settled")))


def percentile(values, prob):
    i = (len(values)-1)*prob
    lo = floor(i)
    return values[lo]+(i-lo)*(values[lo+1]-values[lo])


def summarize(records):
    check([r["seed"] for r in records] == list(SEEDS), "wrong sample")
    table, stale = {}, {}
    for p in POLICIES:
        table[p] = {}
        for line in LINES:
            group = [r[p][line] for r in records]
            phases = list(PHASES)
            if p in INTERVENE:
                phases += ["clear"]
            table[p][line] = {
                phase:{key:fmean(x[phase][key] for x in group)
                       for key in group[0][phase] if key != "public_sha256"}
                for phase in phases}
            table[p][line]["post"] = {
                key:fmean(weighted(x, tuple(PHASES)[1:], key) for x in group)
                for key in ("gap", "severe", "service", "cost")}
        if p in INTERVENE:
            stale[p] = dict(theta=fmean(theta(r[p]) for r in records))
            for line in LINES:
                vals = [r[p][line] for r in records]
                stale[p][line] = dict(gap_keep_minus_clear=fmean(map(cost_old, vals)),
                    keep_higher=sum(cost_old(x) > 0 for x in vals),
                    changed_actions=sum(x["first_difference"] is not None for x in vals),
                    old_ref_worlds=sum(x["reverse"]["with_prefix_refs"]>0 for x in vals))
    rules = (("unguarded_theta", ">", 0), ("theta_difference", "<", 0),
             ("reverse_gap", "<", 0), ("stable_post_gap", "<=", .005),
             ("changed_post_severe", "<=", .01), ("return_and_settled_gap", "<=", .005))
    rng = Random(BOOT_SEED)
    n = len(records)
    samples = [[rng.randrange(n) for _ in range(n)] for _ in range(B)]
    tests = {}
    q = .025/len(rules)
    for (name, relation, bound), diffs in zip(rules, zip(*map(effects, records)), strict=True):
        dist = sorted(sum(diffs[i] for i in ids)/n for ids in samples)
        lo, hi = percentile(dist, q), percentile(dist, 1-q)
        check(isfinite(lo) and isfinite(hi) and lo <= hi, "invalid interval")
        passes = (lo > bound if relation == ">" else
                  hi < bound if relation == "<" else hi <= bound)
        tests[name] = dict(point=fmean(diffs), interval=[lo,hi],
                           bound=bound, relation=relation, passes=passes)
    return dict(summary=table, activity=stale, tests=tests,
                supports=all(t["passes"] for t in tests.values()))


def run():
    rows = [dict(seed=seed, **{p:pair(seed,p) for p in POLICIES}) for seed in SEEDS]
    return dict(seeds=len(SEEDS), resamples=B,
                actions=len(SEEDS)*len(LINES)*(TOTAL*len(POLICIES)+SPAN*len(INTERVENE)),
                **summarize(rows), records=rows)


if __name__=="__main__":
    print(json.dumps(run(), allow_nan=False, sort_keys=True, ensure_ascii=False))
