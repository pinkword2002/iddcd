"""Independent single-teacher replay of Alpha 226. Standard library only.

The inferred clock stores bitsets of surviving versions. The public teacher is
evaluated separately, from observation dates. No simulation, policy imports,
scene names, candidate predictions or hidden calendar are inputs to either.
"""
from itertools import product
import json
from math import isclose
from pathlib import Path
from random import Random
from typing import NamedTuple


MODES = ("adaptive226", "noopen226", "mute226", "unrated226", "nonempty226",
         "nocue226", "prior226", "ungraded226", "native226", "sham226", "empty226")
# Scope: departing role, arriving role, their union, every role. The second
# bit requests a new cohort on each conflict. Entries are ordered by simplicity.
RULES = tuple(sorted(
    ((s, r, h, k) for s, r, h, k in
     product(range(4), range(2), (8, 12, 16, 24, 32, 48), (-1, 0, 3, 6, 12)) if k < h),
    key=lambda x: (int(x[3] >= 0) + int(x[1] == 0) + int(x[0] == 2), *x[2:], *x[:2])))


class _Hit(NamedTuple):
    t: int
    bit: int
    old: int | None
    new: int
    previous: int
    cohorts: tuple  # eligible sites per role just before assigning this receipt


def _hits(events, steps):
    """Confirm chronological order, unique step, and every claimed previous role."""
    book = {}
    roles = [0]*5
    last = 0
    for t, site, old, new in events:
        if (type(t) is not int or not last < t <= steps or
                type(site) is not int or not 0 <= site < 20 or
                type(new) is not int or not 0 <= new < 5 or
                old is not None and type(old) is not int):
            raise ValueError(f"malformed or unordered receipt at {t!r}")
        bit = 1 << site
        role, previous = book.get(bit, (None, 0))
        if old != role:
            raise ValueError(f"old role at {t}: {old!r} differs from {role!r}")
        last = t
        if role is not None:
            roles[role] ^= bit
        yield _Hit(t, bit, role, new, previous, tuple(roles))
        book[bit] = new, t
        roles[new] |= bit


def _labels(hits, cut, mode, stream):
    """Rebuild the entire public schedule, independent of student acceptance."""
    shuffle = None
    if mode == "sham226":
        if stream is None:
            raise ValueError("sham226 requires its original shuffle stream")
        shuffle = Random("222/negative-control/"+str(stream))
    history = {}
    alarms = {}
    queries = {}
    last = -64
    for t in range(1, cut+1):
        event = hits.get(t)
        if event is not None:
            _, bit, x, y, when, _ = event
            if x is not None and x != y:
                last = t
                for role in (x, y):
                    start, expiry = alarms.get(role, (0, 0))
                    continued = t < expiry and when < start
                    alarms[role] = (start if continued else t, t+24)
            elif x is not None and x in alarms:
                start, expiry = alarms[x]
                if when < start:
                    alarms[x] = start, min(expiry, t+6)
            history[bit] = y, t
        if t % 4 or t-last >= 64:
            continue
        labels = [r in alarms and at < alarms[r][0] and t < alarms[r][1]
                  for r, at in history.values()]
        if shuffle is not None:
            shuffle.shuffle(labels)
        yes = sum(b for b, answer in zip(history, labels, strict=True) if answer)
        queries[t] = (yes, len(history))
    return queries


class _Clock:
    """A cohort is a set of still-unreplaced records, never a guessed role."""
    __slots__ = ("rule", "groups")

    def __init__(self, rule):
        self.rule = rule
        self.groups = [(0, 0, 0)] * 5  # opening, expiry, surviving bits

    def update(self, e):
        role = e.old
        if role is None:
            return
        scope, restart, span, tail = self.rule
        start, end, members = self.groups[role]
        if role == e.new and members & e.bit and tail >= 0:
            end = min(end, e.t+tail)
        self.groups[role] = start, end, members & ~e.bit
        if role == e.new:
            return
        affected = ((role,), (e.new,), (role, e.new), range(5))[scope]
        for k in affected:
            start, end, members = self.groups[k]
            if restart or end <= e.t or start <= e.previous:
                start, members = e.t, e.cohorts[k]
            self.groups[k] = start, e.t+span, members

    def mask(self, t):
        bits = 0
        for _, expiry, members in self.groups:
            if expiry > t:
                bits |= members
        return bits


def _fit(tape):
    """Compare whole-site bitsets by Hamming distance, retaining the winner's state."""
    least, ties, chosen, predicted = None, 0, None, 0
    for rule in RULES:
        clock = _Clock(rule)
        errors = count = 0
        for t, hit, target in tape:
            if hit is not None:
                clock.update(hit)
            if target is not None:
                guess = clock.mask(t)
                errors += (target ^ guess).bit_count()
                count += guess.bit_count()
                if least is not None and errors > least:
                    break  # remaining examples can only add errors
        if least is None or errors < least:
            least, ties, chosen, predicted = errors, 1, clock, count
        elif errors == least:
            ties += 1
    return chosen, ties, least, predicted


def _f1(expected, predicted, errors):
    total = expected + predicted
    return (total-errors)/total if total else 0.


class _Evidence:
    """Pre-update checks use only the forecast at the preceding decision."""
    def __init__(self):
        self.checked = self.correct = self.sites = self.grants = self.revoked = 0
        self.mass = self.yes = 0.
        self.live = False

    @property
    def confidence(self):
        return (1+self.yes)/(2+self.mass)

    def qualify(self):
        if self.live and self.confidence < .38:
            self.live = False
            self.revoked += 1
        elif (not self.live and self.checked >= 4 and
              self.sites.bit_count() >= 2 and self.confidence >= .50):
            self.live = True
            self.grants += 1

    def observe(self, clock, event, detached):
        if clock.mask(event.t-1) & event.bit:
            changed = int(event.old != event.new)
            self.sites |= event.bit
            self.checked += 1
            self.correct += changed
            self.mass = .94*self.mass + 1
            self.yes = .94*self.yes + changed
            if detached:
                self.qualify()
        clock.update(event)


def _training(hits, cut, mode, stream):
    evidence = _Evidence()
    connected = bool(cut and mode != "native226")
    queries = _labels(hits, cut, mode, stream) if connected else {}
    network = dict(teacher_calls=len(queries), teacher_labels=sum(n for _, n in queries.values()),
                   teacher_positive=sum(m.bit_count() for m, _ in queries.values()),
                   teacher_receipts=sum(t <= cut for t in hits) if connected else 0)
    split = cut*5//8
    program = dict(labels=0, positive=0, confirm=0, ties=0, train=0., valid=0.,
                   cap=31, sealed=True, candidates=0, expr=None)
    clock = winner = None
    if connected and split:
        tape = [(t, hits.get(t), queries[t][0] if t in queries else None)
                for t in range(1, split+1) if t in hits or t in queries]
        clock, ties, errors, predicted = _fit(tape)
        winner = clock.rule
        if mode != "sham226" and errors:
            raise ValueError("standard teacher missing from the temporal grammar")
        positive = sum(m.bit_count() for t, (m, _) in queries.items() if t <= split)
        labels = sum(n for t, (_, n) in queries.items() if t <= split)
        train = _f1(positive, predicted, errors)
        program.update(positive=positive, labels=labels, ties=ties, train=train)
        if positive < 8 or train < .8:
            clock = None
        else:
            check = errors = predicted = 0
            for t in range(split+1, cut+1):
                if t in hits:
                    evidence.observe(clock, hits[t], False)
                if t in queries:
                    actual = queries[t][0]
                    guess = clock.mask(t)
                    check += actual.bit_count()
                    errors += (actual ^ guess).bit_count()
                    predicted += guess.bit_count()
            valid = _f1(check, predicted, errors)
            program.update(confirm=check, valid=valid, labels=network["teacher_labels"])
            if check < 4 or valid < .7:
                clock = None
            else:
                evidence.qualify()
                program["expr"] = clock.rule
    score = (evidence.correct - .47*evidence.checked)/(evidence.checked+6.)**.5
    sources = [(0, program["expr"], evidence.checked, evidence.correct, score, evidence.live)]
    return clock, winner, evidence, program, sources if connected else [], network


def _quarantine(active, hit):
    """Reconstruct 225's older-version hold. Keys are one-bit site identities."""
    t, bit, old, new, _, cohorts = hit
    prior = active.pop(bit, None)
    # A hit exactly at expiry can still confirm the version used for this action.
    confirm = prior and t <= prior[1] and old == new
    for b, (start, until, role) in tuple(active.items()):
        if t >= until:
            del active[b]
        elif confirm and start == prior[0] and role == new:
            active[b] = start, min(until, t+6), role
    if old is None or old == new:
        return
    for role in (old, new):
        bits = cohorts[role]
        while bits:
            b = bits & -bits
            start, due, _ = active.get(b, (t, t, role))
            active[b] = start, max(due, min(start+36, t+24)), role
            bits ^= b


def _compare(actual, expected, path):
    """Check named fields, preserving integer and boolean distinctions across JSON."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or not expected.keys() <= actual.keys():
            raise ValueError(f"missing summary fields in {path}")
        for key, value in expected.items():
            _compare(actual[key], value, f"{path}.{key}")
        return
    if isinstance(expected, (tuple, list)):
        if not isinstance(actual, (tuple, list)) or len(actual) != len(expected):
            raise ValueError(f"wrong sequence in {path}")
        for i, value in enumerate(expected):
            _compare(actual[i], value, f"{path}[{i}]")
        return
    if type(expected) is float:
        if type(actual) in (int, float) and isclose(actual, expected, rel_tol=0, abs_tol=1e-12):
            return
    elif type(expected) is type(actual) and expected == actual:
        return
    raise ValueError(f"{path}: got {actual!r}, expected {expected!r}")


_REQUIRED = ("t", "lens", "high", "proposed", "rights", "source", "before", "released")


def _check_plan(row, t, known, legacy, proposal, rights, mode, releases):
    takeover = bool(rights & 8)
    before = proposal if takeover else legacy
    source = "program" if takeover else "225"
    for key, expected in (("t", t), ("proposed", proposal), ("rights", rights),
                          ("source", source), ("before", before), ("legacy", legacy)):
        if key in row and (type(row[key]) is not type(expected) or row[key] != expected):
            raise ValueError(f"plan {t}.{key}: got {row[key]!r}, expected {expected!r}")
    released = row["released"]
    if (type(released) is not int or released & ~before or
            released and mode in ("noopen226", "empty226")):
        raise ValueError(f"impossible release at {t}")
    hold = before ^ released
    if "hold" in row and (type(row["hold"]) is not int or row["hold"] != hold):
        raise ValueError(f"hold at {t}")
    voted = row.get("voted", 0 if takeover else None)
    mask = row.get("mask")
    if "voted" in row:
        if (type(voted) is not int or (takeover and voted) or
                voted & (row["lens"] | ~known)):
            raise ValueError(f"invalid competing vote at {t}")
    if "mask" in row:
        if (type(mask) is not int or mask & (row["lens"] | ~known) or hold & ~mask or
                voted is not None and mask != (hold | voted)):
            raise ValueError(f"planner mask at {t}")
    elif voted is not None:
        mask = hold | voted
    if released and mask is None:
        releases.pop("visible", None)
    elif "visible" in releases and mask is not None:
        releases["visible"] += (released & ~mask).bit_count()
    releases["opportunities"] += bool(before)
    releases["before"] += before.bit_count()
    releases["different"] += bool(released)
    releases["released"] += released.bit_count()
    releases["urgent"] += released.bit_count() if row["high"] else 0
    releases["right_count"] += takeover
    releases["empty_takeover"] += takeover and not proposal


def verify(events, plans, *, cut=1024, steps, final=None, mode="adaptive226",
           stream=None, teacher=None):
    """Verify one complete trajectory under the default authority ceiling.

    events: (completed step, site index, previous role or None, observed role).
    plans: one mapping per action from cut+1 through steps. Required fields are
    t, lens, high, proposed, rights, source, before, released. Additional legacy,
    hold, voted and mask bitsets enable more checks. high is pre-decision.
    Optional final and teacher are the archived reports 226 and 222 respectively.
    """
    if (mode not in MODES or type(steps) is not int or type(cut) is not int
            or not 0 <= cut <= steps):
        raise ValueError("bad mode or trajectory length")
    hits = {event.t: event for event in _hits(events, steps)}
    clock, winner, test, program, sources, network = _training(hits, cut, mode, stream)
    if teacher is not None:
        _compare(teacher, network, "teacher")
    stats = dict.fromkeys(("present", "qualified", "proposals", "used", "held",
                           "proposed", "suppressed", "opposed"), 0)
    releases = dict.fromkeys(("opportunities", "before", "different", "released",
                              "urgent", "visible", "right_count", "empty_takeover"), 0)
    checked_prefix = test.checked
    rights = int(clock is not None)
    active = {}
    last, known, empty_override, covered_tests = -64, 0, 0, 0
    rows = iter(plans)
    for t in range(1, steps+1):
        hit = hits.get(t)
        if t > cut:
            row = next(rows, None)
            if not isinstance(row, dict) or any(k not in row for k in _REQUIRED):
                raise ValueError(f"incomplete plan at {t}")
            lens, high = row["lens"], row["high"]
            if (type(lens) is not int or lens & ~known or type(high) not in (int, bool)
                    or high not in (0, 1)):
                raise ValueError(f"invalid lens or urgency at {t}")
            previous = t-1
            legacy = sum(b for b, (_, end, _) in active.items() if end > previous) & ~lens
            proposal = rights = 0
            if clock is not None and mode != "empty226":
                rights = 1 | 16
                stats["present"] += 1
                stats["qualified"] += test.live
                if previous-last < 64:
                    rights |= 2 | 4
                    proposal = clock.mask(previous) & ~lens
                    stats["proposals"] += 1
                    stats["proposed"] += proposal.bit_count()
                    stats["opposed"] += proposal != legacy
                    trusted = test.live and (not high or test.confidence >= .50)
                    blocked = mode == "mute226" or (mode == "nonempty226" and not proposal)
                    if not blocked and (trusted or mode == "unrated226"):
                        rights |= 8
                        stats["used"] += 1
                        stats["held"] += proposal.bit_count()
                        empty_override += int(not proposal and bool(legacy))
                    else:
                        stats["suppressed"] += 1
            _check_plan(row, t, known, legacy, proposal, rights, mode, releases)
            if hit is not None and clock is not None:
                if hit.bit & lens and clock.mask(previous) & hit.bit:
                    covered_tests += 1
                test.observe(clock, hit, True)
        if hit is not None:
            _quarantine(active, hit)
            known |= hit.bit
            if hit.old is not None and hit.old != hit.new:
                last = t
    sentinel = object()
    if next(rows, sentinel) is not sentinel:
        raise ValueError("surplus plan")
    program.update(checked=test.checked, correct=test.correct, live=test.live, rights=rights,
                   confidence=test.confidence, grants=test.grants, revoked=test.revoked, counts=stats)
    if final is not None:
        _compare(final, dict(program=program, selected=0 if clock else None,
                             sources=sources, release=releases), "final")
    return dict(steps=steps, decisions=steps-cut, receipts=len(hits), **network,
                winner=winner, expr=program["expr"], ties=program["ties"],
                train=program["train"], valid=program["valid"], checked_prefix=checked_prefix,
                checked=test.checked, correct=test.correct, lens_checks=covered_tests,
                grants=test.grants, revoked=test.revoked, live=test.live,
                proposals=stats["proposals"], takeovers=stats["used"],
                empty_takeover=releases["empty_takeover"], empty_over_legacy=empty_override)


def check_sample():
    """Use only the archived development receipts and planning fields."""
    data = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))
    rows = (dict(zip(data["columns"], row, strict=True)) for row in data["plans"])
    result = verify(data["events"], rows, steps=data["steps"], cut=data["cut"],
                    teacher=data["teacher"], final=data["final"])
    _compare(data["result"], result, "result")
    return result


if __name__ == "__main__":
    from argparse import ArgumentParser
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="verify the archived development case")
    cli.parse_args()
    print(json.dumps(check_sample(), sort_keys=True))
