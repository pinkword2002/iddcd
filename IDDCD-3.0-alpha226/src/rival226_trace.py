"""Descriptive extension to item 4 of rival226_plan.md.

Registered during data collection before reading any held-out scores. Use every
path for both calendars. No extra simulation, candidate tuning or new tests.

* Measure elapsed decisions from the first latent split to the first differing
  intake. Also count paths without evidence in the first 12 decisions.
* Compare the first logged difference in two pairs, with identical prior
  packets and current local coverage. Distinguish immediate command differences
  from any subsequent command differences.
* Reconstruct the 24/6 rule at each decision from each arm's own past intakes.
  Count policies' disagreements with this reference and the invalid records
  each leaves unmasked when the reference would hide them. Count station-steps
  outside the local lens. Exclude disabled stations and cooldowns from the
  validity denominator. These are opportunities, not realized action effects.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import json
from statistics import median

from check218 import physical, require
from data219 import HERE, digest, load_rows, save_json
from rival225_check import CUT, LENGTH, Witnesses, unpack
from rival226_check import clock, CASES

MODELS = ("adaptive226", "mute226", "adaptive225", "anchor")
PAIRS = (("adaptive226","mute226"), ("anchor","timer"))
LOCK = HERE/"rival226_trace_lock.json"
REPORT = HERE/"rival226_trace.json"


def seal(create=False):
    sources = ("rival226_trace.py","rival226_lock.json","rival226_pre_lock.json",
               "rival226_check.py","rival225_check.py","check218.py","audit_check221.py","data219.py")
    expected = {k:digest(HERE/k) for k in sources}
    if create and not LOCK.exists():
        save_json(LOCK,expected)
    require(json.loads(LOCK.read_bytes()) == expected, "changed diagnostic")
    return digest(LOCK)


def inspect_calendar(prefix, actions, times, arm):
    state, ticks, _, _ = times
    timer = Witnesses("timer")
    counts, shadow = Counter(), []
    for i, ((entry,flags,mask,lens), tick) in enumerate(zip(prefix+actions, ticks, strict=True)):
        here = state[0]
        law, closed = tick[2:4]
        if i >= CUT:
            base = timer.mask(i) & ~lens
            shadow.append(base)
            counts["steps"] += 1
            counts["different_steps"] += base != mask
            counts["joint"] += (base & mask).bit_count()
            counts["union"] += (base | mask).bit_count()
            counts["extra_hidden"] += (mask & ~base).bit_count()
            if arm == "anchor":
                require(not mask & ~base, "anchor unexpectedly added a veto", i)
            allowed = base & ~mask
            counts["extra_open"] += allowed.bit_count()
            while allowed:
                bit = allowed & -allowed
                allowed ^= bit
                station = bit.bit_length()-1
                if station in closed or state[2][station] > i:
                    continue
                wrong = timer.records[station][0] != law[station]
                counts["available"] += 1
                counts["wrong"] += wrong
        state, _, high, hit, *_ = physical(state,tick,i,entry&7,(entry >> 3)&511)
        require(flags >> 4 == high + 2*hit, "physical drift",i)
        if hit:
            timer.delivery(i+1,here,law[here])
    require(counts["steps"] == LENGTH and
            counts["union"] == counts["joint"] + counts["extra_open"] + counts["extra_hidden"],
            "station accounting")
    return counts,shadow


def first_difference(a,b,shadow):
    out = Counter(paths=1)
    diffs = [k for k,(x,y) in enumerate(zip(a,b,strict=True)) if x != y]
    if not diffs:
        return out
    out["different"] += 1
    k = diffs[0]
    x, y = a[k], b[k]
    if x[2] == y[2] or x[3] != y[3]:
        return out
    out["matched_history"] += 1
    left, right = ((z[2]^shadow[k]).bit_count() for z in (x,y))
    out["closer"] += left < right
    out["tie"] += left == right
    out["farther"] += left > right
    out["immediate"] += (x[0]&7) != (y[0]&7)
    out["eventual"] += any((a[j][0]&7) != (b[j][0]&7) for j in diffs)
    return out


def collect():
    tag = seal()
    archive = HERE/"rival226.jsonl.gz"
    main = json.loads((HERE/"rival226.json").read_bytes())
    require(digest(archive) == main["archive"] and digest(HERE/"rival226_lock.json") == main["stamp"],
            "changed evidence")
    days, totals, first = defaultdict(list), defaultdict(Counter), defaultdict(Counter)
    for i, (row,details) in enumerate(zip(load_rows(archive),main["details"],strict=True)):
        require(row["seed"] == details["seed"] == 32671000+i and row["seal"] == main["stamp"],
                "mismatched sample")
        prefix = unpack(row["prefix"],CUT)
        for case in CASES:
            times = clock(row["seed"],case)
            branch = row["branches"][case]
            require(branch["calendar"] == times[2],"calendar mismatch")
            paths = {k:unpack(branch["logs"][k],LENGTH) for k in (*MODELS,"timer")}
            for name in MODELS:
                count, shadow = inspect_calendar(prefix,paths[name],times,name)
                for key in ("both",case):
                    totals[key,name].update(count)
                for left,right in PAIRS:
                    if left == name:
                        diff = first_difference(paths[left],paths[right],shadow)
                        for key in ("both",case):
                            first[key,name].update(diff)
        for name,step in details["reveal"].items():
            days.setdefault(name, [])
            if step is not None:
                require(step > times[3], "early receipt")
                days[name].append(step-times[3])
    require(i+1 == main["worlds"] == 112,"missing world")
    delay = {name:dict(seen=len(v), median=median(v) if v else None,
                       unseen_in_12=112-sum(d<=12 for d in v)) for name,v in days.items()}
    result = {}
    for key in ("both", *CASES):
        items = main["movement"][key]["mute226"]
        q = first[key,"adaptive226"]
        require(q["matched_history"] == items["shared"] and
                all(q[z]==items[z] for z in ("closer","tie","farther")), "distance mismatch")
        anchor = first[key,"anchor"]
        require(anchor["farther"] == anchor["matched_history"], "timer reference mismatch")
        result[key] = dict(shadow={name:dict(totals[key,name]) for name in MODELS},
                           first={name:dict(first[key,name]) for name,_ in PAIRS})
    return dict(seal=tag,archive=main["archive"],delay=delay,cases=result)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("freeze","run","verify"))
    mode = cli.parse_args().action
    if mode == "freeze":
        print(seal(True))
    else:
        value = collect()
        if mode == "run":
            save_json(REPORT,value)
        else:
            require(value == json.loads(REPORT.read_bytes()), "diagnostic changed")
        print("matched decisions, observation delays and own-history masks verified")
