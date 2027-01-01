"""Late-locked sensitivity analysis on the original, unmodified duration paths."""
import argparse
import gzip
import json
from base64 import b64decode
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256, file_digest
from math import fsum
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct

from hazard226 import Empirical, CAP

HERE = Path(__file__).resolve().parent
STAMP = HERE / "hazard226_lock.json"
REPORT = HERE / "hazard226.json"
PRIOR_LOCK = "df714fed42278a8d76cb18b09dbde99aa9db436a23f327792d80447ef05a7145"
CUT, END, N = 1024, 3712, 3904
AGES = (0, 8, 24, 48)
HORIZONS = (1, 8, 24, 48, 96)
GROUPS = ("start", "later")
REPS, DRAW = 50000, 32639992
WIRE, ALARM = Struct("<HBI"), Struct("<HHH8B15d")


def check(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def digest(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


@dataclass(frozen=True)
class Forecast:
    at: int
    site: int
    start: int
    last: int
    old: int
    changed: int
    familiar: bool
    mixed: bool
    aligned: bool
    empirical: tuple

    @property
    def age(self):
        return self.at-self.start


def receipts(initial_site, ticks, prefix, actions):
    """Evaluator projects archived actions onto successes, after validating hit bits."""
    s = initial_site
    i = 0
    for encoded, expected in ((prefix, CUT), (actions, N-CUT)):
        raw = b64decode(encoded, validate=True)
        check(len(raw) == WIRE.size*expected, "incomplete action stream")
        for packed, flags, _ in WIRE.iter_unpack(raw):
            roads, buttons, roles, off = ticks[i][:4]
            cmd = packed & 7
            check(cmd <= 6, "unknown action")
            hit = cmd == buttons[s] and s not in off
            check(hit == bool(flags & 32), "inconsistent receipt")
            yield (s, roles[s]) if hit else None
            if 1 <= cmd <= 3:
                s = roads[s][cmd-1]
            i += 1


def forecast(stream):
    """No seed, tested forecasts, action flags, calendar, or future receipts supplied."""
    actor = Empirical()
    frozen = {}
    visits = defaultdict(list)
    for t, intake in enumerate(stream, 1):
        if intake is not None:
            site, role = intake
            visits[site].append((t, role))
        if t > END:            # trailing observations for diagnostic bounds only
            continue
        actor.tick(intake)
        if t <= CUT:
            continue
        for s, ep in actor.active.items():
            if ep.start > CUT and t-ep.start in AGES:
                probs = actor.predict(s, HORIZONS)
                frozen[t, s] = Forecast(t, s, ep.start, ep.last, ep.old, ep.changed,
                                        ep.familiar, ep.mixed, ep.aligned, probs)
    return frozen, visits, dict(closed=actor.closed, right=actor.right, silent=actor.silent)


def align(frozen, encoded):
    """Join *already issued* forecasts to the archived comparator with exact keys."""
    other = {}
    for t, b, c, s, old, alt, strong, mixed, _, _, age, *values in ALARM.iter_unpack(
            b64decode(encoded, validate=True)):
        key = (t, s)
        check(key in frozen and key not in other, "unknown or duplicated alarm")
        f = frozen[key]
        check((b, c, old, alt, strong, mixed, age) ==
              (f.start, f.last, f.old, f.changed, f.familiar, f.mixed, f.age),
              "inconsistent clock or anchor")
        other[key] = tuple(values[:len(HORIZONS)])
        for p in (f.empirical, other[key]):
            check(all(0. <= x <= 1. for x in p) and tuple(sorted(p, reverse=True)) == p,
                  "invalid survival function")
    check(other.keys() == frozen.keys(), "missing archived forecasts")
    return other


def observed(visits, start, old):
    """First confirmed return and all impossible dates before it."""
    forbidden = set()
    for t, role in visits:
        if t <= start:
            continue
        if t > start+CAP:
            break
        if role == old:
            return t-start, forbidden
        forbidden.add(t-start)
    return CAP+1, forbidden


def limits(points, seen, forbidden):
    """Receipt-only outer identification region, with one T shared by all points.

    A point is (age+h, learned, empirical). The loss difference changes by
    2*(empirical-learned) as T passes a point's threshold.
    """
    steps = defaultdict(float)
    for threshold, p, q in points:
        steps[threshold] += 2*(q-p)
    value = fsum(p*p-q*q for _, p, q in points)
    lo, hi = float("inf"), -float("inf")
    for t in range(1, seen+1):
        if t not in forbidden:
            lo = min(lo, value)
            hi = max(hi, value)
        value += steps.get(t, 0.)
    check(lo <= hi, "empty set of possible first returns")
    return lo, hi


def evaluate(frozen, other, visits, ticks, origin, cases):
    """Truth enters only here. Assign one physical endpoint to each spell."""
    spells = defaultdict(list)
    for f in frozen.values():
        spells[f.site, f.start].append(f)
    counts = Counter(starts=len(spells), queries=len(frozen))
    losses = defaultdict(list)
    intervals = defaultdict(list)
    detail = defaultdict(Counter)
    for (s, b), rows in spells.items():
        ep = rows[0]
        check(ep.age == 0, "missing onset")
        old = ep.old
        path = [ticks[b+i-1][2][s] for i in range(CAP+1)]
        check(path[0] == ep.changed != old, "bad change")
        real = path.index(old) if old in path else CAP+1
        home = path.index(origin[s]) if origin[s] in path else CAP+1
        seen, forbidden = observed(visits[s], b, old)
        last = max(forbidden, default=0)
        check(1 <= real <= seen and real not in forbidden, "impossible recovery")
        first_possible = next(i for i in range(1, seen+1) if i not in forbidden)
        off = old != origin[s]
        relapse = cases[(b-1-CUT)//224][0] == "relapse"
        again = real <= CAP and any(x != old for x in path[real+1:])
        counts.update(physical=real <= CAP, confirmed=seen <= CAP,
                      missed=real < seen and seen > CAP, late=real < seen <= CAP,
                      unobserved=last == 0 and seen > CAP, violations=last >= real,
                      off_anchor=off, at_home=home == 0, personal_proxy_errors=ep.aligned == off,
                      ambiguous_time=seen-len(forbidden) > 1,
                      relapsed=again, relapse_block=relapse,
                      violations_in_relapse_block=relapse and last >= real,
                      violations_off_anchor=off and last >= real)
        points = defaultdict(list)
        for f in rows:
            group = "later" if f.age else "start"
            p = other[f.at, s]
            q = f.empirical
            triplets = [(f.age+h, x, z) for h, x, z in zip(HORIZONS, p, q, strict=True)]
            points[group].extend(triplets)
            loss_p = fmean((x-(v < real))**2 for v, x, z in triplets)
            loss_q = fmean((z-(v < real))**2 for v, x, z in triplets)
            losses[group].append((loss_p, loss_q))
            measure = dict(n=1, labels=len(triplets), learned=loss_p, empirical=loss_q,
                           violations=int(not f.age and last >= real),
                           lower_broken=real <= f.last-b, hidden_return=real <= f.age,
                           hidden_then_changed=real <= f.age and path[f.age] != old,
                           ambiguous=sum(first_possible <= v < seen for v, _, _ in triplets),
                           false_forced_survival=sum(real <= v <= last for v, _, _ in triplets),
                           anchor_flips=sum((v < real) != (v < home) for v, _, _ in triplets),
                           state_flips=sum((v < real) != (path[v] != old) for v, _, _ in triplets))
            for label in (group, group+(".off_anchor" if off else ".anchor"),
                          group+(".relapse" if relapse else ".other"),
                          group+(".rechanged" if again else ".no_rechange")):
                detail[label].update(measure)
        for group, pts in points.items():
            intervals[group].append(limits(pts, seen, forbidden))
    stats = {}
    for g, values in losses.items():
        n = len(values)
        a, b = map(fmean, zip(*values, strict=True))
        bounds = [fsum(col)/(n*len(HORIZONS)) for col in zip(*intervals[g], strict=True)]
        check(bounds[0]-1e-12 <= a-b <= bounds[1]+1e-12, "physical score outside logical bounds")
        stats[g] = dict(n=n, learned=a, empirical=b, delta=a-b, bounds=bounds)
    return counts, stats, detail


def score(seed, data):
    # Imported solely for the evaluator's reconstruction and retrospective labels.
    from calendar226 import numeric, factors
    root, ticks, sig, origin = numeric(seed)
    check(sig == data["calendar"] and len(ticks) == N, "wrong duration calendar")
    frozen, visits, training = forecast(receipts(root[0], ticks, data["prefix"], data["actions"]))
    other = align(frozen, data["alarms"])
    counts, groups, detail = evaluate(frozen, other, visits, ticks, origin, factors(seed))
    stamp = sha256(encode([[t, s, *f.empirical] for (t, s), f in sorted(frozen.items())]))
    row = dict(seed=seed, groups=groups, counts=counts, training=training, issued=stamp.hexdigest())
    return row, detail


def infer(rows, group, reps=REPS):
    pairs = [r["groups"][group] for r in rows if group in r["groups"]]
    n = len(pairs)
    check(n > 0, "no eligible worlds")
    delta = [z["delta"] for z in pairs]
    result = dict(worlds=n, excluded=[r["seed"] for r in rows if group not in r["groups"]],
                  queries=sum(z["n"] for z in pairs), learned=fmean(z["learned"] for z in pairs),
                  empirical=fmean(z["empirical"] for z in pairs), mean=fmean(delta),
                  lower=sum(d < 0 for d in delta), equal=delta.count(0), higher=sum(d > 0 for d in delta),
                  bounds=[fmean(z["bounds"][i] for z in pairs) for i in range(2)])
    if reps:
        check(reps >= 2, "not enough resamples")
        rng = Random(DRAW)
        draws = sorted(fsum(delta[rng.randrange(n)] for _ in range(n))/n for _ in range(reps))

        def quantile(p):
            u = (reps-1)*p
            i = int(u)
            return draws[i]+(u-i)*(draws[i+1]-draws[i])

        tail = .025/len(GROUPS)
        lo, hi = quantile(tail), quantile(1-tail)
        result.update(reps=reps, seed=DRAW, family=len(GROUPS), interval=[lo, hi],
                      favored="learned" if hi < 0 else "empirical" if lo > 0 else "inconclusive")
    return result


def summarize(records, *, dev=False):
    rows, total, training = [], Counter(), Counter()
    detail = defaultdict(Counter)
    for spec, data in records:
        row, cells = score(spec[0], data)
        rows.append(row)
        total.update(row["counts"])
        training.update(row["training"])
        for label, cell in cells.items():
            detail[label].update(cell)
    check(len(set(r["seed"] for r in rows)) == len(rows), "duplicate world")
    check(total["physical"] == total["confirmed"]+total["missed"], "endpoint totals")
    for cell in detail.values():
        for method in ("learned", "empirical"):
            cell[method] /= cell["n"]              # pooled query-level description only
        cell["delta"] = cell["learned"]-cell["empirical"]
    forecast = {g:infer(rows, g, 0 if dev else REPS) for g in GROUPS}
    check(total["queries"] == sum(v["queries"] for v in forecast.values()), "incomplete forecasts")
    check(total["starts"] == forecast["start"]["queries"], "onset count")
    return dict(worlds=len(rows), counts=total, training=training, forecast=forecast,
                pooled=detail, rows=rows)


def plan():
    """Read only the pre-existing design and file seals. No outcomes."""
    p = HERE/"duration226_lock.json"
    check(digest(p) == PRIOR_LOCK, "wrong primary lock")
    primary = json.loads(p.read_bytes())
    for name, expected in primary["files"].items():
        check(digest(HERE/name) == expected, "primary contract changed: "+name)
    a = primary["design"]
    check((a["ages"], a["alarms"], a["cut"], a["end"], a["steps"], a["block"],
           a["draw"], a["reps"], a["scores"][0]) ==
          (list(AGES), list(HORIZONS), CUT, END, N, 224, DRAW, REPS, "learned"), "primary design")
    check(CAP == max(AGES)+max(HORIZONS) and END+CAP <= N, "incomplete outcome window")
    rng = Random("226/interval/unknown/paired")
    specs = [[s, ("SS", "SL", "LS", "LL")[s%4], rng.getrandbits(64)]
             for s in range(32630000, 32630192)]
    check(a["rows"] == specs, "world or agent identities")
    return specs


def seal(freeze=False):
    sources = ("hazard226.py", "hazard226_study.py", "hazard226.md", "test_hazard226.py")
    base = dict(scope="post-primary-lock sensitivity only", started_utc="2026-12-31T17:06:00+00:00",
                primary=PRIOR_LOCK, development=[32600200, 32600201, 32600202, 32600203],
                development_scores_seen=True, groups=list(GROUPS), reps=REPS, seed=DRAW,
                sign="learned - empirical", files={name:digest(HERE/name) for name in sources})
    if freeze:
        check(not STAMP.exists(), "supplement already locked")
        dev_hashes = {str(s):digest(HERE/".runtime"/f"life{s}.json") for s in base["development"]}
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with STAMP.open("xb") as dest:
            dest.write(encode(dict(**base, frozen_utc=now, development_files=dev_hashes)))
    frozen = json.loads(STAMP.read_bytes())
    locked_at = frozen.pop("frozen_utc")
    dev_hashes = frozen.pop("development_files")
    check(frozen == base and datetime.fromisoformat(locked_at) > datetime.fromisoformat(base["started_utc"])
          and set(dev_hashes) == set(map(str, base["development"])), "supplement contract changed")
    return digest(STAMP)


def development():
    for s in range(32600200, 32600204):
        spec, data = json.loads((HERE/".runtime"/f"life{s}.json").read_bytes())
        check(spec == [s, ("SS", "SL", "LS", "LL")[s%4], s+7], "wrong development path")
        yield spec, data


def formal(path, specs):
    with gzip.open(path, "rb") as src:
        for expected, line in zip(specs, src, strict=True):
            entry = json.loads(line)
            check(entry["spec"] == expected and entry["seal"] == PRIOR_LOCK, "wrong primary row")
            yield expected, entry["result"]


def compare(result, original):
    """The original report is used solely as an independent checksum after scoring."""
    check(original["worlds"] == result["worlds"] and original["archive"] == result["archive"]
          and original["lock"] == PRIOR_LOCK, "primary report identity")
    for key in ("starts", "queries", "physical", "confirmed", "missed", "unobserved", "late", "violations"):
        check(result["counts"][key] == original["counts"][key], "count disagreement: "+key)
    for g, ans in result["forecast"].items():
        match = original["forecast"][g]
        check(ans["worlds"] == match["n"] and abs(ans["learned"]-match["mean"]["learned"]) < 1e-13,
              "primary score disagreement: "+g)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    options = cli.add_mutually_exclusive_group()
    options.add_argument("--dev", action="store_true", help="four development paths, no inference")
    options.add_argument("--freeze", action="store_true", help="write independent supplement lock once")
    options.add_argument("--write", action="store_true", help="write after checking primary duration226.json")
    args = cli.parse_args()
    specs = plan()
    if args.dev:
        ans = summarize(development(), dev=True)
        print(encode({k:ans[k] for k in ("forecast", "counts", "training")}).decode())
        return
    lock = seal(args.freeze)
    if args.freeze:
        print(STAMP.name, lock)
        return
    path = HERE/"duration226.jsonl.gz"
    archive = digest(path)
    report = summarize(formal(path, specs))
    check(digest(path) == archive and seal() == lock, "inputs changed during evaluation")
    report.update(lock=lock, primary_lock=PRIOR_LOCK, archive=archive,
                  scope="post-primary-lock sensitivity only", sign="learned - empirical")
    compare(report, json.loads((HERE/"duration226.json").read_bytes()))
    if args.write and not REPORT.exists():
        with REPORT.open("xb") as dest:
            dest.write(encode(report))
    check(REPORT.read_bytes() == encode(report), "supplementary results differ")
    print(encode(report["forecast"]).decode(), REPORT.name, digest(REPORT))


if __name__ == "__main__":
    main()
