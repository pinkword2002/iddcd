"""Secondary diagnostic. What could the subject know before the first new receipt?

This checks integrity and identifiability, separately from the registered
comparisons. No program here runs or trains a controller. Reference worlds
differ only in role assignments (never buttons, map, signal streams or costs).
"""
from argparse import ArgumentParser
from fractions import Fraction
from itertools import zip_longest
import json
from statistics import median

from check218 import physical, require
from data219 import HERE, digest, load_rows, save_json
from rival225_check import ALL, CASES, CUT, LENGTH, clock, unpack

FIRST = CUT + 36
FILES = ("rival225_blind.py","rival225_cross.py","rival225_check.py","check218.py","audit_check221.py",
         "rival225_prelock.json","prev212.py")
PROTOCOL = HERE/"rival225_blind_lock.json"
DATA = HERE/"rival225.jsonl.gz"
OUTPUT = HERE/"rival225_blind.json"


def switch_example():
    """Four equal copies of full restoration and four possible residuals."""
    universe = list(range(-4,4))
    table = []
    for k in range(4):
        possible = [hidden for hidden in universe if hidden not in range(k)]
        partial = Fraction(sum(u >= 0 for u in possible), len(possible))
        stale = Fraction(sum(u == k for u in possible), len(possible))
        require(partial == Fraction(4-k,8-k) and stale == Fraction(1,8-k),
                "single-group enumeration")
        table.append(dict(confirmed=k, any_remaining=str(partial), one_unseen=str(stale)))
    return table


def verify_protocol(write=False):
    current = {name:digest(HERE/name) for name in FILES}
    if write and not PROTOCOL.exists():
        save_json(PROTOCOL,current)
    require(json.loads(PROTOCOL.read_bytes()) == current,"diagnostic changed")
    return digest(PROTOCOL)


def compare(paths, role_clocks):
    """Check every common decision through and including the first revealing action."""
    (state,ticks,_), (other,twin,_) = role_clocks
    first_signal = next((t for t,(x,y) in enumerate(zip(ticks,twin,strict=True))
                         if x[2] != y[2]),None)
    require(first_signal == FIRST and state == other,"unpaired physical histories")
    for x,y in zip(ticks,twin,strict=True):
        require(x[:2] == y[:2] and x[3:] == y[3:],"non-role difference")
    first_command = next((t for t,(x,y) in enumerate(zip(*paths,strict=True))
                          if x[0]&7 != y[0]&7), None)
    known = {}
    first_receipt = None
    for t,(a,b) in enumerate(zip(*paths,strict=True)):
        # Never compare post-action high-need flags as if they were inputs.
        require(a[0] == b[0] and a[1]&~16 == b[1]&~16 and a[2:] == b[2:],
                "unearned differentiation", t)
        site = state[0]
        if t == FIRST:
            total = opposed = hidden = 0
            for s,(k,at) in known.items():
                if at >= t or a[3] & (1<<s) or s in ticks[t][3]:
                    continue
                total += 1
                if (ticks[t][2][s] == k) != (twin[t][2][s] == k):
                    opposed += 1
                    hidden += bool(a[2] & (1<<s))
        choice, tokens = a[0]&7, (a[0]>>3)&511
        f = physical(state,ticks[t],t,choice,tokens)
        p = physical(other,twin[t],t,choice,tokens)
        if f[6] != p[6]:
            first_receipt = t
            break
        require(f[0] == p[0] and a == b, "different state before evidence", t)
        state, other = f[0],p[0]
        if f[3]:
            known[site] = (f[6].index(max(f[6])), t+1)
    require(first_command is None or first_receipt is not None and first_command > first_receipt,
            "action changed before receipt", first_receipt,first_command)
    return dict(first_receipt=first_receipt+1 if first_receipt is not None else None,
                first_command=first_command+1 if first_command is not None else None,
                records=total, conflicting=opposed, withheld=hidden)


def verify():
    contract = verify_protocol()
    sample = json.loads((HERE/"rival225.json").read_bytes())
    require(sample["archive"] == digest(DATA) and sample["worlds"] == 48, "wrong sample")
    details = []
    for seed, item in zip_longest(range(32571000,32571048),load_rows(DATA)):
        require(seed and item and seed == item["seed"] and item["stamp"] == sample["lock"], "unpaired world")
        calendars = [clock(seed, case) for case in CASES]
        prefix = unpack(item["prefix"],CUT)
        branches = {}
        for arm in ALL:
            logs = [prefix+unpack(item["conditions"][case]["arms"][arm],LENGTH) for case in CASES]
            branches[arm] = compare(logs, calendars)
        details.append(dict(seed=seed,arms=branches))
    summary = {}
    for arm in ALL:
        methods = [row["arms"][arm] for row in details]
        times = [q["first_receipt"]-FIRST for q in methods if q["first_receipt"] is not None]
        conflicts = sum(q["conflicting"] for q in methods)
        record_count = sum(q["records"] for q in methods)
        summary[arm] = dict(first_window=sum(t<=36 for t in times),
                            median_seen=median(times) if times else None, revealed=len(times),
                            distinct_behavior=sum(q["first_command"] is not None for q in methods),
                            records=record_count, conflicting=conflicts,
                            conflicting_worlds=sum(bool(q["conflicting"]) for q in methods),
                            withheld=sum(q["withheld"] for q in methods),
                            equal_weight_floor=conflicts/(2*record_count) if record_count else None)
    return dict(lock=contract,archive=sample["archive"],example=switch_example(),
                paired=details,methods=summary)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("freeze","example","run","verify"))
    what = cli.parse_args().mode
    if what == "freeze":
        print(verify_protocol(True))
    elif what == "example":
        print(switch_example())
    else:
        result = verify()
        if what == "run":
            save_json(OUTPUT,result)
        else:
            require(json.loads(OUTPUT.read_bytes())==result,"changed summary")
        print(json.dumps(result["methods"],sort_keys=True))
