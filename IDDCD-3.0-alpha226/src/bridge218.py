"""Alpha 218 supplement. Add only a six-tick exclusion to adaptive217.

One process, fresh histories. The other two arms are read from their primary
trial logs, never simulated here. See bridge_plan218.md for the locked analysis.
"""
import argparse
from base64 import b64decode, b64encode
from collections import Counter, deque
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean, quantiles
from unittest.mock import patch
import zlib

from reference218 import bench218 as bench
from audit217 import DEFINITIONS, require
from mind217 import Individual217

HERE = Path(__file__).resolve().parent
LOCK = {
    **DEFINITIONS,
    "bridge_plan218.md": "d14ed26ef84dfc4e74289e8219e2ac69ad86d65f7073da45cf84d145f7132d44",
    "reference218/bench218.py": "3e4b51923bb76e7171b42e944ec767a30229ce69557836f9068138e5c454bb85",
    "mind217.py": "fc5b09d20029fb327113cb294a0a0e6a435ff124b44ff5d400549abdd984dd8c",
    "benefit217.py": "9b73194b777d2c9f555f685e6646b985ae5fd735d9392c26b914c78ba231278a",
    "scenes217.py": "0340362062f89f158dc81a32e9dd8946d6b181c77c8e29549042e15893207d25",
}
OLD, BRIDGE, NEW = ARMS = ("adaptive217", "bridge217", "adaptive218")
PAIRS = ((BRIDGE, OLD), (NEW, BRIDGE), (NEW, OLD))
FIELDS = ("cross", "gap", "high", "longest")
SAMPLES = (("main218", 1024, 2182791), ("longrun218", 10000, 2182792))
REPS = 50000
FAMILY = len(PAIRS) * len(FIELDS) * len(SAMPLES)


def check_lock():
    for name, digest in LOCK.items():
        require(sha256((HERE / name).read_bytes()).hexdigest() == digest, "changed", name)
    require(bench.WINDOW == 6 and len(bench.SCENES) == 5, "window or scene drift")


class _Suppressed(Exception):
    """Private control transfer before a new assignment has any side effects."""


class Bridge217(Individual217):
    def __init__(self, stream):
        super().__init__(714, "adaptive217", stream=stream)
        self.until = self.suppressed_at = 0

    def _assign(self, d, ctx, p0):
        n = self.t + 1
        if ctx[0] == "cross" and n <= self.until:
            self.suppressed_at = n
            raise _Suppressed
        chosen = super()._assign(d, ctx, p0)
        if ctx[0] == "cross":
            self.until = n + 5  # includes refusals, never extended by a suppression
        return chosen

    def _redirect217(self, *args):
        try:
            return super()._redirect217(*args)
        except _Suppressed:
            # No offer or coin. Normal navigation and memory are still available.
            return None


def inspect_trace(raw, d):
    """One byte per tick: 3 action bits, 3 offer bits, suppression, severity."""
    stats = Counter(dict.fromkeys(("blocked", "after_yes", "after_no", "recall_same",
                                   "next_6", "next_7_11", "next_12_plus"), 0))
    actions, signals = bytearray(), bytearray()
    windows = [deque(maxlen=32) for _ in range(3)]
    peaks = [0, 0, 0]
    last = previous = high = run = peak = 0
    for i, byte in enumerate(raw, 1):
        action, signal = byte & 7, byte >> 3 & 7
        blocked, severe = byte >> 6 & 1, byte >> 7
        require(action <= 6 and signal <= 4, "invalid event", i)
        actions.append(action)
        signals.append(signal)
        high += severe
        run = run + 1 if severe else 0
        peak = max(peak, run)
        if blocked:
            require(last and 1 <= i-last <= 5 and signal not in (2, 4), "bad block", i)
            stats["blocked"] += 1
            stats["after_yes" if previous == 4 else "after_no"] += 1
            stats["blocked_lag_" + str(i-last)] += 1
            stats["recall_same"] += int(signal == 3)
        if signal in (2, 4):
            require(not last or i-last >= 6, "early invitation", i)
            require(signal != 4 or action in (1, 2, 3), "false start", i)
            if last:
                gap = i-last
                stats["next_6" if gap == 6 else "next_7_11" if gap < 12 else "next_12_plus"] += 1
            last, previous = i, signal
        for j, x in enumerate((action == 6, signal == 3, signal == 4)):
            windows[j].append(x)
            if x:
                peaks[j] = max(peaks[j], sum(windows[j]))
    q = d["progress"]
    require(sha256(actions).hexdigest() == d["actions"] and
            sha256(signals).hexdigest() == d["signals"], "event checksum")
    require(actions.count(6) == d["paid"] and peaks == d["peak_budget"], "budget")
    require((high, peak) == (d["high"], d["longest"]), "severity")
    for category, code, key in (("cross", 4, "cross"), ("recall", 3, "reads")):
        require(signals.count(code) == d[key] and
                signals.count(code - 2) + d[key] == q["offered"][category], "offer ledger")
    require(sum(bool(c) for c in signals[-11:]) == q["unfinished"], "credit horizon")
    return dict(stats)


def trajectory(seed, scene, stream, steps):
    actor = Bridge217(stream)
    raw = bytearray()
    charge = bench.check_cost

    def make(mode, supplied):
        require(mode == BRIDGE and stream == supplied, "incorrect arm or stream")
        return actor

    def record(o, d, rates, cmd, tokens, r):
        loss, high = charge(o, d, rates, cmd, tokens, r)
        offer = actor._view["offer"]
        signal = 0 if not offer else 1 + (offer["kind"] == "cross") + 2*offer["chosen"]
        blocked = actor.suppressed_at == actor.t + 1
        raw.append(cmd | signal << 3 | blocked << 6 | high << 7)
        return loss, high

    # Only these two evaluator hooks are replaced, locally and in one process.
    with patch.object(bench, "make", make), patch.object(bench, "check_cost", record):
        data = bench.trajectory(seed, scene, BRIDGE, stream, steps)
    bench.validate(BRIDGE, data, steps)
    require(len(raw) == steps and actor.arm == OLD, "actor or trace drift")
    return dict(seed=seed, scene=scene, stream=stream, steps=steps, result=data,
                trace=b64encode(zlib.compress(raw)).decode("ascii"), stats=inspect_trace(raw, data))


def check_row(row, job, n):
    require((row["seed"], row["scene"], row["stream"], row["steps"]) == (*job[:3], n),
            "unpaired bridge row")
    bench.validate(BRIDGE, row["result"], n)
    dec = zlib.decompressobj()
    raw = dec.decompress(b64decode(row["trace"], validate=True), n+1)
    require(len(raw) == n and dec.eof and not dec.unused_data, "broken event stream")
    require(inspect_trace(raw, row["result"]) == row["stats"], "suppression counts")


def simulate(path):
    # Do not replace an existing record until all simulations have finished.
    rows = []
    for long, (name, n, _) in enumerate(SAMPLES):
        jobs = bench.jobs(bool(long))
        for i, (seed, scene, stream, _) in enumerate(jobs, 1):
            row = trajectory(seed, scene, stream, n)
            rows.append(json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False))
            if i % 10 == 0:
                print("bridge217", name, i, len(jobs), flush=True)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def load_bridge(path):
    rows = [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]
    jobs = [(job, n) for long, (_, n, _) in enumerate(SAMPLES) for job in bench.jobs(bool(long))]
    for row, (job, n) in zip(rows, jobs, strict=True):
        check_row(row, job, n)
    return rows


def paired(rows, n, draw_seed, reps=REPS):
    """Input ordered by seed then scene. Resample whole independent seeds."""
    width = len(bench.SCENES)
    size, remainder = divmod(len(rows), width)
    require(not remainder and size > 1, "incomplete cluster")
    rng = Random(draw_seed)
    draws = [bytes(rng.randrange(size) for _ in range(size)) for _ in range(reps)]
    comparisons = {}
    for a, b in PAIRS:
        measures = comparisons[a + "-" + b] = {}
        for field, divisor in zip(FIELDS, (n/1000, 1, n, 1), strict=True):
            x = [fsum(r[a][field] - r[b][field] for r in rows[i:i+width])
                 for i in range(0, len(rows), width)]
            means = (fsum(map(x.__getitem__, ids))/size for ids in draws)
            scale = width * divisor
            # 0.025 / FAMILY and its mirror, with linear interpolation.
            q = quantiles(means, n=40*FAMILY, method="inclusive")
            measures[field] = dict(mean=fmean(x)/scale, ci=[q[0]/scale, q[-1]/scale],
                                   direction="减少" if q[-1] < 0 else "增加" if q[0] > 0 else "未定")
    for f in FIELDS:
        first, second, total = (m[f]["mean"] for m in comparisons.values())
        require(isclose(first+second, total, abs_tol=1e-12, rel_tol=0), "non-additive", f)
    return comparisons


def summarize(bridge, source, long):
    name, n, draw_seed = SAMPLES[long]
    primary = (source / (name+".jsonl")).read_bytes()
    records = []
    stats = Counter()
    for row, line, job in zip(bridge, primary.splitlines(), bench.jobs(long), strict=True):
        p = json.loads(line)
        require((p["seed"], p["scene"], p["stream"]) == job[:3], "unpaired primary row")
        for arm in (OLD, NEW):
            bench.validate(arm, p["arms"][arm], n)
        records.append({OLD:p["arms"][OLD], BRIDGE:row["result"], NEW:p["arms"][NEW]})
        stats.update(row["stats"])
    totals = {}
    for arm in ARMS:
        arms = [r[arm] for r in records]
        totals[arm] = dict(cross=sum(m["cross"] for m in arms), reads=sum(m["reads"] for m in arms),
                           invitations=sum(m["progress"]["offered"]["cross"] for m in arms),
                           verified=sum(m["verified"] for m in arms),
                           per1000=1000*fmean(m["cross"] for m in arms)/n,
                           gap=fmean(m["gap"] for m in arms), severe=fmean(m["severe"] for m in arms),
                           longest=fmean(m["longest"] for m in arms))
    old, mid, new = (totals[x]["cross"] for x in ARMS)
    return dict(steps=n, seeds=len(records)//len(bench.SCENES), scenes=list(bench.SCENES),
                draw_seed=draw_seed, source_sha256=sha256(primary).hexdigest(), totals=totals,
                suppression=dict(stats), reduction=dict(total=old-new, exclusion=old-mid,
                    remaining=mid-new, fraction=(old-mid)/(old-new) if old > new else None),
                comparisons=paired(records, n, draw_seed))


def report(rows, path, source):
    split = len(bench.jobs(False))
    return dict(reps=REPS, family=FAMILY, coverage=0.95, plan_sha256=LOCK["bridge_plan218.md"],
                bridge_sha256=sha256(path.read_bytes()).hexdigest(),
                main=summarize(rows[:split], source, False),
                longrun=summarize(rows[split:], source, True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--source", type=Path, help="primary JSONL directory, defaults to --out")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--simulate-only", action="store_true", help="only bridge trajectories")
    action.add_argument("--summarize", action="store_true", help="read all three logs, no simulation")
    parser.add_argument("--check", action="store_true", help="read-only, revalidate stored results")
    args = parser.parse_args()
    check_lock()
    path = args.out / "bridge218.jsonl"
    summary = args.out / "bridge218.json"
    if not (args.summarize or args.check):
        args.out.mkdir(parents=True, exist_ok=True)
        simulate(path)
    rows = load_bridge(path)
    print("Bridge verified", len(rows), "trajectories", sum(r["steps"] for r in rows), "steps")
    if args.simulate_only:
        return
    results = report(rows, path, args.source or args.out)
    content = json.dumps(results, indent=2, sort_keys=True, allow_nan=False, ensure_ascii=False) + "\n"
    if args.check:
        require(summary.read_text(encoding="utf-8") == content, "summary mismatch")
    else:
        summary.write_text(content, encoding="utf-8")
    for name in ("main", "longrun"):
        print(name, results[name]["reduction"], results[name]["suppression"])


if __name__ == "__main__":
    main()
