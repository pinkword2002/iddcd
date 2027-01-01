"""Supplementary first-disagreement diagnostic. No parameters or tests.

For the age gate versus its no-direction ablation, track each matched trajectory
to the first distinct record mask. Evaluate stale records at that exact tick
against withheld truth, never visible to the policy. Then count whether commands
diverge and how much severe time changes at 12, 48, 192 and the remaining horizon.
Only complete fixed horizons enter that summary. These are descriptive contrasts
of entire policies, not a causal estimate for a single rule or selected tick.
"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from struct import iter_unpack
import json

from check218 import physical,require
from data219 import HERE,digest,jsonline,load_rows,save_json
from physical221 import decode
from rival224_check import R,F,T,CUT,LABELS,clock

LENGTHS = (12,48,192)


def signed(mask_a,mask_b,role_at,old):
    """A minus B, 47 per withheld record and 100 per incorrect retained use."""
    changes = []
    for site in range(20):
        x = (mask_a >> site)&1
        y = (mask_b >> site)&1
        if x != y:
            previous = old[site]
            truth = role_at[site]
            changes.append(dict(site=site,previous=previous,truth=truth,hold_a=x,hold_b=y,
                                delta=(x-y)*(47 - 100*int(previous != truth))))
    require(len(changes) == (mask_a ^ mask_b).bit_count(),"site mask")
    return changes


def severe(raw):
    return sum((entry>>4)&1 for entry in raw[2::3])


def first(row):
    initial,ticks,code = clock(row["seed"],row["case"])
    require(code == row["calendar"],"calendar mismatch")
    ra,rb = row["arms"][R],row["arms"][F]
    a,b = (decode(z["actions"],T) for z in (ra,rb))
    ma,mb = (decode(z["masks"],T) for z in (ra,rb))
    m = next((i for i in range(CUT,T) if ma[3*i:3*i+3] != mb[3*i:3*i+3]),T)
    action = next((i for i in range(CUT,T) if a[3*i]&7 != b[3*i]&7),T)
    end = severe(a[3*CUT:]) - severe(b[3*CUT:])
    require(a[:3*m] == b[:3*m] and ma[:3*m] == mb[:3*m]
            and m <= action and end == round((ra["post"]["S"]-rb["post"]["S"])*(T-CUT)),
            "unequal prefix or suffix")
    record = dict(seed=row["seed"],case=row["case"],duration=ra["duration"],
                  first_mask=m+1 if m<T else None,first_action=action+1 if action<T else None,
                  changed_records=[],loss=0,severe=end,follow={})
    if m == T:
        require(end == 0 and action == T,"unexplained policy difference")
        return record
    old = {}
    state = initial
    for i,(mark,_) in enumerate(iter_unpack("<HB",a[:3*m])):
        nxt,_,_,hit,*_ = physical(state,ticks[i],i,mark&7,(mark>>3)&511)
        if hit:
            old[state[0]] = ticks[i][2][state[0]]
        state = nxt
    require(max(state[1]) < .75 and ra["duration"] is not None,"gate activated illegally")
    pair = [int.from_bytes(z[3*m:3*m+3],"little") for z in (ma,mb)]
    changes = signed(*pair,ticks[m][2],old)
    follow = {str(span):severe(a[3*m:3*(m+span)])-severe(b[3*m:3*(m+span)])
              for span in LENGTHS if m+span <= T}
    record.update(changed_records=changes,loss=sum(v["delta"] for v in changes),follow=follow)
    return record


def count(rows):
    active = [x for x in rows if x["first_mask"]]
    path = Counter()
    for r in active:
        p = "better" if r["loss"] < 0 else "tied" if not r["loss"] else "worse"
        q = "better" if r["severe"] < 0 else "tied" if not r["severe"] else "worse"
        path[p+"_"+q] += 1
    follow = {}
    for span in LENGTHS:
        values = [r["follow"][str(span)] for r in active if str(span) in r["follow"]]
        follow[str(span)] = dict(n=len(values),better=sum(v<0 for v in values),
                                  tied=values.count(0),worse=sum(v>0 for v in values))
    return dict(n=len(rows),distinct_masks=len(active),distinct_commands=sum(
        x["first_action"] is not None for x in active),instant=sum(
        x["first_mask"] == x["first_action"] for x in active),no_command_change=sum(
        x["first_action"] is None for x in active),later=sum(
        x["first_action"] is not None and x["first_action"]>x["first_mask"] for x in active),
        signs=dict(path),follow=follow)


def analyze(folder):
    files = folder/"rival224.jsonl.gz"
    info = json.loads((folder/"rival224.json").read_bytes())
    require(info["archive"] == digest(files),"wrong study")
    rows = [first(row) for row in load_rows(files)]
    require([(r["seed"],r["case"]) for r in rows] ==
            [(k,c) for k in range(52410000,52410040) for c in LABELS],"assignment list")
    split = {k:count([v for v in rows if v["case"] in cases])
             for k,cases in (("changed",LABELS[1:3]),("unchanged",LABELS[::3]))}
    full = count(rows)
    require(full["distinct_commands"] == info["different_actions"][F],"action totals")
    return dict(archive=info["archive"],script=digest(HERE/"rival224_path.py"),
                primary=info["lock"],all=full,groups=split,rows=rows)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--out",type=Path,default=HERE)
    cli.add_argument("--write",action="store_true")
    args = cli.parse_args()
    target = args.out/"rival224_path.json"
    found = analyze(args.out)
    if args.write:
        require(not target.exists(),"refusing to replace existing evidence")
        save_json(target,found)
    else:
        require(found == json.loads(target.read_bytes()),"trajectory check changed")
    print(jsonline(found["all"]))
