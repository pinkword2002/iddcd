"""Additional descriptive check on the realized continuation, one onset per world.

The resolved labels are read only here. The predictor and controller are never
imported. The registered intervals are checked a second way using weighted
integer counts and exact interpolation positions.
"""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
import gzip
import json
from math import sumprod
from pathlib import Path
from random import Random
from statistics import fmean

from audit_check221 import ensure, signature, step
from audit225_check import calendar, realized
from base64 import b64decode
from struct import iter_unpack

ROOT = Path(__file__).resolve().parent
SEAL = "ee9fb516f45457293f79145c2e923d8ca113004faad821a7f7e8c64204e4d1c3"
SEEDS = tuple(range(32580000, 32580064))
MAIN = "adaptive225"
RIVALS = ("nohold225", "release225")
GROUPS = ("never", "covered", "correct", "expired", "mixed")
DATA = ROOT / "audit225.jsonl.gz"
TABLE = ROOT / "audit225.json"
OUT = ROOT / "audit225_path.json"
RULES = ROOT / "audit225_path_plan.md"


def run_plant(seed, traces):
    plant, training, trials = calendar(seed)
    stages = list(training)
    for _, block, forks, resume in trials:
        stages.extend(block)
        stages.extend(forks[resume])
    plant.schedules["actual"] = stages
    prefix = traces[MAIN]["training"]["log"]
    frames = iter_unpack("<6I", b64decode(prefix, validate=True))
    state, ledger = plant.root, {}
    for n, (code, *_) in enumerate(frames):
        s = state[0]
        state, got, _, _ = step(plant, "actual", n, state, code & 7, (code >> 3) & 511)
        if got >= 0:
            ledger[s] = got, n+1
    return plant, state, ledger


def category(changed):
    if not changed:
        return "covered"
    same = sum(ob["stored"] == ob["current"] for ob in changed)
    return "correct" if same == len(changed) else "mixed" if same else "expired"


def first_exclusion(plant, state, history, a, b, control):
    """Verify history until the first differential hold, before resolving that action."""
    history = history.copy()
    arms = list(zip(a, b, strict=True))
    ensure(len(arms) == 1120, "incomplete realized path")
    for j, (x, y) in enumerate(arms):
        n = 1024+j
        s = state[0]
        if x[3] == y[3]:
            ensure(x == y, "pre-hold imbalance", n)
            state, served, _, _ = step(plant, "actual", n, state, x[0]&7, (x[0]>>3)&511)
            if served >= 0:
                history[s] = served, n+1
            continue
        ensure(y[3] == 0 and x[2] == y[2] and x[5] == y[5]
               and x[4] == x[1] ^ y[1] == x[1] & ~y[1], "not a first-gate change")
        urgent = max(state[1]) >= .75
        ensure(urgent or control == "nohold225", "nonurgent release")
        law, off, _ = plant.schedules["actual"][n]
        affected = []
        for k in range(20):
            if (x[4] >> k) & 1:
                got, date = history[k]
                affected.append(dict(site=k, stored=got, receipt=date, current=law[k],
                                     blocked=bool((off>>k)&1), cooling=state[2][k]>n))
        report = dict(group=category(affected), affected=affected, tick=n+1,
                      urgent=urgent, gap=max(state[1]), location=s, target=x[0]&7, ref=y[0]&7,
                      changed=bool((x[0]^y[0]) & 7), future={})
        for horizon in (12, 48):
            if j+horizon > len(arms):
                continue
            metrics = []
            for arm in (0, 1):
                v, total = state, 0
                for tick, wire in enumerate(arms[j:j+horizon], n):
                    code = wire[arm][0]
                    v, _, _, _ = step(plant, "actual", tick, v, code&7, (code>>3)&511)
                    total += max(v[1]) >= .75
                metrics.append(total)
            report["future"][str(horizon)] = dict(full=metrics[0], other=metrics[1],
                                                     excess=metrics[0]-metrics[1])
        return report
    return dict(group="never", tick=None, changed=False, affected=[], future={})


def grouped(log):
    total, cases = {}, {}
    for key in GROUPS:
        subset = [q for q in log if q["group"] == key]
        entries = [d for q in subset for d in q["affected"]]
        summary = dict(worlds=len(subset), changed=sum(r["changed"] for r in subset),
                       records=len(entries), closed=sum(d["cooling"] or d["blocked"] for d in entries))
        for span in ("12", "48"):
            ds = [q["future"][span]["excess"] for q in subset if span in q["future"]]
            summary[span] = dict(n=len(ds), lower=sum(d<0 for d in ds), tie=ds.count(0),
                                 higher=sum(d>0 for d in ds),
                                 delta=fmean(ds)/int(span) if ds else None)
        total[key] = summary
        if key in ("correct", "expired"):
            eligible = [q for q in subset if q["changed"] and "48" in q["future"]]
            sign = -1 if key == "correct" else 1
            exemplar = min(eligible, key=lambda q: (sign*q["future"]["48"]["excess"], q["seed"]),
                           default=None)
            cases[key] = exemplar
    return dict(groups=total, examples=cases, worlds=log)


def weights():
    rng = Random(32589997)
    for _ in range(50000):
        freq = bytearray(64)
        for _ in range(64):
            # Rejection sampling for a uniform integer from 0 through 63.
            j = rng.getrandbits(7)
            while j > 63:
                j = rng.getrandbits(7)
            freq[j] += 1
        yield bytes(freq)


def interpolation(sorted_values, rank):
    i, r = divmod((len(sorted_values)-1)*rank.numerator, rank.denominator)
    left = Fraction(sorted_values[i])
    if not r:
        return left
    return left + Fraction(r, rank.denominator) * (sorted_values[i+1]-left)


def independent_interval(values, divisor, family, samples):
    ratios = [d.as_integer_ratio() for d in values]
    den = max(q for p, q in ratios)
    integer = [p * (den//q) for p, q in ratios]
    size = len(values)*divisor*den
    mass = sorted(sumprod(r, integer) for r in samples)
    threshold = Fraction(1, 40*family)
    return [Fraction(sum(integer), size), interpolation(mass, threshold)/size,
            interpolation(mass, 1-threshold)/size]


def compare(archive, table):
    controls = ("adaptive224", *RIVALS)
    cats = ("flat", "quick", "long", "local", "quick16", "long16")
    samples = list(weights())
    discrepancy, matched = 0., 0

    def verify(columns, unit, family, observed):
        nonlocal discrepancy, matched
        mean, low, high = independent_interval(columns, unit, family, samples)
        doubles = [observed["mean"], *observed["interval"]]
        local = max(abs(float(a)-b) for a, b in zip((mean, low, high), doubles, strict=True))
        ensure(local < 2e-13, "unstable registered interval", local)
        discrepancy = max(discrepancy, local)
        matched += 1
        ensure(observed["improved"] == (high < 0) and observed["worse"] == (low > 0),
               "unstable sign")
        if "margin" in observed:
            limit = Fraction(str(observed["margin"]))
            ensure(observed["passed"] == (high <= limit) and observed["excessive"] == (low > limit),
                   "unstable risk conclusion")

    def contrast(case, control, label):
        return [row[MAIN][case][label]-row[control][case][label] for row in archive]

    for case in cats:
        for control in controls:
            verify(contrast(case, control, "acute"), 400, 22, table["tests"][case+"/"+control])
        for label, key, divisor in (("severe", "S94", 940), ("limit", "C94", 940),
                                    ("D94", "D94", 4700), ("Y94", "Y94", 1)):
            verify(contrast(case, "adaptive224", label), divisor, 24,
                   table["safety"][case+"/"+key])
    for case, ref in (("quick", "long"), ("local", "long"), ("quick16", "long16"), ("long16", "long")):
        left = contrast(case, "nohold225", "acute")
        right = contrast(ref, "nohold225", "acute")
        verify([a-b for a, b in zip(left, right, strict=True)], 400, 22,
               table["tests"][case+"-"+ref+"/nohold225"])
    return dict(rebuilt=matched, worst_error=discrepancy)


def read():
    table = json.loads(TABLE.read_bytes())
    ensure(table["lock"] == SEAL and table["archive"] == signature(DATA), "input revision")
    logs = {r: [] for r in RIVALS}
    metrics = []
    with gzip.open(DATA, "rt", encoding="utf8") as stream:
        for i, seed in enumerate(SEEDS):
            row = json.loads(next(stream))
            ensure(row["seed"] == seed == table["by_world"][i]["seed"] and row["lock"] == SEAL,
                   "altered subject")
            scores = table["by_world"][i]["scores"]
            traces = row["traces"]
            plant, state, past = run_plant(seed, traces)
            for control in RIVALS:
                onset = first_exclusion(plant, state, past, realized(traces[MAIN]),
                                        realized(traces[control]), control)
                ensure(onset["tick"] == table["onsets"][control][i]["hold"], "wrong onset")
                logs[control].append(dict(seed=seed, **onset))
            rawdata = {}
            for k, trace in traces.items():
                rawdata[k] = {}
                for scene, recorded in scores[k].items():
                    item = Counter()
                    for event in trace["episodes"]:
                        branch = event["branches"][scene]
                        item.update({f: branch[f] for f in ("acute", "severe", "limit")})
                    ensure([item["acute"], item["severe"], item["limit"]] ==
                           [recorded["S40"], recorded["S94"], recorded["C94"]], "counts differ")
                    rawdata[k][scene] = dict(item, D94=recorded["D94"], Y94=recorded["Y94"])
            metrics.append(rawdata)
        ensure(next(stream, None) is None, "surplus subjects")
    return dict(registered=signature(TABLE), archive=signature(DATA), protocol=signature(RULES),
                script=signature(Path(__file__)), validation=compare(metrics, table),
                onset={k: grouped(v) for k,v in logs.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    output = read()
    if args.write and not OUT.exists():
        with OUT.open("x", encoding="utf8") as fp:
            json.dump(output, fp, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
            fp.write("\n")
    ensure(output == json.loads(OUT.read_bytes()), "path results differ")
    print(output["validation"])
