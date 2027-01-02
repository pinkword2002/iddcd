"""Natural-path audit of prospective destination, arrival and service reports.

See arrival239_plan.md. Only pilot uses the two development rows. For all other
actions, put this script and its plan beside bench239.py. No controller changes.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import groupby, islice
from math import isfinite
from pathlib import Path
from unittest.mock import patch
import fcntl
import json
import sys

DIR = Path(__file__).resolve().parent
ROOT = DIR.parent.parent if DIR.parent.name == ".runtime" else DIR
sys.path.insert(0, str(ROOT))
import bench239 as b
import fork239 as f
from check218 import physical
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from horizon224 import pack, unpack
from lab225 import bind, require, SITE, bitmask

NAME = "arrival239"
ROWS = HERE / (NAME + "_worlds.jsonl.gz")
RESULT = HERE / (NAME + ".json")
WORK = HERE / ".runtime" / "arrival239_jobs"
GROUPS = ("main", "long")
HORIZON = 12
FIELDS = ("step", "choice", "key", "forecasts", "site", "role", "current",
          "supply", "eta", "cmd", "lo", "hi")
SCHEMA = ("step", "eta", "site", "role", "current", "supply", "physical_flags",
          "at_site", "got_role", "different_destination", "no_destination")


def deck():
    cases = [s for s in b.specs() if s[-1] in GROUPS]
    require(len(cases) == 1008 and cases == list(islice(b.specs(), 1008)) and
            Counter(s[-1] for s in cases) == {"main": 896, "long": 112} and
            len({s[0] for s in cases}) == 336, "unexpected paired design")
    return cases


def check(write=False):
    require(HERE == DIR, "place script and plan beside bench239.py before sealing")
    files = ("arrival239.py", "arrival239_plan.md")
    design = dict(paired=b.check(), fork=f.check(), groups=list(GROUPS),
                  horizon=HORIZON, fields=list(FIELDS), event=list(SCHEMA),
                  deck=f.fingerprint(deck()), files={p: digest(HERE / p) for p in files})
    return bind(NAME, design, write)


def forecast(a):
    """Serialize the selected forecast while its action is still pending."""
    q = a._report239
    t = a.t + 1
    plan = q["plans"][q["choice"]]
    start, key, estimates, _ = a.cal229.jobs[-1]
    require(start == t-1 == a.cal229.started and key == plan["key"] and
            estimates == plan["forecasts"] and q["step"] == t, "registration drift", t)
    return [t, b.CHOICE.index(q["choice"]), list(key), list(estimates),
            SITE[plan["site"]], plan["role"], plan["current"], plan["supply"],
            plan["eta"], plan["cmd"], plan["lo"], plan["hi"]]


def natural(spec, lead):
    """Fresh birth and one read-only observation between decide and receive."""
    seed, scene, stream, n, group = spec
    a = b.new(b.FULL, stream)
    factory = b.prior.prev.long_world if group == "long" else b.prior.prev.world
    w, parts = factory(seed, scene, n)
    expected = unpack(lead["prefix"], b.CUT) + unpack(lead["actions"], n-b.CUT)
    goals, sites, labels, actions = [], [], [], []
    meta = bytearray()
    original = a.decide

    def capture(obs, gaps):
        cmd = original(obs, gaps)
        require(len(goals) == a.t and a.pending is not None and
                a.last["goal"] == a.destination and a.pending[2] == cmd, "observation phase")
        goals.append(None if a.destination is None else SITE[a.destination])
        sites.append(SITE[obs.site])
        if a._report239.get("scheduled"):
            labels.append(forecast(a))
        return cmd

    line = (part for part in parts for _ in range(part.count))
    with f.monitored() as tools, patch.object(a, "decide", capture):
        for t, (part, wanted) in enumerate(zip(line, expected, strict=True), 1):
            mark = f.tick(a, w, part, tools)
            require(mark == wanted and len(goals) == t, "natural action drift", seed, scene, t)
            actions.append(mark)
            if t == b.CUT:
                b.prior.prev.allclear(a)
            if t > b.CUT:
                q = a._report239
                require(not q["forced"], "forced natural action")
                flag = (b.CHOICE.index(q["choice"]) | (int(q["scheduled"]) << 2) |
                        (int(bool(q.get("comparisons"))) << 3) |
                        (int(q.get("verified_command", False)) << 4))
                meta.extend(b.CODE.pack(bitmask(q["rule"]), flag, q.get("scope", 255),
                                        b.REASONS.index(q["reason"])))
        b.prior.prev.allclear(a)
        require(sum(tools[1].get(k, 0) for k in ("normal", "familiar", "direct")) == n,
                "missing route checks")
    require(pack(actions[:b.CUT]) == lead["prefix"] and pack(actions[b.CUT:]) == lead["actions"]
            and bytes(meta) == b64decode(lead["meta"], validate=True), "natural ledger drift")
    require(len(labels) == len(lead["labels"]) == a.cal229.events, "registration count")
    for rebuilt, saved in zip(labels, lead["labels"], strict=True):
        if jsonline(rebuilt) != jsonline(saved):
            require(len(saved) == len(FIELDS), "label width")
            fields = [k for k, u, v in zip(FIELDS, rebuilt, saved, strict=True)
                      if jsonline(u) != jsonline(v)]
            raise ValueError(("forecast drift", seed, scene, rebuilt[0], fields))
    return sites, goals, actions, labels


def evidence(spec, lead):
    """Use the independent numeric calendar only after the actor has finished."""
    seed, scene, _, n, group = spec
    sites, goals, actions, labels = natural(spec, lead)
    calendar = f.long_calendar if group == "long" else f.calendar
    state, ticks, *_ = calendar(seed, scene, n)
    cool, receipts = [], []
    for i, ((code, flags, _), tick) in enumerate(zip(actions, ticks, strict=True)):
        require(state[0] == sites[i], "position drift", i)
        cool.append(state[2])
        state, _, high, got, _, _, intake, _ = physical(state, tick, i, code & 7, (code >> 3) & 511)
        require((flags >> 4) == high + 2 * got, "settlement drift", i)
        receipts.append(intake.index(max(intake)) if got else None)
    records = []
    for step, _, _, _, site, role, now, prob, eta, *_ in labels:
        begin = step - 1
        due = begin + eta - 1
        flags = int(role == ticks[begin][2][site])
        if due < n:
            flags |= int(role == ticks[due][2][site]) << 1
            flags |= int(site not in ticks[due][3] and cool[due][site] <= due) << 2
        visit = hit = other = unknown = 0
        for i in range(begin, min(n, begin + HORIZON)):
            bit = 1 << (i - begin)
            if sites[i] == site:
                visit |= bit
                if role is not None and receipts[i] == role:
                    hit |= bit
            if goals[i] is None:
                unknown |= bit
            elif goals[i] != site:
                other |= bit
        records.append([step, eta, site, role, now, prob, flags, visit, hit, other, unknown])
    return dict(scene=scene, steps=n, natural=f.fingerprint(lead),
                labels=f.fingerprint(labels), goals=f.fingerprint(goals), events=records)


def change(eta, other, unknown):
    """Only an explicit change after confirming the initial station counts."""
    if unknown & 1:
        return "initial_unknown"
    if other & 1:
        return "initial_other"
    if eta == 1:
        return "no_followup"
    span = (1 << eta) - 2
    if other & span:
        return "changed"
    return "unknown" if unknown & span else "same"


def first(bits, eta):
    if not bits:
        return "never", None
    lag = (bits & -bits).bit_length() - eta
    return ("early" if lag < 0 else "late" if lag > 0 else "on_time"), lag


def summarize_path(row):
    """Two denominators. ETA replicates fork239, follow-up needs all 12 steps."""
    n = row["steps"]
    tables = {k: Counter() for k in ("coverage", "arrivals", "replan", "full12",
              "replan12", "arrival_delay", "acquisition_delay")}
    coverage, sample, full = (tables[k] for k in ("coverage", "arrivals", "full12"))
    last = -100
    for t, h, s, k, now, prob, flags, visit, hit, other, unknown in row["events"]:
        span = min(n - t + 1, HORIZON)
        require(b.CUT < t <= n and t-last >= 6 and 1 <= h <= HORIZON and
                0 <= s < 20 and 0 <= flags <= 7 and
                all(type(x) is int and 0 <= x < 1 << span for x in (visit, hit, other, unknown))
                and not (hit & ~visit or other & unknown), "invalid compact observation", t)
        last = t
        coverage["registered"] += 1
        if k is None:
            require(now is None and prob is None and not hit, "undefined role scored")
            sample["unspecified"] += 1
            coverage["unspecified"] += 1
            continue
        require(type(k) is int and 0 <= k < 5 and
                all(isfinite(x) and 0 <= x <= 1 for x in (now, prob)), "invalid probabilities")
        coverage["specified"] += 1
        if span < HORIZON:
            coverage["censored12"] += 1
        if h > span:
            require(flags < 2, "unobserved ETA")
            sample["right_censored"] += 1
            coverage["censored_before_eta"] += 1
            continue
        coverage["observed_eta"] += 1
        role, later, ready = (bool(flags & b0) for b0 in (1, 2, 4))
        feasible = later and ready
        arrived, got = (bool(bits & (1 << (h - 1))) for bits in (visit, hit))
        require(not got or (arrived and feasible), "inconsistent acquisition")
        for key, yes in (("matched", role), ("still", later), ("feasible", feasible),
                         ("arrived", arrived), ("acquired", got),
                         ("match_no_access", role and not feasible),
                         ("feasible_unobtained", feasible and not got),
                         ("hit_surprise", got and not role)):
            sample[key] += int(yes)
        sample["eligible"] += 1
        sample["role_error"] += (role-now)**2
        sample["delivery_error"] += (got-prob)**2
        sample["role_score"] += now
        sample["delivery_score"] += prob
        replan = change(h, other, unknown)
        tables["replan"][replan] += 1
        if span < HORIZON:
            coverage["censored_after_eta"] += 1
            continue
        coverage["observed12"] += 1
        tables["replan12"][replan] += 1
        full["arrived_at_eta"] += int(arrived)
        full["acquired_at_eta"] += int(got)
        full["arrived_without_acquisition"] += int(bool(visit) and not hit)
        full["never_arrived_and_changed"] += int(not visit and replan == "changed")
        full["missed_eta_and_changed"] += int(not got and replan == "changed")
        for name, bits in (("arrival", visit), ("acquisition", hit)):
            state, lag = first(bits, h)
            full[name + "_" + state] += 1
            if state == "late":
                tables[name + "_delay"][str(lag)] += 1
    require(coverage["registered"] == coverage["unspecified"] + coverage["specified"] and
            coverage["specified"] == coverage["observed12"] + coverage["censored12"] and
            coverage["censored12"] == coverage["censored_before_eta"] + coverage["censored_after_eta"]
            and sum(tables["replan"].values()) == sample["eligible"] == coverage["observed_eta"]
            and sum(tables["replan12"].values()) == coverage["observed12"], "coverage drift")
    for name in ("arrival", "acquisition"):
        require(sum(full[name + "_" + status] for status in ("early", "on_time", "late", "never"))
                == coverage["observed12"] and full[name + "_late"] ==
                sum(tables[name + "_delay"].values()), "timing drift")
    return tables


def parent_rows(source):
    """Only pass the natural candidate to a worker. Keep paired design order."""
    specs = deck()
    bundle = source == "bundle" or (source == "auto" and b.BUNDLE.is_file())
    require(not bundle or b.BUNDLE.is_file(), "missing paired archive")
    rows = b.reports(b.check(), None if bundle else specs)
    for spec, (actual, raw) in zip(specs, islice(rows, len(specs)), strict=True):
        require(spec == actual, "out-of-order paired path")
        yield spec, f.pick(spec, raw)


def job(spec, lead, seal, fresh):
    if fresh:
        return evidence(spec, lead)
    path = WORK / seal / (str(spec[0]) + "_" + spec[1] + ".jsonl.gz")
    with path.with_suffix(".guard").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        if not path.exists():
            out = evidence(spec, lead)
            summarize_path(out)
            save_rows(path, [dict(seal=seal, spec=spec, path=out)])
        item, = load_rows(path)
        require(item["spec"] == list(spec) and item["seal"] == seal and
                item["path"]["natural"] == f.fingerprint(lead), "wrong cached parent", spec)
        return item["path"]


def ordered(seal, workers, source, fresh):
    if not fresh:
        (WORK / seal).mkdir(parents=True, exist_ok=True)
    cases = parent_rows(source)
    if workers == 1:
        for spec, lead in cases:
            yield job(spec, lead, seal, fresh)
        return
    with ProcessPoolExecutor(workers) as pool:
        pending = deque()
        for spec, lead in cases:
            pending.append(pool.submit(job, spec, lead, seal, fresh))
            if len(pending) >= workers * 2:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()


def worlds(seal, paths):
    pairs = zip(deck(), paths, strict=True)
    for i, (seed, rows) in enumerate(groupby(pairs, key=lambda x: x[0][0]), 1):
        cases = list(rows)
        group = cases[0][0][-1]
        for spec, path in cases:
            require((path["scene"], path["steps"]) == (spec[1], spec[3]), "case mismatch")
        yield dict(group=group, seed=seed, seal=seal, paths=[row for _, row in cases])
        if i == 1 or i % 16 == 0:
            print("natural worlds", i, flush=True)


def stored(seal):
    grouped = groupby(deck(), key=lambda s: s[0])
    for (seed, cases), row in zip(grouped, load_rows(ROWS), strict=True):
        require(seed == row["seed"] and seal == row["seal"], "world identity drift", seed)
        for spec, path in zip(cases, row["paths"], strict=True):
            require((row["group"], path["scene"], path["steps"]) ==
                    (spec[-1], spec[1], spec[3]) and all(
                       len(bytes.fromhex(path[k])) == 32 for k in ("natural", "labels", "goals")),
                    "wrong compact path", spec)
            yield spec, path


def zeros(tables):
    keys = {
        "coverage": ("registered", "specified", "unspecified", "observed_eta", "observed12",
                     "censored12", "censored_before_eta", "censored_after_eta"),
        "full12": ("arrived_at_eta", "acquired_at_eta", "arrived_without_acquisition",
                   "never_arrived_and_changed", "missed_eta_and_changed",
                   *(name + "_" + state for name in ("arrival", "acquisition")
                     for state in ("early", "on_time", "late", "never"))),
    }
    keys["replan"] = keys["replan12"] = ("changed", "same", "unknown", "initial_unknown",
                                        "initial_other", "no_followup")
    for table, names in keys.items():
        for name in names:
            tables[table].setdefault(name, 0)


def aggregate(paths):
    result = {}
    sources = sha256()
    for group, items in groupby(paths, key=lambda x: x[0][-1]):
        require(group not in result, "out of order")
        totals = {}
        num = steps = 0
        seeds = set()
        for spec, path in items:
            seeds.add(spec[0])
            num += 1
            steps += path["steps"]
            sources.update(jsonline([spec, path["natural"]]).encode() + b"\n")
            for name, counts in summarize_path(path).items():
                totals.setdefault(name, Counter()).update(counts)
        zeros(totals)
        eta = totals["arrivals"]
        brier = {k: eta[k + "_error"] / eta["eligible"] if eta["eligible"] else None
                 for k in ("role", "delivery")}
        result[group] = dict(worlds=len(seeds), paths=num, steps=steps, brier=brier, **totals)
    return dict(natural=sources.hexdigest(), groups=result)


def verify(seal, write=False):
    reduced = aggregate(stored(seal))
    value = dict(seal=seal, worlds=digest(ROWS), horizon=HORIZON, **reduced)
    if write and not RESULT.exists():
        save_json(RESULT, value)
    require(jsonline(value) == jsonline(json.loads(RESULT.read_bytes())), "arrival summary drift")
    print("verified", value["worlds"], flush=True)
    return value


def run(seal, workers, source, fresh):
    rows = worlds(seal, ordered(seal, workers, source, fresh))
    if ROWS.exists():
        for expected, actual in zip(load_rows(ROWS), rows, strict=True):
            require(jsonline(expected) == jsonline(actual), "natural replay mismatch", actual["seed"])
    else:
        save_rows(ROWS, rows)
    verify(seal, True)


def link(seal, source):
    verify(seal)
    cases = 0
    for (spec, path), (parent, lead) in zip(stored(seal), parent_rows(source), strict=True):
        require(spec == parent and path["natural"] == f.fingerprint(lead) and
                path["labels"] == f.fingerprint(lead["labels"]), "parent mismatch", spec)
        cases += 1
    print("linked paired paths", cases)


def cross(seal):
    value = verify(seal)
    report = json.loads(f.RESULT.read_bytes())
    require(report["seal"] == f.check() and digest(f.ROWS) == report["worlds"],
            "fork compact archive drift")
    count = 0
    for (spec, path), parent in zip(stored(seal), load_rows(f.ROWS), strict=True):
        require((spec[0], spec[1], spec[-1]) == (parent["seed"], parent["scene"], parent["group"])
                and jsonline(summarize_path(path)["arrivals"]) == jsonline(parent["arrivals"]),
                "fork arrivals mismatch", spec)
        count += 1
    for group in GROUPS:
        require(jsonline(value["groups"][group]["arrivals"]) ==
                jsonline(report["groups"][group]["arrivals"]), "fork totals mismatch", group)
    print("matched fork labels and scores", count)


def selftest():
    require(first(4, 3) == ("on_time", 0) and first(8, 3) == ("late", 1)
            and first(5, 3) == ("early", -2) and first(0, 1) == ("never", None),
            "first-event clock")
    require(change(3, 4, 0) == "changed" and change(3, 8, 0) == "same"
            and change(3, 0, 2) == "unknown" and change(3, 1, 0) == "initial_other"
            and change(1, 0, 0) == "no_followup", "destination clock")
    n = b.CUT + 40
    row = dict(steps=n, events=[
        [n-39, 3, 1, 0, .5, .2, 7, 0, 0, 0, 0],
        [n-31, 3, 1, 0, .5, .2, 7, 24, 16, 2, 0],
        [n-23, 1, 1, None, None, None, 4, 1, 0, 0, 0],
        [n-11, 12, 1, 0, .5, .2, 7, 2048, 2048, 0, 2],
        [n-5, 2, 1, 0, .5, .2, 7, 0, 0, 0, 0]])
    z = summarize_path(row)
    require(z["coverage"]["observed12"] == 3 and z["coverage"]["censored_after_eta"] == 1
            and z["arrivals"]["acquired"] == 1 and z["replan"]["changed"] == 1
            and z["replan"]["unknown"] == 1 and z["full12"]["arrival_never"] == 1
            and not z["full12"]["never_arrived_and_changed"]
            and z["full12"]["acquisition_late"] == 1, "full observation")
    row["events"][-1][1] = 7
    row["events"][-1][6] = 1
    require(summarize_path(row)["coverage"]["censored_before_eta"] == 1, "right tail")


def pilot(groups):
    for group in groups:
        row, = load_rows(HERE / ".runtime" / "dev" / (group + "239.gz"))
        spec = row["spec"]
        require(33890000 <= spec[0] < 33891000 and spec[-1] == group, "development only")
        record = evidence(spec, f.pick(spec, row["result"]))
        print(group, jsonline(aggregate([(spec, record)])), flush=True)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("pilot", "seal", "run", "verify", "link", "cross", "test"))
    p.add_argument("--source", choices=("auto", "bundle", "shards"), default="auto")
    p.add_argument("--workers", type=int, choices=range(1, 17), default=1)
    p.add_argument("--fresh", action="store_true", help="ignore all cached reruns")
    p.add_argument("--groups", nargs="+", choices=GROUPS, help="development pilot only")
    args = p.parse_args()
    require(not args.groups or args.action == "pilot", "formal paths cannot be subsetted")
    require(not args.fresh or args.action == "run", "--fresh requires run")
    selftest()
    if args.action == "test":
        print("synthetic timing, censoring and replanning checks passed")
        return
    if args.action == "pilot":
        pilot(args.groups or GROUPS)
        return
    seal = check(args.action == "seal")
    print("arrival seal", seal, flush=True)
    if args.action == "run":
        run(seal, args.workers, args.source, args.fresh)
    elif args.action == "verify":
        verify(seal)
    elif args.action == "link":
        link(seal, args.source)
    elif args.action == "cross":
        cross(seal)


if __name__ == "__main__":
    main()
