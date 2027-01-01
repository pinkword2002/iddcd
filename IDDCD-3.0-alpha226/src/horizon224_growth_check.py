"""Independent replay of G study accounts, plus recorded lineage and ceiling tests."""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from itertools import zip_longest
import json
from statistics import fmean

from calibrate221 import calendar
from check218 import require
from data219 import digest, load_rows, save_json
import horizon224 as h
from horizon224_check import close, physics
import horizon224_growth as g
from stats220 import paired, resamples

TICKS = (48,96,192)
NAMES = ("free","pause","child")
BOOT = 62419011
EPS = 1e-10


def births(items):
    ids = [i for i,_,_ in items]
    require(ids == sorted(set(ids)), "unexpected ordering")
    for i,kind,parents in items:
        require(kind in ("fused","differentiated") and len(set(parents))==len(parents) and
                len(parents) == (2 if kind=="fused" else 1) and
                all(0<parent<i for parent in parents), "malformed parent record")


def flags(path, arm, parent, children):
    track = [parent] + ([] if arm=="pause" else children)
    require(path["tracked"] == track, "misidentified cohort")
    rights = b64decode(path["rights"],validate=True)
    n = len(track)
    require(len(rights) == 192*n and all(0<=m<32 and
            (not m or m&1) and (not m&8 or m&4) and (not m&4 or m&2) for m in rights),
            "invalid permission")
    masks = {i:list(rights[j::n]) for j,i in enumerate(track)}
    for i,record in masks.items():
        require(0 not in record or not any(record[record.index(0):]), "resurrected ID")
    if arm == "pause":
        require(not any(m&16 for m in masks[parent][:95]), "early G")
    status = path["status"]
    require([j for j,_ in status]==[0,96,192],"absent survival")
    for j,snapshot in status:
        require(len(snapshot)==n and all(k in (0,1,2) for k in snapshot), "invalid status")
        if j != 192:
            require([bool(q) for q in snapshot] == [bool(masks[i][j]) for i in track],
                    "node retention mismatch")
        else:
            require(all(not k or masks[i][-1] for i,k in zip(track,snapshot,strict=True)),
                    "impossible final presence")
    nom, exposed, found = set(),set(),set()
    scored = dict(path["classified"])
    invites = path["openings"]
    require([item[0] for item in path["classified"]] ==
            [item[0] for item in invites if item[0]<=181], "missing score")
    last = -11
    for start,ids,z in invites:
        require(last+12<=start<=192 and len(ids)==len(z)==len(set(ids)) and len(ids) in (1,2)
                and all(type(b) is bool for b in z),"opening clock")
        last = start
        if start<=181:
            require(len(scored[start])==len(ids) and all(v in (None,0,1) for v in scored[start]),
                    "invalid witness")
        for j,uid in enumerate(ids):
            if uid not in masks:
                continue
            mask = masks[uid][start-1]
            require(mask&4 and bool(mask&8)==z[j],"inconsistent grant",uid)
            nom.add(uid)
            if start<=181 and scored[start][j]==1:
                found.add(uid)
    exposed.update(uid for uid,m in masks.items() if any(k&8 for k in m))
    require(all(i==parent or i in nom for i in exposed), "unassigned child vote")
    if arm == "child":
        require(not set(children)&(nom|exposed), "start-of-study children allowed to vote")
    return masks,nom,exposed,found


def observed(record, spec, counts):
    seed,scene,stream = spec
    require((record["seed"],record["scene"],record["stream"]) == spec,"wrong setting")
    trigger = record["trigger"]
    stop = trigger["at"] if trigger else 2048
    require(1024<stop<=2048 and (not trigger or stop%48==0), "trigger time")
    scan = record["scan"]
    require([x[0] for x in scan] == list(range(1056,stop+1,48)) and
            all(not items for _,items in scan[:-1]) and bool(trigger)==bool(scan[-1][1]),
            "first birth sampling")
    prefix = h.unpack(record["prefix"],stop)
    initial,ticks,*_ = calendar(seed,scene,2240)
    pre,_ = physics(prefix,initial,ticks,0,[])
    counts["prefix_steps"] += stop
    n = stop+(577 if trigger else 0)
    require(sum(record["routes"].get(k,0) for k in ("familiar","normal","direct")) == n,
            "wrong route coverage")
    counts["executed"] += n
    if not trigger:
        counts["no_trigger"] += 1
        return None
    counts["triggered"] += 1
    counts["trigger_"+scene] += 1
    first = scan[-1][1]
    births(first)
    parent = min(first[0][-1])
    children = [i for i,_,parents in first if parent in parents]
    require(trigger["parent"]==parent and trigger["children"]==children,"incorrect parent")
    counts[first[0][1]] += 1
    counts["newborns"] += len(children)
    arms = trigger["paths"]
    require(set(arms)==set(NAMES),"arm missing")
    actions, costs, severe = {}, {}, {}
    for name,q in arms.items():
        log = h.unpack(q["log"],192)
        states,losses = physics(log,pre[-1],ticks,stop,prefix[-31:])
        actions[name] = [m&7 for m,_,_ in log]
        costs[name] = [fmean(losses[:j]) for j in TICKS]
        require(all(close(x,y) for x,y in zip(costs[name],q["means"],strict=True)),
                "bad cost replay")
        severe[name] = sum(max(s[1])>=.75 for s in states[1:])
        events = q["events"]
        require([at for at,_ in events] == list(range(stop,stop+193,48)), "bad event clock")
        for at,slots in events:
            births(slots)
            if name == "pause" and at<stop+96:
                require(not any(parent in item[-1] for item in slots),"G violation")
        masks, nom, exposed, witnessed = flags(q,name,parent,children)
        if name != "pause":
            require(events[0][1]==first and all(x==1 for x in q["status"][0][1][1:]),
                    "unequal newborns or unearned vote")
        if name == "free":
            counts["nominated"] += len(set(children)&nom)
            counts["decided"] += len(set(children)&exposed)
            counts["witnesses"] += len(set(children)&witnessed)
            counts["ever_P"] += sum(any(m&4 for m in masks[i]) for i in children)
            has_d = bool(set(children)&exposed)
            counts["paths_with_D"] += int(has_d)
            counts["paths_with_nomination"] += int(bool(set(children)&nom))
            for j,items in q["status"][1:]:
                counts[f"present_{j}"] += sum(x>0 for x in items[1:])
                counts[f"live_{j}"] += items[1:].count(2)
        if name == "pause":
            before = Counter((kind,tuple(ids)) for _,kind,ids in first)
            extra = Counter((kind,tuple(ids)) for _,kind,ids in events[0][1])-before
            counts["other_parent"] += int(bool(extra))
            counts["resumed_birth"] += int(any(parent in tx[-1] for _,slots in events[2:] for tx in slots))
            counts["parent_retained_96"] += int(q["status"][1][1][0]>0)
    results = {}
    for name in NAMES[1:]:
        changed = [j+1 for j,(a,b) in enumerate(zip(actions["free"],actions[name],strict=True)) if a!=b]
        counts[name+"_actions"] += int(bool(changed))
        counts[name+"_before_97"] += int(bool(changed) and changed[0]<=96)
        delta = [a-b for a,b in zip(costs[name],costs["free"],strict=True)]
        results[name] = dict(benefit=delta,severe=severe[name]-severe["free"],
                             first=changed[0] if changed else None)
    counts["pause_without_vote"] += int(bool(results["pause"]["first"]) and not has_d)
    counts["child_without_vote"] += int(bool(results["child"]["first"]) and not has_d)
    counts["pause_without_child_action"] += int(bool(results["pause"]["first"]) and
                                               not results["child"]["first"])
    return results


def analyze():
    lock = g.lock()
    counts, times, by_seed = Counter(), [], {}
    examples = {}
    for spec,row in zip_longest(g.specs(),load_rows(g.ARCHIVE)):
        require(spec and row and row["lock"]==lock,"wrong record")
        out = observed(row,spec,counts)
        by_seed.setdefault(spec[0],[]).append(out)
        if out:
            times.append(row["trigger"]["at"])
            for key,q in out.items():
                if q["first"]:
                    examples.setdefault(key,dict(seed=spec[0],scene=spec[1],at=times[-1],data=q))
    require(len(by_seed)==48 and all(len(x)==2 for x in by_seed.values()) and
            counts["triggered"]+counts["no_trigger"]==96, "world balance")
    valid = [q for block in by_seed.values() for q in block if q]
    summary = {}
    for arm in NAMES[1:]:
        # Cost under restriction minus normal cost. Positive is useful permission.
        vector = [fmean(x[arm]["benefit"][-1] if x else 0. for x in block)
                  for block in by_seed.values()]
        ci = paired(vector,resamples(48,BOOT,50000),2,strict=True)
        delta = [x[arm]["benefit"][-1] for x in valid]
        summary[arm] = dict(eligible=len(valid),
                  mean=[fmean(q[arm]["benefit"][j] for q in valid) for j in range(3)] if valid else None,
                  helped=sum(v>EPS for v in delta),hurt=sum(v< -EPS for v in delta),
                  tied=sum(abs(v)<=EPS for v in delta),
                  severe_steps=sum(q[arm]["severe"] for q in valid),
                  unconditional=ci["mean"],interval=ci["interval"],
                  clear_improvement=ci["interval"][0]>0,clear_harm=ci["interval"][1]<0)
    return dict(lock=lock,archive=digest(g.ARCHIVE),worlds=len(by_seed),scenes=96,counts=counts,
                first_time=[min(times),max(times)] if times else None,
                covered_worlds=sum(any(q) for q in by_seed.values()),summary=summary,examples=examples)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--test",action="store_true")
    mode.add_argument("--write",action="store_true")
    opts = cli.parse_args()
    if opts.test:
        for i,scene in enumerate(g.SCENES):
            row, = load_rows(g.FOLDER/f"dev{i}.gz")
            counts = Counter()
            observed(row,(62419910+i,scene,1624+i),counts)
            print(counts)
    else:
        result = analyze()
        if opts.write:
            save_json(g.REPORT,result)
        else:
            require(result==json.loads(g.REPORT.read_bytes()),"inconsistent report")
        print(digest(g.REPORT),result["summary"])
