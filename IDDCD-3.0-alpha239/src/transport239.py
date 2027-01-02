"""Exploratory transfer of audit239's frozen direct competitor to bench239.

Only simulate() and cold() run a formal policy, always Challenger, with no
access to the reference archive. Pairing occurs in a later invocation.
"""
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HOME if (HOME / "bench239.py").is_file() else HOME.parents[1]))

from argparse import ArgumentParser
from base64 import b64decode, b64encode
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import chain, islice
import json
from math import isclose
from random import Random
from struct import Struct
from time import monotonic, process_time
from unittest.mock import patch

import bench239 as b
import check239
import exact227
import stats239 as stats
from audit220 import NoWorld
from audit225 import actual_mask
from audit239.challenger import Challenger
from audit239.design import checked as audit_lock
from audit239.replay import Evidence
from check218 import physical
from check225 import measured, replay
from data219 import HERE, digest, jsonline, load_rows, save_json, save_rows
from factor_verify225 import Reader, mask
from horizon224 import pack, unpack
from lab225 import SITE, bitmask, counts, monitored, require, shard, tick
from mind221 import Individual221
from scenarios221 import signature

PARTIAL = "partial"
F = b.FULL
GROUPS = ("main", "long")
PANELS = ("main", *b.CASES, "long")
FAMILY = 30
IDENTITY = "03653b1b4bd19d3eb68c018ddf904bca07885ac27dc4695448d4768cd72b4e9b"
NAME = "transport239"
LOCK = HOME / (NAME + "_lock.json")
DATA = HOME / (NAME + ".jsonl.gz")
PAIRS = HOME / (NAME + "_pairs.jsonl.gz")
CHECK = HOME / (NAME + "_checked.json")
RESULT = HOME / (NAME + "_results.json")
# Lens bitmap, origin, destination, successful role (-1 absent), up to 20
# five-bit permission codes in node order, right padded with zero.
VIEW = Struct("<IBBb20s")
# Receipt serial, action, origin, destination, meter (-1 absent), then
# five each of settled needs, intake and actual expenses.
RECEIPT = Struct("<IBBBb15d")
DEV = ((33890771, "split", 2240, "main"), (33890772, "cycle", 11200, "long"))
ROUTES = ("normal", "familiar", "direct")


def fingerprint(value):
    return sha256(jsonline(value).encode()).hexdigest()


def ensure_json(path, value):
    if not path.exists():
        save_json(path, value)
    require(jsonline(json.loads(path.read_bytes())) == jsonline(value), "changed output", path)


def deck():
    seq = [spec for spec in b.specs() if spec[-1] in GROUPS]
    require(b.CUT == 1024 and F == "adaptive239" and b.CASES == ("pair", "cycle", "split", "relay")
            and stats.LIMITS == dict(S=.01, C=.005, D=.005, L=25, Y=12)
            and len(PANELS)*len(stats.LIMITS) == FAMILY, "changed scope")
    require(seq == list(islice(b.specs(), 1008)) and len({s[:2] for s in seq}) == 1008,
            "incomplete or reordered source deck")
    for g, first, worlds, length in (("main", 33910000, 224, 2240), ("long", 33911000, 112, 11200)):
        rows = [(i, c, n) for i, c, _, n, group in seq if g == group]
        expected = [(first+i, c, length) for i in range(worlds)
                    for c in (b.CASES if g == "main" else (b.CASES[i % 4],))]
        require(rows == expected and len({r for _, _, r, _, k in seq if k == g}) == worlds,
                "design mismatch", g)
    return seq


def contract(freeze=False):
    require(HOME == HERE, "place both files beside bench239.py before sealing")
    require(digest(HERE / "audit239/challenger.py") == IDENTITY, "direct competitor drift")
    files = ("transport239.py", "transport239_plan.md", "audit239/challenger.py",
             "audit239/replay.py", "audit225.py", "audit219.py", "audit225_check.py",
             "audit226_check.py", "audit227_check.py", "check239.py", "stats239.py")
    seq = deck()
    obj = dict(status="exploratory, selected after pressure performance", changes_original_gate=False,
               bench=b.check(), pressure=audit_lock(), subject=b.PROGRAM,
               files={f: digest(HERE / f) for f in files}, specs_sha256=fingerprint(seq),
               cases=len(seq), steps=sum(s[3] for s in seq), scored=sum(s[3]-b.CUT for s in seq),
               cut=b.CUT, subject_seed=714, groups=GROUPS, panels=PANELS,
               contrasts=[F, PARTIAL], family=FAMILY, limits=stats.LIMITS, dev=DEV,
               view=VIEW.format, receipt=RECEIPT.format, cold=[seq[0], seq[896]])
    if freeze:
        ensure_json(LOCK, obj)
    require(LOCK.is_file() and jsonline(json.loads(LOCK.read_bytes())) == jsonline(obj),
            "missing or changed transport contract")
    return digest(LOCK), obj


def calendar(spec):
    seed, scene, _, n, group = spec
    world = b.prior.prev.long_world if group == "long" else b.prior.prev.world
    w, parts = world(seed, scene, n)
    line = [p for p in parts for _ in range(p.count)]
    require(len(line) == n, "wrong simulator length")
    return w, line, signature(parts)


def rights_ok(codes):
    # The 224 graph shadows the hand-written direct rule. It never acquires D.
    return len(codes) <= 20 and all(0 < m < 32 and m & 1 and not m & 8
                                    and (not m & 4 or m & 2) for m in codes)


def route_count(routes):
    return sum(routes.get(k, 0) for k in ROUTES)


def simulate(spec):
    """A fresh, continuous birth-to-end path, including its own demonstration."""
    _, _, stream, n, _ = spec
    actor = Challenger(714, stream=stream, teacher_steps=b.CUT)
    w, line, stamp = calendar(spec)
    navigate, receive = Individual221._navigate, Challenger.receive
    marks, gaps, views, receipts = [], [], bytearray(), sha256()
    seen, returned = [], []

    def observe_view(agent, o, d):
        if agent is actor:
            seen.append(actual_mask(before, agent.wm.service))
        return navigate(agent, o, d)

    def observe_receipt(agent, r):
        if agent is actor:
            returned.append(r)
        return receive(agent, r)

    with monitored() as tools, patch.object(Individual221, "_navigate", observe_view), \
            patch.object(Challenger, "receive", observe_receipt):
        NoWorld.test(w)
        for t, part in enumerate(line):
            before = actor.wm.service.copy()
            seen.clear()
            returned.clear()
            step = tick(actor, w, part, tools)
            require(seen == [step[2]] and len(returned) == 1, "planner view or receipt count", t)
            r, = returned
            site, after = SITE[r.site], SITE[r.after.site]
            role = r.intake.index(max(r.intake)) if any(r.intake) else -1
            require(r.serial == t+1 and r.action == step[0] & 7 and r.gaps == w.gaps
                    and bool(step[1] & 32) == (role >= 0), "wrong receipt", t)
            receipts.update(RECEIPT.pack(r.serial, r.action, site, after,
                                         -1 if r.after.meter is None else r.after.meter,
                                         *r.gaps, *r.intake, *r.expense))
            g = actor.network222
            codes = bytes(m for _, m in g.trace["rights"])
            require(rights_ok(codes) and not g.trace["opened"] and not g.trace["current"]
                    and not actor._report222["decisions"] and (t < b.CUT or g.disabled)
                    and (t >= b.CUT or not step[2]), "unexpected decision authority", t)
            views.extend(VIEW.pack(bitmask(actor._lens221), site, after, role, codes))
            marks.append(step)
            if t+1 == b.CUT:
                b.prior.prev.allclear(actor)
                require(not g.block and not g.delayed, "unclean withdrawal")
            if t >= b.CUT:
                gaps.append(r.gaps)
        b.prior.prev.allclear(actor)
        routes = dict(tools[1])
        require(route_count(routes) == n, "incomplete six-field monitoring")
    tail = marks[b.CUT:]
    item = dict(actions=pack(tail), metrics=b.prior.prev.metrics(tail, gaps))
    if spec[-1] == "long":
        item["segments"] = [counts(gaps[max(0, i*2240-b.CUT):(i+1)*2240-b.CUT]) for i in range(5)]
    return dict(prefix=pack(marks[:b.CUT]), partial=item, views=b64encode(views).decode(),
                receipts=receipts.hexdigest(), calendar=stamp, routes=routes)


def cold(spec, row):
    """From birth with bench239's unmodified warm/follow loops and no extra probes."""
    with monitored() as tools:
        actor = Challenger(714, stream=spec[2], teacher_steps=b.CUT)
        w, line, stamp = calendar(spec)
        prefix, _ = b.prior.prev.previous.warm(actor, w, line, tools)
        b.prior.prev.allclear(actor)
        ref = b.follow(PARTIAL, actor, w, line, tools)
        require(row["prefix"] == pack(prefix) and stamp == row["calendar"]
                and jsonline(ref) == jsonline(row[PARTIAL]) and dict(tools[1]) == row["routes"],
                "cold replay disagrees", spec)
    return dict(spec=spec, steps=spec[3], path=fingerprint([row["prefix"], ref, row["routes"]]))


class DirectReader(Reader):
    """A direct rule can act outside the learned graph's 64-step conflict window."""
    def eligible(self):
        if self.time < b.CUT:
            return []
        protected = self.scope()
        return [s for s, v in self.versions.book.items() if s not in protected and v[2]+1 < self.time]


def check_partial(initial, ticks, prefix, path, row):
    """Rebuild planning scope and the direct rule before inserting this step's intake."""
    observer, evidence = DirectReader(initial), Evidence()
    records = VIEW.iter_unpack(b64decode(row["views"], validate=True))
    receipts = sha256()
    totals = Counter()
    for t, (mark, tick_spec, detail) in enumerate(zip(chain(prefix, path), ticks, records, strict=True)):
        lens, site, after, role, rights = detail
        raw, flags, hide = mark
        node_codes = rights.rstrip(b"\x00")
        require(rights_ok(node_codes) and lens == mask(observer.scope())
                and site == observer.state[0], "rights, position or lens", t)
        expected = evidence.direct(PARTIAL, t, lens) if t >= b.CUT else 0
        require(hide == expected, "mask inconsistent with own earlier receipts", t)
        cmd, tokens = raw & 7, (raw >> 3) & 511
        state, _, _, hit, _, _, supply, cost = physical(observer.state, tick_spec, t, cmd, tokens)
        expected_role = supply.index(max(supply)) if hit else -1
        require((after, role) == (state[0], expected_role), "destination or intake drift", t)
        meter = state[3]-4 if cmd == 6 else -1
        receipts.update(RECEIPT.pack(t+1, cmd, site, after, meter, *state[1], *supply, *cost))
        observer.advance(mark, tick_spec)
        evidence.intake(t+1, site, role)
        totals["permission_checks"] += len(node_codes)
        totals["receipts"] += 1
        totals["intakes"] += int(hit)
        totals["hidden_records"] += hide.bit_count()
        totals["hidden_steps"] += bool(hide)
    require(receipts.hexdigest() == row["receipts"], "changed physical receipts")
    require(route_count(row["routes"]) == len(ticks), "missing route checks")
    return totals


def verify_pair(job):
    spec, candidate, row = job
    seed, scene, stream, n, group = spec
    make = check239.long_calendar if group == "long" else check239.calendar
    initial, ticks, _, stamp = make(seed, scene, n)
    require(len(ticks) == n and stamp == row["calendar"] and candidate["prefix"] == row["prefix"],
            "calendar or prefix disagreement", spec)
    prefix = unpack(row["prefix"], b.CUT)
    state, _, _ = replay(prefix, initial, ticks)
    arms = {}
    for name, item in ((F, candidate[F]), (PARTIAL, row[PARTIAL])):
        path = unpack(item["actions"], n-b.CUT)
        gaps = measured(item, path, prefix, b.CUT, ticks, state)
        require(b.prior.prev.metrics(path, gaps) == item["metrics"], "metric or fee drift", name, spec)
        if name == F:
            inspected = check239.inspect(initial, ticks, prefix, path, item)
            require(inspected["steps"] == n-b.CUT, "candidate check incomplete")
            commands = [x & 7 for x, _, _ in path]
        else:
            counters = check_partial(initial, ticks, prefix, path, row)
            equal = commands == [x & 7 for x, _, _ in path]
        arms[name] = {k: item[k] for k in ("metrics", "segments") if k in item}
    paired = dict(seed=seed, scene=scene, stream=stream, group=group, n=n-b.CUT,
                  arms=arms, same_commands=equal, source_sha256=fingerprint(candidate),
                  partial_sha256=fingerprint(row))
    return paired, counters


def development_streams():
    r = Random("IDDCD/239/transport/33890770")
    for i, scene, n, g in DEV:
        require(33890000 <= i <= 33890999, "development identifier")
        yield i, scene, r.getrandbits(64), n, g


def dev_fixture(spec):
    """Generate an in-memory source fixture only for two new development worlds."""
    require(spec in tuple(development_streams()), "development only")
    with monitored() as tools:
        actor = b.new(F, spec[2])
        w, line, _ = calendar(spec)
        prefix, _ = b.prior.prev.previous.warm(actor, w, line, tools)
        b.prior.prev.allclear(actor)
        src = {"prefix": pack(prefix), F: b.follow(F, actor, w, line, tools)}
    return json.loads(jsonline(src))


def bounded(fn, jobs, workers):
    """Preserve input order without retaining the entire reference bundle."""
    if workers == 1:
        yield from map(fn, jobs)
        return
    with ProcessPoolExecutor(workers) as pool:
        queued = deque()
        for job in jobs:
            queued.append(pool.submit(fn, job))
            if len(queued) == workers*2:
                yield queued.popleft().result()
        while queued:
            yield queued.popleft().result()


def read_rows(rows, seq, seal):
    for spec, entry in zip(seq, rows, strict=True):
        require(entry["spec"] == list(spec) and entry["seal"] == seal, "wrong raw row", spec)
        yield spec, entry["result"]


def simulate_job(job):
    folder, seal, spec = job
    return Path(shard((NAME, folder, seal, spec, simulate)))


def run(seq, seal, workers):
    if not DATA.exists():
        folder = HERE / ".runtime" / NAME / seal
        folder.mkdir(exist_ok=True, parents=True)
        jobs = ((folder, seal, spec) for spec in seq)
        start = monotonic()

        def records():
            for i, path in enumerate(bounded(simulate_job, jobs, workers), 1):
                entry, = load_rows(path)
                require(entry["spec"] == list(seq[i-1]) and entry["seal"] == seal, "wrong shard", path)
                yield entry
                if i <= 2 or i % 16 == 0 or i == len(seq):
                    print("partial", i, len(seq), round(monotonic()-start, 1), "s", flush=True)

        save_rows(DATA, records())
    count = sum(1 for _ in read_rows(load_rows(DATA), seq, seal))
    require(count == len(seq) and contract()[0] == seal, "cohort or seal drift")
    print("raw", count, digest(DATA), flush=True)


def references(seq, main_seal, source):
    bundle = source == "bundle" or source == "auto" and b.BUNDLE.is_file()
    if bundle:
        require(b.BUNDLE.is_file(), "missing whole-study archive")
        # bench239 orders the exact requested main/long subset first.
        rows = islice(b.reports(main_seal), len(seq))
    else:
        rows = b.reports(main_seal, seq)
    for spec, (origin, raw) in zip(seq, rows, strict=True):
        require(spec == origin, "world/stream mismatch")
        arms = b.GROUPS[spec[-1]][-1]
        expected = len(b.families(arms))*b.CUT + len(arms)*(spec[3]-b.CUT)
        require(set(raw["arms"]) == set(arms) and route_count(raw["routes"]) == expected,
                "unverified source structure", spec)
        yield {"prefix": raw["prefix"], F: raw["arms"][F]}


def verify(seq, seal, config, workers, source):
    # Close the cold runs before opening any trial records for adaptive239.
    first = {}
    for spec, row in read_rows(load_rows(DATA), seq, seal):
        if spec[-1] not in first:
            first[spec[-1]] = cold(spec, row)
            print("cold", spec[:2], flush=True)
    require(list(first) == list(GROUPS), "cold coverage")

    raw_rows = read_rows(load_rows(DATA), seq, seal)
    originals = references(seq, config["bench"], source)
    jobs = ((s, ref, row) for (s, row), ref in zip(raw_rows, originals, strict=True))
    items, totals = [], Counter()
    for i, (pair, counts_) in enumerate(bounded(verify_pair, jobs, workers), 1):
        items.append(pair)
        totals.update(counts_)
        if i % 64 == 0 or i == len(seq):
            print("physical", i, len(seq), flush=True)
    require(totals["receipts"] == config["steps"] and len(items) == len(seq)
            and sum(x["n"] for x in items) == config["scored"], "coverage")
    if not PAIRS.exists():
        save_rows(PAIRS, items)
    for a, c in zip(items, load_rows(PAIRS), strict=True):
        require(jsonline(a) == jsonline(c), "compact readback mismatch", a["seed"], a["scene"])
    links = dict(seal=seal, source_lock=config["bench"], archive=digest(DATA), compact=digest(PAIRS),
                 source_rows=fingerprint([x["source_sha256"] for x in items]),
                 partial_rows=fingerprint([x["partial_sha256"] for x in items]))
    require(contract()[0] == seal, "changed study during replay")
    ensure_json(CHECK, dict(**links, cold=first, paths=len(items), steps=config["steps"],
                            scored=config["scored"], partial=dict(totals)))
    print("verified", len(items), totals["receipts"], "cold", sum(x["steps"] for x in first.values()))


def checked_pairs(seq, seal, config):
    proof = json.loads(CHECK.read_bytes())
    require(proof["seal"] == seal and proof["source_lock"] == config["bench"]
            and proof["archive"] == digest(DATA) and proof["compact"] == digest(PAIRS)
            and proof["paths"] == len(seq) and proof["scored"] == config["scored"]
            and proof["steps"] == proof["partial"]["receipts"] == config["steps"]
            and [proof["cold"][g]["spec"] for g in GROUPS] == [list(s) for s in config["cold"]],
            "unverified physical replay or cold paths")
    pairs = list(load_rows(PAIRS))
    for spec, row in zip(seq, pairs, strict=True):
        require((row["seed"], row["scene"], row["stream"], row["n"]+b.CUT, row["group"]) == spec
                and set(row["arms"]) == {F, PARTIAL}, "wrong compact identity", spec)
    require(all(proof[k+"_rows"] == fingerprint([x[k+"_sha256"] for x in pairs])
                for k in ("source", PARTIAL)), "source projection drift")
    return pairs


def panels(rows):
    main = [x for x in rows if x["group"] == "main"]
    return {"main": main, **{c: [x for x in main if x["scene"] == c] for c in b.CASES},
            "long": [x for x in rows if x["group"] == "long"]}


def jobs(deck_by_panel):
    for group in PANELS:
        rows = deck_by_panel[group]
        for metric in stats.LIMITS:
            values, divisor = stats.contrasts(rows, PARTIAL, metric)
            yield group, metric, values, divisor


def compare(task):
    group, metric, x, den = task
    cap = stats.LIMITS[metric]
    resolution = 4000 if metric == "D" else None
    record = stats.test(x, den, FAMILY, cap, False, resolution)
    other = exact227.paired(x, den, FAMILY, margin=cap, strict=False, resolution=resolution)
    keys = ("mean", "n", "family", "interval", "passed", "improved", "worse", "excess",
            "resolution", "margin", "strict")
    require(all(record[k] == other[k] for k in keys) and record["proof"]["order"] == other["order"]
            and record["wins"] == other["lower"] and record["ties"] == other["equal"]
            and record["pad"] == (other["padding"] if any(x) else 0), "independent rank mismatch", group, metric)
    record.update(losses=other["higher"], integer_order=other["order"])
    return group+"."+metric, record


def analyze(pairs, workers):
    by_panel = panels(pairs)
    todo = list(jobs(by_panel))
    require(len(todo) == FAMILY, "wrong family")
    results = dict(bounded(compare, todo, workers))
    require(len(results) == FAMILY, "duplicate test")
    details = {}
    for group, rows in by_panel.items():
        seeds = list(dict.fromkeys(v["seed"] for v in rows))
        means = {m: stats.mean([v["arms"][m]["metrics"] for v in rows]) for m in (F, PARTIAL)}
        for k in stats.LIMITS:
            result = results[group+"."+k]
            require(result["n"] == len(seeds)
                    and isclose(result["mean"], means[F][k]-means[PARTIAL][k], abs_tol=1e-11),
                    "mispaired mean", group, k)
        details[group] = dict(worlds=seeds, paths=len(rows), means=means,
                              same_commands=sum(v["same_commands"] for v in rows))
    return details, results


def score(seq, seal, config, workers):
    pairs = checked_pairs(seq, seal, config)
    exact227.selfcheck()
    details, results = analyze(pairs, workers)
    require(all(len(v["worlds"]) == (112 if k == "long" else 224) for k, v in details.items()),
            "not a full world panel")
    counts_ = {tag: sum(r[tag] for r in results.values())
               for tag in ("passed", "improved", "worse", "excess")}
    out = dict(seal=seal, verified=digest(CHECK), pairs=digest(PAIRS), family=FAMILY,
               interpretation="Exploratory. Selected after pressure performance. Original gates unchanged.",
               difference="adaptive239 - partial", groups=details, tests=results, totals=counts_)
    require(contract()[0] == seal, "changed study during scoring")
    ensure_json(RESULT, out)
    note = HOME / (NAME + "_note.md")
    payload = report(details, results, counts_).encode()
    if not note.exists():
        with note.open("xb") as f:
            f.write(payload)
    require(note.read_bytes() == payload, "changed study note")
    print("exploratory", FAMILY, counts_, "results", digest(RESULT))


def report(groups, results, counts_):
    lines = [
        "# Alpha 239 与 partial 在主组和长程中的配对比较",
        "",
        "已知 partial 在独立高压试验中表现好之后才选定它。下列结果是探索性补测，"
        "沿用原整机世界和 adaptive239 成绩。族内校正未消除选择偏差，原评审门槛保持不变。",
        "",
        "partial 以过去实际供给的站点众数、12 步部分置换和 24/6 计时器为先验，"
        "与 239 的学习和计算成本不同。比较仅适用于这些模拟日历。"
        "编号内等权，主组 224 个世界，长程 112 个世界。长程跨段计长。",
        "",
        "差为 239 减 partial，负值有利于 239。S、C 是比例，D 是平均缺口，L、Y 用步数。"
        "30 项共享一个双侧 95% Bonferroni 百分位自助族。区间按未显示舍入前的值判定。"
        "经验分位的精确计算不保证总体覆盖率。",
        "",
        f"239 的区间上界低于零有 {counts_['improved']} 项，下界高于零有 {counts_['worse']} 项。"
        f"容差内 {counts_['passed']} 项，确定超限 {counts_['excess']} 项，"
        f"其余 {FAMILY-counts_['passed']-counts_['excess']} 项保护结论未定。"
        "主组总体与分层重用同一批世界，项数不能当作独立胜场。",
        "",
        "|范围|量|239 均值|partial 均值|差|族内校正区间|239 低/平/高的世界数|方向|保护|",
        "|---|---|---:|---:|---:|---|---|---|---|",
    ]
    for g in PANELS:
        m = groups[g]["means"]
        for k in stats.LIMITS:
            r = results[g+"."+k]
            lo, hi = r["interval"]
            sign = "较低" if r["improved"] else "较高" if r["worse"] else "未定"
            safety = "通过" if r["passed"] else "超限" if r["excess"] else "未定"
            lines.append(f"|{g}|{k}|{m[F][k]:.7f}|{m[PARTIAL][k]:.7f}|{r['mean']:+.7f}|"
                         f"[{lo:+.7f}, {hi:+.7f}]|{r['wins']}/{r['ties']}/{r['losses']}|"
                         f"{sign}|{safety}|")
    lines += ["", "方向要求区间严格排除零。保护通过要求上界不高于容差，超限要求下界高于容差。"
              "S、C、D、L、Y 的容差依次为 0.010、0.005、0.005、25、12。",
              "", "逐世界差、计算凭据、费用与相同指令历程数见 [统计原档](transport239_results.json)。"
              "另见 [核查记录](transport239_checked.json) 和 [补充方案](transport239_plan.md)。"]
    return "\n".join(lines)+"\n"


def expect_rejection(fn, *args):
    try:
        fn(*args)
    except AssertionError:
        return
    raise AssertionError("corrupt evidence accepted")


def statistics_test():
    exact227.selfcheck()
    # Artificial numbers exercise pairing, zero D, a near-boundary D and
    # exact equality at a protection limit. No trial archive is opened.
    rows = []
    for i in range(3):
        for g in GROUPS:
            for j, scene in enumerate(b.CASES if g == "main" else b.CASES[:1]):
                n = 1216 if g == "main" else 10176
                base = dict(S=40/n, C=30/n, D=.35, L=30, Y=15)
                subject = dict(base, S=(40+i+j)/n, D=.35+(.005 if j else 0), L=55, Y=14+i)
                rows.append(dict(group=g, scene=scene, n=n, seed=33890780+10*int(g == "long")+i,
                                 arms={F: dict(metrics=subject), PARTIAL: dict(metrics=base)},
                                 same_commands=False))
    detail, tests = analyze(rows, 1)
    totals = {k: sum(test[k] for test in tests.values())
              for k in ("passed", "improved", "worse", "excess")}
    require(report(detail, tests, totals).count("\n|") == FAMILY+2, "incomplete study note")
    require(len(tests) == FAMILY and tests["main.S"]["world_sums"] == [6, 10, 14]
            and tests["main.S"]["denominator"] == 4*1216 and tests["long.L"]["passed"]
            and not tests["long.L"]["excess"] and tests["cycle.D"]["resolution"] == 16000
            and tests["pair.D"]["interval"] == [0., 0.] and not tests["pair.D"]["improved"],
            "statistics boundary fixture")


def test(fixture):
    require(digest(HERE / "audit239/challenger.py") == IDENTITY, "changed comparator")
    statistics_test()
    for spec in development_streams():
        seed, scene, _, n, group = spec
        row = json.loads(jsonline(simulate(spec)))
        cold(spec, row)
        initial, ticks, _, stamp = (check239.calendar if group == "main" else check239.long_calendar)(
            seed, scene, n)
        require(row["calendar"] == stamp, "development calendar")
        head = unpack(row["prefix"], b.CUT)
        tail = unpack(row[PARTIAL]["actions"], n-b.CUT)
        root, _, _ = replay(head, initial, ticks)
        measured(row[PARTIAL], tail, head, b.CUT, ticks, root)
        counts_ = check_partial(initial, ticks, head, tail, row)
        require(counts_["receipts"] == n, "prefix not monitored")
        raw, flags, hidden = tail[0]
        expect_rejection(check_partial, initial, ticks, head, [(raw, flags, hidden ^ 1), *tail[1:]], row)
        expect_rejection(replay, [(raw, flags ^ 32, hidden)], root, ticks, b.CUT, head[-31:])
        if fixture:
            source = dev_fixture(spec)
            pair, recomputed = verify_pair((spec, source, row))
            require(pair["n"] == n-b.CUT and recomputed == counts_, "fixture readback")
            expect_rejection(verify_pair, (spec, dict(source, prefix="changed"), row))
        print("dev", group, seed, n, "scored", n-b.CUT, "cold and replay OK",
              "fixture", fixture, "CPU", round(process_time(), 2), flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("test", "seal", "run", "verify", "score"))
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--source", choices=("auto", "shards", "bundle"), default="auto")
    parser.add_argument("--fixture", action="store_true",
                        help="test only, build two in-memory adaptive239 development rows")
    args = parser.parse_args()
    require(not sys.flags.optimize and args.workers >= 1, "use checked Python and positive worker count")
    if args.task == "test":
        test(args.fixture)
        return
    require(not args.fixture, "test-only fixture flag")
    seal, config = contract(args.task == "seal")
    seq = deck()
    if args.task == "seal":
        print("sealed", seal, config["cases"], config["steps"], config["scored"])
    elif args.task == "run":
        run(seq, seal, args.workers)
    elif args.task == "verify":
        verify(seq, seal, config, args.workers, args.source)
    else:
        score(seq, seal, config, args.workers)


if __name__ == "__main__":
    main()
