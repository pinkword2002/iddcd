"""Post-plan, pre-run diagnostic. Read-only synthetic ledgers and exact counterexample."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
import gzip
import json
from pathlib import Path
from statistics import fmean

import audit224_check as reader
from audit_check221 import ensure, matching, signature
from data219 import save_json

HOME = Path(__file__).resolve().parent
LOCK, OUTPUT = "audit224_scope_lock.json", "audit224_scope.json"
FILES = ("audit224_scope_plan.md", "audit224_scope.py", "test_audit224_scope.py",
         "audit224_protocol.json", "audit224_check.py", "audit_check221.py", "data219.py")


def example():
    """Exhaust all assignments. The reserve has no effect when the main proposal is off."""
    cost = {"00": F(1, 10), "01": F(1, 10), "10": F(5, 10), "11": F(3, 10)}
    base = F(4, 10)
    p = F(1, 4)
    team = both = dropped = filtered = 0
    for z in cost:
        contrast = (int(z == "11")-int(z == "00"))*(base-cost[z])/p
        synergy = (1 if z[0] == z[1] else -1)*(base-cost[z])/p
        team += p*contrast
        both += p*synergy
        if z[0] == "1":
            dropped += p*contrast
            filtered += p*synergy
    ensure(team == cost["00"]-cost["11"] < 0 < dropped and both == filtered > 0, "sign reversal")
    return dict(unconditional_team=str(team), unconditional_joint=str(both),
                selective_team_unscaled=str(dropped), selective_joint_unscaled=str(filtered),
                retained_mass="1/2")


def comparison(rows):
    """Exact comparison. In a receipt (truth, signs), each sign is a binary disposition."""
    retain, pause, observed = 0, 0, F()
    for y, signs in rows:
        ensure(y in (0, 1) and len(signs) > 0 and all(s in (0, 1) for s in signs), "invalid row")
        retain += 100*y
        pause += 47
        observed += F(sum(47 if s else 100*y for s in signs), len(signs))
    return dict(keep=retain/100, stop=pause/100, observed=float(observed/100),
                gain=float((retain+pause-2*observed)/100), strictly_better=observed<min(retain, pause))


def one_world(seed, scene, initial, cards, paths, summary):
    full, off = [paths[k]["scenes"][scene] for k in ("full", "restrict")]
    world, state, prefix = initial
    actions, _ = reader.reconstruct(world, scene, full, state, prefix)
    rows = []
    for t, _, x, y in reader.examples(prefix+actions):
        if t <= 1024:
            continue
        signs = [q["sign"] for q in cards if reader.covers(q["tests"], x)]
        if signs:
            rows.append((y, signs))
    scores = comparison(rows)
    check = reader.diagnose(seed, [c["uid"] for c in cards], paths, scene, Counter())
    matching(check, summary)
    matching([len(rows), scores["gain"]], [check["receipts"], check["gain"]])
    t = check["first_action_change"]
    changed = t+1025 if t is not None else None
    first_vote = full["ballots"][0][0] if full["ballots"] else None
    prior = changed is not None and (first_vote is None or changed < first_vote)
    physical = next((i for i, (u, v) in enumerate(zip(full["actions"], off["actions"], strict=True), 1025)
                     if u % 4096 != v % 4096), None)
    return dict(seed=seed, scene=scene, n=len(rows), loss=scores, S_steps=check["S_steps"],
                command=changed, vote=first_vote, physical=physical, command_before_vote=prior)


def summary(data):
    best = [q for q in data if q["loss"]["strictly_better"]]
    moved = [q for q in data if q["command"] is not None]
    n = sum(q["n"] for q in data)
    return dict(n=len(data), coverage=n, beats=len(best),
                lower=sum(q["S_steps"]<0 for q in best), equal=sum(q["S_steps"]==0 for q in best),
                higher=sum(q["S_steps"]>0 for q in best), commands=len(moved),
                early=sum(q["command_before_vote"] for q in moved),
                earlier_or_only_token_change=sum(q["physical"] != q["command"] for q in data),
                pooled_loss={k: fmean(q["loss"][k] for q in data)*len(data)/n if n else None
                             for k in ("keep", "stop", "observed")})


def produce(path):
    report = json.loads((path/"audit224.json").read_bytes())
    reader.verify_locks(report)
    archive = path/"audit224.jsonl.gz"
    matching(report["sha256"], signature(archive))
    proposed = iter(report["results"]["diagnosis"])
    rows = []
    with gzip.open(archive, "rt", encoding="utf8") as f:
        for seed in reader.WORLDS:
            row, other = json.loads(next(f)), json.loads(next(f))
            ensure(row["seed"] == other["seed"] == seed and other["arm"] == "previous"
                   and row["arm"] == "full", "wrong data order")
            w = reader.calendar(seed)
            prefix, state = reader.reconstruct(w, "prefix", row["train"], w.root, [])
            cards = reader.evidence(row["cards"], prefix)
            matching([q["uid"] for q in cards], row["selected"])
            for scene in reader.TESTS:
                rows.append(one_world(seed, scene, (w, state, prefix), cards, row["forks"], next(proposed)))
        ensure(next(f, None) is None and next(proposed, None) is None, "unexpected tail")
    return dict(source=signature(archive), lock=signature(HOME/LOCK), algebra=example(), observations=rows,
                summary={s: summary([q for q in rows if q["scene"] == s]) for s in reader.TESTS})


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--root", type=Path, default=HOME)
    flag = cli.add_mutually_exclusive_group()
    flag.add_argument("--lock", action="store_true")
    flag.add_argument("--write", action="store_true")
    args = cli.parse_args()
    lock = {f: signature(HOME/f) for f in FILES}
    if args.lock:
        ensure(not (HOME/LOCK).exists(), "existing diagnostic lock")
        save_json(HOME/LOCK, lock)
    else:
        matching(lock, json.loads((HOME/LOCK).read_bytes()))
        data = produce(args.root)
        output = args.root/OUTPUT
        if args.write:
            ensure(not output.exists(), "existing diagnostic")
            save_json(output, data)
        else:
            matching(data, json.loads(output.read_bytes()))
        print(data["summary"])
