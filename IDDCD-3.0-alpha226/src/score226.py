"""Extra reconstruction of every active release gate in the whole-policy trials.

Do not call the policy. Dates, local receipts, learner weights, personal vetoes
and gate scores are rebuilt from integer physics. These distributions are
descriptive diagnostics conditional on visited versions, not additional tests.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import chain
from pathlib import Path
import json

from analysis225 import finalize
from calibrate221 import calendar
from check218 import physical
from check_duration226 import Reconstruction, close
from data219 import HERE,digest
from duration223 import calendar as long_calendar
from duration226 import TAGS
from horizon224 import unpack
from lab225 import readback, require
import bench226 as b


def scored(spec, row):
    seed, scene, stream, n, group = spec
    a = row["arms"][b.FULL]
    state,ticks,*_ = (long_calendar if group=="long" else calendar)(seed,scene,n)
    pre = unpack(row["prefix"],b.CUT)
    seq = unpack(a["actions"],n-b.CUT)
    decisions = iter(b.plans(a,seq))
    memory = Reconstruction()
    totals = Counter()
    groups = defaultdict(Counter)
    for t,(raw,flags,hide) in enumerate(chain(pre,seq)):
        place = state[0]
        law = ticks[t][2]
        if t >= b.CUT:
            p = next(decisions)
            scores = {v[1]:v for v in memory.permissions(t,p)}
            mask = p["before"]
            totals["ticks"] += 1
            require(not p["released"] or scores, "release without a clock")
            while mask:
                s = (mask & -mask).bit_length()-1
                mask ^= 1<<s
                role,_,_ = memory.seen[s]
                lifted = bool(p["released"]>>s&1)
                shown = lifted and not (hide>>s&1)
                if s in scores:
                    _,_,kind,cues,matched,amount = scores[s]
                    tag = TAGS[kind]
                    gate = ((.71 if p["high"] else .65) if cues else (.91 if p["high"] else .87))
                    eligible = amount>=gate
                else:
                    amount,tag,eligible = 0., "no_recent_episode",False
                require(not lifted or eligible,"impossible release")
                totals["examined"] += 1
                totals["vetoed"] += int(eligible and not lifted)
                totals["lifted"] += lifted
                totals["shown"] += shown
                totals["urgent"] += bool(shown and p["high"])
                off = law[s]!=role
                totals["wrong"] += bool(shown and off)
                for label in (tag,"all"):
                    z = groups[label]
                    z["opportunities"] += 1
                    z["wrong_before"] += off
                    z["eligible"] += eligible
                    z["eligible_wrong"] += eligible and off
                    z["lifted"] += lifted
                    z["lifted_wrong"] += lifted and off
                    z["shown"] += shown
                    z["shown_wrong"] += shown and off
                    if shown:
                        z["score_sum"] += amount
                        # t is the index of action t+1. At t+2 actions after
                        # the evidence, the second future law has index t+1.
                        if t+1<n:
                            z["two"] += 1
                            z["two_wrong"] += ticks[t+1][2][s]!=role
                        if t+3<n:
                            z["four"] += 1
                            z["four_unsafe"] += any(ticks[j][2][s]!=role for j in range(t,t+4))
        state,_,high,paid,*_ = physical(state,ticks[t],t,raw&7,(raw>>3)&511)
        require(flags>>4==high+2*paid,"failure to replay physical action")
        obs = None
        if paid:
            prev = memory.seen.get(place,(None,))[0]
            obs = (t+1,place,prev,law[place])
        memory.at(t+1,obs)
    require(next(decisions,None) is None,"unused plan")
    r = a["new"]["release"]
    require(totals["examined"]==r["before"] and totals["lifted"]==r["released"]
            and totals["shown"]==r["visible"],"release totals",totals,r)
    y = a["new"]["duration"]
    require(all(memory.counts[k]==v for k,v in y["tally"].items()),"receipt counts")
    for l,expected in zip(memory.priors,(y["weak"],y["strong"]),strict=True):
        require(all(close(x,v) for x,v in zip(l,expected,strict=True)),"duration weights")
    return totals, groups


def run():
    jobs = list(b.specs())
    seal = b.check()
    counts = defaultdict(Counter)
    cells = defaultdict(lambda:defaultdict(Counter))
    for i,(s,row) in enumerate(zip(jobs,readback(b.NAME,seal,jobs),strict=True),1):
        group = s[-1]
        x,y = scored(s,row)
        counts[group].update(x)
        for k,v in y.items():
            cells[group][k].update(v)
        if i%128==0:
            print("score",i,len(jobs),flush=True)
    original = json.loads((HERE/"check226.json").read_bytes())
    raw = digest(HERE/(b.NAME+".jsonl.gz"))
    require(raw==original["archive"],"wrong comparison file")
    for g,v in counts.items():
        accepted = original["screen"][g]
        for key, old in (("examined","screen"),("lifted","lift"),("shown","visible"),
                         ("urgent","urgent"),("wrong","visible_wrong")):
            require(v[key]==accepted.get(old,0),"independent counts",g,key)
        require(v["ticks"]==b.size()[g]["rows"]*(b.STUDY[g][2]-b.CUT),"scope")
    return dict(lock=seal, archive=raw, authority=digest(HERE/"check226.json"),
                source=digest(Path(__file__)), checked=counts, breakdown=cells)


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--dev",action="store_true")
    opt = cli.parse_args()
    if opt.dev:
        for name in ("main","guard"):
            print(name,scored(*json.loads((HERE/".runtime"/f"dev_{name}.json").read_bytes()))[0])
    else:
        finalize("score226.json",run(),opt.write)
