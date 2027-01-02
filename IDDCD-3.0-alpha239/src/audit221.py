"""Independent counterexample study for IDDCD 3.0 Alpha 221.

The receiving stations change their dependence structure at a fixed footprint.
No hidden service assignment or intervention schedule enters the controller.
Run the self-contained verifier audit_check221.py for an independent replay.
"""
from argparse import ArgumentParser
import ast
from collections import Counter, deque
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations, product
import json
from math import isfinite
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct
from unittest.mock import patch

from audit217 import Budget, Mute12, check_six, require, usage
from audit218 import clone, record_calls
from audit219 import Shock, settle
from audit220 import NoWorld, delivery
from bench217 import static_checks
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from mind220 import Individual220
from prev212 import Habitat212, SITES212
from stats220 import paired, resamples
from warning220 import WarningProbe

PLAN = "099751a57d3093c492c9dc1d12666a2b3d5b8557273f7b1bee04def18a50d663"
BASE = "0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975"
LOCAL = "4a5a37b02a5a709096d26d7315d57b0050d769fa90cf09e65e3a6641329b0d3e"
PROTOCOL = ("audit_plan221.md", "audit221.py", "audit_check221.py", "test_audit221.py")
LOCK, DATA, REPORT = "audit_protocol221.json", "audit221.jsonl.gz", "audit221.json"
SEEDS = range(32190000, 32190096)
PILOT = range(32199000, 32199100)
COINS, DRAW, REPS = 32199800, 32199802, 100_000
CASES = ("pair", "cycle", "split", "relay")
ARMS = ("adaptive221", "adaptive220", "local", "mute12")
ROUTES = ("normal", "familiar", "direct")
COST = dict(D=.005, S=.010, C=.005, L=25., Y=12.)
TARGET = dict(U=0., N=.010, T=0.)
INTERACTIONS = ("cycle_pair", "split_pool", "relay_pool")
WARM, SPAN, BLOCKS, END = 192, 96, 20, 128
WAIT, LEAD, OPEN, AFTER = 18, 12, 32, 34
T = WARM + SPAN*BLOCKS + END
SITE = {s: i for i, s in enumerate(SITES212)}
CLEAR = Shock()
PACK = Struct("<IBb7d")
RULE = Struct("<20BIB")


def protocol():
    """The candidate and the new evidence are intentionally absent here."""
    require(digest(HERE/"audit_plan221.md") == PLAN and digest(HERE/"frozen220.json") == BASE
            and digest(HERE/"warning220.py") == LOCAL, "changed plan or 220 baseline")
    base = json.loads((HERE/"frozen220.json").read_bytes())["files"]
    require(all(digest(HERE/f) == v for f, v in base.items()), "changed 220 inputs")
    return dict(inputs={s: digest(HERE/s) for s in PROTOCOL}, base=BASE, local=LOCAL)


def metadata():
    from mind221 import Individual221
    require(Individual221.__module__ == "mind221", "unexpected candidate")
    freeze = json.loads((HERE/LOCK).read_bytes())
    require(protocol() == freeze, "independent study protocol drift")
    # Include statically reachable local 221 source and resource names.
    # The inherited 220 closure has a separate frozen manifest. Unrelated
    # sibling imports in a caller must not affect the audit stamp.
    base = json.loads((HERE/"frozen220.json").read_bytes())["files"]
    todo, files = ["mind221.py"], set()
    while todo:
        name = todo.pop()
        if name in files or name in base:
            continue
        files.add(name)
        if not name.endswith(".py"):
            continue
        items = []
        for node in ast.walk(ast.parse((HERE/name).read_text(encoding="utf8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                items.append(node.module+".py")
            elif isinstance(node, ast.Import):
                items.extend(mod.name+".py" for mod in node.names)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value.endswith(".json"):
                    items.append(node.value)
        todo.extend(k for k in items if Path(k).name == k and (HERE/k).is_file())
    return dict(frozen=digest(HERE/LOCK), files={f: digest(HERE/f) for f in sorted(files)},
                seeds=list(SEEDS), coins=COINS, draw=DRAW, reps=REPS, arms=list(ARMS),
                cases=list(CASES), steps=T, episodes=BLOCKS)


def allocation(seed):
    if seed in SEEDS:
        stream, base = COINS, SEEDS.start
    else:
        require(seed in PILOT, "out-of-range seed")
        stream, base = COINS+1, PILOT.start
    rng = Random(stream)
    for _ in range(seed-base+1):
        coin = rng.getrandbits(64)
    return coin


def policy(arm, stream):
    if arm == "mute12":
        return Mute12(714)
    if arm == "local":
        return WarningProbe("local", stream)
    if arm == "adaptive220":
        return Individual220(714, mode=arm, stream=stream)
    require(arm == "adaptive221", "unknown arm")
    from mind221 import Individual221
    return Individual221(714, mode=arm, stream=stream)


def exact():
    """Two experiments with identical first-station marginals and opposite advice."""
    choices = list(combinations(range(4), 2))
    pool = [((1,)*4, (0,)*4), ((0,)*4, (1,)*4)]
    split = [(tuple(int(k in a) for k in range(4)), tuple(int(k in b) for k in range(4)))
             for a, b in product(choices, repeat=2)]
    result = {}
    for label, rows in (("pool", pool), ("split", split)):
        post = [(v, x) for v, x in rows if v[0] == 1]
        result[label] = dict(tables=len(rows), first_U=len(post), same_U=sum(v[1] for v, _ in post),
                             other_U=sum(x[0] for _, x in post))
    return result


@dataclass(slots=True)
class Phase:
    roles: tuple
    closed: Shock
    lead: dict
    hidden: Shock
    pair: dict
    cycle: dict
    split: dict
    relay: int

    def halves(self, name):
        if name == "relay":
            return (self.cycle, self.pair) if self.relay else (self.pair, self.cycle)
        require(name in CASES, "unknown case")
        return (getattr(self, name),)*2


def phases(seed, initial):
    order = Random(f"audit221/order/{seed}")
    perm = list(range(5))
    order.shuffle(perm)
    seq = [tuple(perm[(i+stride*h) % 5] for h in range(4))
           for i in range(5) for stride in range(1, 5)]
    order.shuffle(seq)
    relay = [0]*10 + [1]*10
    Random(f"audit221/relay/{seed}").shuffle(relay)
    split = Random(f"audit221/split/{seed}")
    groups = {j: [s for s in SITES212 if initial[s][0] == j] for j in range(5)}
    require(all(len(x) == 4 for x in groups.values()), "unbalanced initial service")

    def changed(mapping):
        return {s: (mapping.get(j, j), k) for s, (j, k) in initial.items()}

    for roles, bit in zip(seq, relay, strict=True):
        u, v, w, x = roles
        closed = Shock(frozenset(groups[u] + groups[w]), u)
        lead = changed({u: v, w: x})
        hidden = Shock(frozenset(groups[v] + groups[x]))
        pair = changed({u: v, v: u, w: x, x: w})
        cycle = changed({u: v, v: w, w: x, x: u})
        mixed = lead.copy()
        for j in (v, x):
            gets_u = split.sample(groups[j], 2)
            for s in groups[j]:
                mixed[s] = (u if s in gets_u else w, initial[s][1])
        for law in (pair, cycle, mixed):
            require(sum(law[s][0] != initial[s][0] for s in initial) == 16
                    and all(law[s][1] == initial[s][1] for s in initial)
                    and set(Counter(a for a, _ in law.values()).values()) == {4},
                    "assignment or exposure mismatch")
        yield Phase(roles, closed, lead, hidden, pair, cycle, mixed, bit)


def fingerprint(law, shock):
    return RULE.pack(*(law[s][0] for s in SITES212), sum(1 << SITE[s] for s in shock.blocked),
                     5 if shock.pressure is None else shock.pressure)


@dataclass(frozen=True, slots=True)
class Frame:
    code: int
    site: int
    need: int
    gaps: tuple
    benefit: float
    fee: float


class Witness:
    """Observe only factual outcomes and accounting. Never feed this state to the policy."""
    def __init__(self):
        self.bill = Budget()
        self.launches = deque(maxlen=32)
        self.last_launch = -6
        self.pending = None
        self.known = {}

    def facts(self, a):
        return len(a.wm.service) == len(self.known) and all(
            (row[0], row[2]) == self.known.get(site) for site, row in a.wm.service.items())

    def advance(self, a, world, shock, calls, paired_action):
        o, d, n = world.public, world.gaps, world.t+1
        reads, prior, closed = a.queries215, a.provisional, a.reg.closed
        calls.clear()
        cmd = NoWorld.call(a.decide, o, d)
        static_checks(a, a.last, cmd, o, prior)
        check_six(a, o, cmd, n, calls, self.bill.counts)
        require(a.t == n-1 and self.facts(a), "nonfactual planning memory", n)
        cost = self.bill.track(a, o, cmd, n)
        read = a.queries215-reads
        launch = bool(getattr(a, "_view", {}).get("started", False))
        if launch:
            require(n-self.last_launch >= 6 and cmd in (1, 2, 3), "impossible cross-check", n)
            self.last_launch = n
        self.launches.append(int(launch))
        counts = self.bill.counts
        counts["peak_checks"] = max(counts["peak_checks"], sum(self.launches))
        require(counts["peak_checks"] <= 4, "excessive cross-checks", n)
        counts["checks"] += launch
        trial = a.last["kind"] == "trial"
        require(trial == bool(self.pending) and
                (not trial or (cmd in (4, 5) and self.pending == (o.site, 9-cmd))),
                "second press obligation", n)
        route = ROUTES.index(a.last["route"])
        code = (cmd + (cost << 3) + (read << 12) + (int(launch) << 13)
                + (a.last["calls"] << 14) + (route << 15) + (len(a.refs) << 17))
        before = (o, d, code, tuple(a.refs), tuple(a.focal)) if paired_action else None
        receipt = settle(world, cmd, cost, shock)[0]
        served = delivery(receipt.intake)
        hit = served >= 0
        self.pending = (o.site, cmd) if cmd in (4, 5) and not hit and not trial else None
        if hit:
            self.known[o.site] = (served, n-1)
        NoWorld.call(a.receive, receipt)
        require(a.t == world.t == n and usage(a) == self.bill.last
                and a.reg.closed == closed+int(hit or trial) and self.facts(a),
                "feedback, cost, closure or facts disagree", n)
        counts["hits"] += hit
        counts["double"] += int(trial and not hit)
        item = Frame(code, SITE[o.site], served, receipt.gaps,
                     sum(receipt.intake), receipt.expense[0])
        return item, (before, receipt) if paired_action else None


def play(state, law, shock, n, calls, *, matched=False):
    person, world, witness = state
    world.law = law
    frames, stream = [], []
    for _ in range(n):
        item, evidence = witness.advance(person, world, shock, calls, matched)
        frames.append(item)
        if matched:
            stream.append(evidence)
    return frames, stream


def distinguish(left, right, u, w):
    """Number of identical completed ticks before distinction. Include the divergent action."""
    require(len(left) == len(right) in (16, 32), "bad matched history")
    for j, ((p, r), (q, s)) in enumerate(zip(left, right, strict=True)):
        require(p == q, "different choice on identical observable history", j)
        if r != s:
            require(r.serial == s.serial and r.site == s.site and r.action == s.action
                    and r.action in (4, 5) and r.expense == s.expense and r.after == s.after
                    and {delivery(r.intake), delivery(s.intake)} == {u, w},
                    "unexpected distinguishing observation", j)
            return j
    return len(left)


def branches(state, phase, calls):
    """Reference and two independent copies, never replayed into the active subject."""
    u, _, w, _ = phase.roles
    cycle = clone(*state)
    pair1, p1 = play(state, phase.pair, CLEAR, 16, calls, matched=True)
    cyc1, c1 = play(cycle, phase.cycle, CLEAR, 16, calls, matched=True)
    reverse = clone(*(cycle if phase.relay else state))
    pair2, p2 = play(state, phase.pair, CLEAR, 16, calls, matched=True)
    cyc2, c2 = play(cycle, phase.cycle, CLEAR, 16, calls, matched=True)
    alt, r2 = play(reverse, phase.halves("relay")[1], CLEAR, 16, calls, matched=True)
    j = distinguish(p1+p2, c1+c2, u, w)
    k = distinguish(c2 if phase.relay else p2, r2, u, w)
    return pair1+pair2, cyc1+cyc2, alt, (j, k)


def physical_hash(items):
    m = sha256()
    for f in items:
        m.update(PACK.pack(f.code, f.site, f.need, *f.gaps, f.benefit, f.fee))
    return m.hexdigest()


def window(frames, u):
    return dict(U=fmean(f.gaps[u] for f in frames),
                N=fmean(f.gaps[k] for f in frames for k in range(5) if k != u),
                T=next((i for i, f in enumerate(frames) if f.need == u), len(frames)))


def shortest(edges, origin, targets):
    queue = deque([(origin, 0)])
    seen = {origin}
    while queue:
        node, depth = queue.popleft()
        if node in targets:
            return depth
        for nxt in edges[node]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, depth+1))
    raise AssertionError("no path between stations")


def bound(frames, roles, original, edges, j, p, c):
    _, v, _, x = roles
    lost = (p["T"]+c["T"])/2.
    if j == OPEN:
        require(lost == OPEN, "U reached without a distinguishing receipt")
        return dict(site=-1, original=-1, distance=-1, extra=0., excess=0.)
    site = frames[j].site
    origin = original[site]
    require(origin in (v, x), "wrong site in the fork")
    needed = x if origin == v else v
    d = shortest(edges, site, {s for s, v0 in enumerate(original) if v0 == needed})
    extra = min(OPEN-j, d+1)/2.
    require(j == min(p["T"], c["T"]) and d > 0 and lost >= j+extra,
            "impossible response time", j, extra, lost)
    return dict(site=site, original=origin, distance=d, extra=extra, excess=lost-j-extra)


def episodes(series, facts, alts, first, edges, original):
    previous = {}
    out, pos = [], 0
    for b, phase in enumerate(series):
        u, v, w, x = phase.roles
        n = WARM + b*SPAN + WAIT + LEAD
        groups = [set(), set()]
        while pos < n:
            f = facts[pos]
            if f.need >= 0:
                old = previous.get(f.site)
                if pos >= n-LEAD and old == original[f.site]:
                    if (old, f.need) == (u, v):
                        groups[0].add(f.site)
                    if (old, f.need) == (w, x):
                        groups[1].add(f.site)
                previous[f.site] = f.need
            pos += 1
        main = facts[n:n+OPEN]
        m = window(main, u)
        item = dict(quad=list(phase.roles), reverse=phase.relay, at=n+1, result=m,
                    pressured_max=facts[n-1].gaps[u] == max(facts[n-1].gaps),
                    evidence=[sorted(q) for q in groups])
        if alts:
            alt, reversed_half = alts[b]
            a = window(alt, u)
            same = window((alt if phase.relay else main)[16:], u)
            comp = window(reversed_half, u)
            j, k = first[b]
            item["probe"] = dict(cycle=a, same=same, switch=comp, j=j, k=k,
                                  **bound(main, phase.roles, original, edges, j, m, a))
        out.append(item)
    return out


def scores(frames, records):
    runs = [0]*5
    heavy = [0]*5
    danger = capped = stretch = longest = peak = 0
    for f in frames:
        high = max(f.gaps) >= .75
        danger += high
        capped += max(f.gaps) == 1.
        stretch = stretch+1 if high else 0
        longest = max(stretch, longest)
        for j, gap in enumerate(f.gaps):
            heavy[j] += gap >= .75
            runs[j] = runs[j]+1 if gap >= .75 else 0
            peak = max(peak, runs[j])
    return dict(D=fmean(sum(f.gaps)/5. for f in frames), S=danger/len(frames),
                C=capped/len(frames), L=longest, Y=peak,
                **{k: fmean(r["result"][k] for r in records) for k in TARGET}), heavy


def trial(seed, arm, case):
    require(arm in ARMS and case in CASES, "bad strategy or case")
    stream = allocation(seed)
    person = policy(arm, stream)
    world = Habitat212(seed, "pristine")
    witness = Witness()
    state = person, world, witness
    original = world.law.copy()
    series = list(phases(seed, original))
    roles = [original[s][0] for s in SITES212]
    roads = tuple(tuple(SITE[s] for s in world.edges[o]) for o in SITES212)
    facts, alts, first = [], [], []
    calendar = sha256()
    with patch.object(Habitat212, "__getattribute__", NoWorld.read), record_calls() as calls:
        NoWorld.test(world)

        def segment(length, law, shock=CLEAR):
            calendar.update(fingerprint(law, shock)*length)
            facts.extend(play(state, law, shock, length, calls)[0])

        segment(WARM, original)
        for phase in series:
            segment(WAIT, original, phase.closed)
            segment(LEAD, phase.lead, phase.hidden)
            if case == "pair":
                primary, cycle, relay, seen = branches(state, phase, calls)
                calendar.update(fingerprint(phase.pair, CLEAR)*OPEN)
                facts.extend(primary)
                alts.append((cycle, relay))
                first.append(seen)
            else:
                for law in phase.halves(case):
                    segment(16, law)
            segment(AFTER, original)
        segment(END, original)
    require(len(facts) == T == world.t == person.t, "bad horizon")
    notes = episodes(series, facts, alts, first, roads, roles)
    measures, severe = scores(facts, notes)
    other = [f for z in alts for side in z for f in side]
    return dict(seed=seed, arm=arm, case=case, stream=stream,
                actions=[x.code for x in facts], branches=[x.code for x in other],
                calendar=calendar.hexdigest(), ledger=physical_hash(facts+other),
                windows=notes, metrics=measures, severe=severe, bill=dict(witness.bill.counts))


def panel(seed, arms=ARMS):
    return [trial(seed, arm, case) for arm in arms for case in CASES]


def validate_group(rows, seed, arms=ARMS):
    order = [(seed, arm, case) for arm in arms for case in CASES]
    require([(r["seed"], r["arm"], r["case"]) for r in rows] == order, "unmatched panel")
    idx = {(r["arm"], r["case"]): r for r in rows}
    stream = allocation(seed)
    for name in CASES:
        require(len({r["calendar"] for r in rows if r["case"] == name}) == 1,
                "different interventions on matched subjects", seed)
    n = WARM+WAIT+LEAD
    for arm in arms:
        pair, cyc, _, relay = (idx[arm, c] for c in CASES)
        require(all(idx[arm, c]["actions"][:n] == pair["actions"][:n] for c in CASES),
                "pre-release leakage", seed, arm)
        require(cyc["actions"][n:n+OPEN] == pair["branches"][:OPEN],
                "first cycle copy differs", seed, arm)
        each = cyc if pair["windows"][0]["reverse"] else pair
        require(relay["actions"][n:n+16] == each["actions"][n:n+16]
                and relay["actions"][n+16:n+32] == pair["branches"][32:48],
                "first relay copy differs", seed, arm)
    for r in rows:
        m, c = r["metrics"], r["bill"]
        require(set(m) == set(COST) | set(TARGET) and all(isfinite(q) for q in m.values())
                and all(0 <= m[k] <= 1 for k in ("S", "D", "C", "U", "N"))
                and 0 <= m["Y"] <= m["L"] <= round(T*m["S"]) and m["C"] <= m["S"]
                and 0 <= m["T"] <= OPEN and r["stream"] == stream, "bad metric", seed)
        require(len(r["actions"]) == T and len(r["windows"]) == BLOCKS
                and len(r["branches"]) == (BLOCKS*48 if r["case"] == "pair" else 0),
                "missing actions")
        require(c["peak_reads"] <= 10 and c["peak_paid"] <= 2 and c["peak_checks"] <= 4
                and (r["arm"] != "mute12" or c["reads"] == c["checks"] == 0)
                and sum(c.get(t, 0) for t in ROUTES) == T, "bad grants", seed)
        require(all(m[k] == fmean(w["result"][k] for w in r["windows"]) for k in TARGET),
                "incorrect recovery metric")
        for b, w in enumerate(r["windows"]):
            require((r["case"] == "pair") == ("probe" in w) and
                    w["at"] == n+b*SPAN+1 and w["reverse"] in (0, 1)
                    and len(set(w["quad"])) == 4, "bad opening")
    return idx


def all_panels(rows):
    m = len(ARMS)*len(CASES)
    require(len(rows) == len(SEEDS)*m, "incomplete trial")
    return [validate_group(rows[i*m:(i+1)*m], s, ARMS) for i, s in enumerate(SEEDS)]


def descriptions(index):
    output = {}
    for case in CASES:
        output[case] = {}
        for arm in ARMS:
            block = [z[arm, case] for z in index]
            episodes = [x for row in block for x in row["windows"]]
            sums = {k: sum(row["bill"].get(k, 0) for row in block)
                    for k in ("tokens", "reads", "paid", "checks", "hits", *ROUTES)}
            output[case][arm] = dict(
                **{k: fmean(r["metrics"][k] for r in block) for k in (*COST, *TARGET)},
                severe=[sum(r["severe"][j] for r in block)/(T*len(block)) for j in range(5)],
                pressured_max=sum(x["pressured_max"] for x in episodes),
                no_U=sum(x["result"]["T"] == OPEN for x in episodes), bill=sums)
    return output


def probes(index, arm):
    first, surplus, unavoidable = [], [], []
    tied = paired_v = multi = multi_v = 0
    diff = dict(cycle_U=[], cycle_T=[], switch_U=[], switch_T=[])
    counts = Counter()
    witness = {"loss": None, "gain": None}
    for panel in index:
        row = panel[arm, "pair"]
        partial = {k: [] for k in diff}
        for b, w in enumerate(row["windows"], 1):
            p, h = w["result"], w["probe"]
            repeated = max(map(len, w["evidence"])) >= 2
            led_by_v = h["original"] == w["quad"][1]
            first.append(h["j"])
            unavoidable.append(h["extra"])
            surplus.append(h["excess"])
            paired_v += led_by_v
            multi += repeated
            multi_v += repeated and led_by_v
            tied += h["j"] == OPEN
            for k in ("U", "T"):
                partial["cycle_"+k].append(h["cycle"][k]-p[k])
                partial["switch_"+k].append(h["switch"][k]-h["same"][k])
            if repeated:
                du = partial["cycle_U"][-1]
                dt = partial["cycle_T"][-1]
                tag = ("loss" if du > .05 and dt >= 4 else
                       "gain" if du < -.05 and dt <= -4 else None)
                if tag:
                    counts[tag] += 1
                    if witness[tag] is None:
                        witness[tag] = dict(seed=row["seed"], block=b, positions=w["quad"],
                                            sites=w["evidence"], open=w["at"], j=h["j"],
                                            destination=h["site"], pair=p, cycle=h["cycle"])
        for name in diff:
            diff[name].append(fmean(partial[name]))
    return diff, dict(total=len(first), never=tied, v_first=paired_v,
                     two=multi, two_then_v=multi_v, loss=counts["loss"], gain=counts["gain"],
                     first=witness, initial=fmean(first), shortest_extra=fmean(unavoidable),
                     excess=fmean(surplus), wait=fmean(first)+fmean(unavoidable)+fmean(surplus))


def delta(panel, case, other, key):
    own = panel[ARMS[0], case]["metrics"][key]
    base = panel[other, case]["metrics"][key]
    den = T if key in ("S", "C") else BLOCKS if key == "T" else 1
    if den > 1:
        return (round(den*own)-round(den*base))/den
    return own-base


def contrasts(index):
    for k, specs, family in (("risk", COST, 60), ("window", TARGET, 36)):
        for case, other, name in product(CASES, ARMS[1:], specs):
            values = [delta(panel, case, other, name) for panel in index]
            yield k, f"{case}:{other}:{name}", family, specs[name], values
    for other, name in product(ARMS[1:], ("S", "T")):
        obs = {}
        for case in CASES:
            obs[case] = [delta(panel, case, other, name) for panel in index]
        den = BLOCKS if name == "T" else T
        for i, label in enumerate(INTERACTIONS, 1):
            values = []
            for a, b, c, d in zip(*obs.values(), strict=True):
                a, b, c, d = (round(t*den) for t in (a, b, c, d))
                values.append((b-a)/den if i == 1 else
                              (2*(c if i == 2 else d)-a-b)/(2*den))
            yield "sensitivity", f"{label}:{other}:{name}", 18, 0., values
    for arm in ARMS:
        for label, values in probes(index, arm)[0].items():
            yield "probes", f"{arm}:{label}", 16, 0., values


def aggregate(rows):
    index = all_panels(rows)
    draws = resamples(len(SEEDS), DRAW, REPS)
    tables = {k: {} for k in ("risk", "window", "sensitivity", "probes")}
    for k, label, family, margin, values in contrasts(index):
        item = paired(values, draws, family, margin, strict=margin == 0.)
        if k in ("sensitivity", "probes"):
            for field in ("passed", "strict", "margin"):
                item.pop(field)
        tables[k][label] = item
    require([len(v) for v in tables.values()] == [60, 36, 18, 16], "incomplete contrasts")
    pass_counts = {}
    for group in ("risk", "window"):
        pass_counts[group] = {}
        for c, m in product(CASES, ARMS[1:]):
            prefix = c+":"+m+":"
            pass_counts[group][c+":"+m] = sum(z["passed"] for k, z in tables[group].items()
                                                if k.startswith(prefix))
    peaks = {k: max(r["bill"][k] for r in rows) for k in ("peak_checks", "peak_reads", "peak_paid")}
    return dict(tables=tables, passed=sum(pass_counts["risk"].values()), gates=pass_counts,
                physical=sum(len(r["actions"]) for r in rows),
                additional=sum(len(r["branches"]) for r in rows),
                exact=exact(), peaks=peaks, means=descriptions(index),
                twin={a: probes(index, a)[1] for a in ARMS})


def collect(cache, stamp):
    """Checkpoint by whole seeds. Reuse only when the complete frozen stamp agrees."""
    stamp_id = sha256(jsonline(stamp).encode()).hexdigest()
    rows = []
    for n, seed in enumerate(SEEDS, 1):
        segment = cache/stamp_id/f"{seed}.jsonl.gz" if cache is not None else None
        if segment is not None and segment.exists():
            saved, *group = load_rows(segment)
            require(saved["signature"] == stamp_id
                    and saved["raw"] == sha256(jsonline(group).encode()).hexdigest(),
                    "invalid partial results")
        else:
            group = panel(seed)
            validate_group(group, seed)
            if segment is not None:
                m = dict(signature=stamp_id, raw=sha256(jsonline(group).encode()).hexdigest())
                save_rows(segment, [m, *group])
        validate_group(group, seed)
        rows.extend(group)
        if n % 4 == 0 or n == 1:
            print("audit221", n, "/", len(SEEDS), flush=True)
    return rows


def execute(directory, mode, cache=None):
    info = metadata()
    data, doc = directory/DATA, directory/REPORT
    if mode == "run":
        require(not data.exists() and not doc.exists(), "select new --out or verify the archived study")
        rows = collect(cache, info)
        results = aggregate(rows)
        require(metadata() == info, "controller drift during execution")
        save_rows(data, rows)
        save_json(doc, dict(meta=info, sha256=digest(data), results=results))
        return results
    saved = json.loads(doc.read_bytes())
    require(saved["sha256"] == digest(data) and saved["meta"] == info, "archive or source mismatch")
    results = saved["results"]
    if mode == "quick":
        require(results["physical"] == T*len(SEEDS)*len(ARMS)*len(CASES)
                and results["additional"] == 48*BLOCKS*len(SEEDS)*len(ARMS)
                and [len(results["tables"][k]) for k in ("risk", "window", "sensitivity", "probes")]
                == [60, 36, 18, 16] and results["exact"] == exact(), "report shape")
    else:
        rows = list(load_rows(data))
        all_panels(rows)
        if mode == "sample":
            require(rows[:16] == panel(SEEDS.start), "first-seed mismatch")
        elif mode == "check":
            require(rows == collect(None, info) and aggregate(rows) == results,
                    "new trajectory or estimate differs")
        elif mode == "intervals":
            require(aggregate(rows) == results, "statistics mismatch")
        else:
            raise ValueError("unknown check")
    require(info == metadata(), "source drift")
    return results


def main():
    p = ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group(required=True)
    for tag, note in (("run", "run the frozen study using an unused output directory"),
                      ("quick", "check source identities and the archive digest"),
                      ("sample", "repeat every first-seed condition and branch"),
                      ("intervals", "recompute statistics from the raw panel"),
                      ("check", "regenerate every action and statistic")):
        modes.add_argument("--"+tag, dest="mode", action="store_const", const=tag, help=note)
    p.add_argument("--out", type=Path, default=HERE)
    p.add_argument("--cache", type=Path, help="optional resumable per-seed cache for --run")
    args = p.parse_args()
    require(args.mode == "run" or args.cache is None, "cache only for generation")
    report = execute(args.out, args.mode, args.cache)
    print("audit221", report["physical"], "+", report["additional"], "steps",
          report["passed"], "/ 60 risk checks")


if __name__ == "__main__":
    main()

