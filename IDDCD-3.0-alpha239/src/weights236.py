"""Post-hoc descriptive readback of the dialogue tapes. No efficacy decisions.

Report mean trust at the common split and the end. Also compare the *commands*
under two historical receipt readers, even when their whole-window S agrees.
Neither measurement changes the two sealed comparison families.
"""
from collections import defaultdict
from statistics import fmean
from argparse import ArgumentParser
import json

from cross236 import (ROOT, ARCHIVE, IDS, END, LEN, START, SWITCH, PANELS,
                      digest, load_rows, obj, entries, confirm)
from calibrate221 import calendar

RECORD = ROOT/"weights236.json"


def move(position, word, tick):
    command = word & 7
    return tick[0][position][command-1] if 1 <= command <= 3 else position


def trust(site, timeline, arm):
    # Reconstruct only matched confirmations. Do not ask the controller for
    # its intermediate beliefs, blacklisted facts or unobserved alternatives.
    messages = {m[0]:m for m in arm["log"] if m[-1] in ("Y","N")}
    pending = {}
    yes, no = 3., 1.
    tested = right = 0
    for t, (word,flags,_) in enumerate(entries(arm["actions"],LEN),START):
        if t == SWITCH:
            middle = yes/(yes+no)
        if t in messages:
            _,addr,_,kind,_,_,assertion = messages[t]
            pending[addr] = (t,kind,assertion)
        if flags & 32 and site in pending:
            at,kind,assertion = pending.pop(site)
            if t+1-at <= 12:
                match = int((timeline[t][2][site]==kind)==(assertion=="Y"))
                yes,no = .82*yes+match, .82*no+(1-match)
                tested += 1
                right += match
        site = move(site,word,timeline[t])
    final = yes/(yes+no)
    receipt = arm["speech"]
    confirm((tested,right,final)==(receipt["tested"],receipt["right"],receipt["weight"]),
            "trust or independent receipt count mismatch")
    return middle, final


def summarize():
    report = obj("dialogue236.json")
    confirm(digest(ARCHIVE)==report["archive"],"wrong dialogue data")
    panels = defaultdict(list)
    for seed,entry in zip(IDS,load_rows(ARCHIVE),strict=True):
        confirm(entry["spec"][0]==seed and report["seal"]==entry["seal"],"seed or seal",seed)
        initial,ticks,*_ = calendar(seed,entry["spec"][1],END)
        paper = entry["result"]
        place = initial[0]
        for t,(raw,_,_) in enumerate(entries(paper["prefix"],START)):
            place = move(place,raw,ticks[t])
        for p in PANELS:
            arms = paper["arms"][p]
            mid,final = trust(place,ticks,arms["guided"])
            a,b = (entries(arms[name]["actions"],LEN) for name in ("small","large"))
            same = sum(bool(x[1]&16) for x in a) == sum(bool(y[1]&16) for y in b)
            changed = sum((x[0]&7)!=(y[0]&7) for x,y in zip(a,b,strict=True))
            panels[p].append((mid,final,same,changed))
        for source in ("desk","patrol"):
            confirm(panels[source+".normal"][-1][0]==panels[source+".flip"][-1][0],
                    "different pre-reversal trust",source,seed)
    result = {}
    for p,rows in panels.items():
        mid,final,same,changed = zip(*rows,strict=True)
        equal_steps = [k for eq,k in zip(same,changed,strict=True) if eq]
        contrast = report["models"][p+".large-small"]
        confirm(len(equal_steps)==contrast["ties"] and
                fmean(final)==report["panels"][p]["guided"]["final_weight"],"summary",p)
        result[p] = dict(worlds=len(rows), guided_mean_pre_switch=fmean(mid),
                         guided_mean_final=fmean(final), equal_S_worlds=len(equal_steps),
                         equal_S_different_command_worlds=sum(v>0 for v in equal_steps),
                         equal_S_different_command_steps=sum(equal_steps))
    return dict(archive=report["archive"], first_possible_reversal_step=SWITCH+1, panels=result)


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--record",action="store_true",help="create first readback, no replacement")
    args=parser.parse_args()
    result=summarize()
    if args.record:
        with RECORD.open("x",encoding="utf8") as out:
            json.dump(result,out,sort_keys=True,indent=2)
            out.write("\n")
    confirm(obj(RECORD)==result,"stored trust diagnostic does not match")
    for name,row in result["panels"].items():
        print(name,row)
