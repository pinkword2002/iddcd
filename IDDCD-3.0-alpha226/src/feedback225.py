"""Exploratory pathway check on every *observed* same-code command difference.

Change just the propensity fields on a detached copy after the first action.
These deliberately inconsistent logs are a software intervention only. They are
never used to estimate the performance of an implementable policy.
"""
from argparse import ArgumentParser
from collections import Counter
import json

from analysis225 import finalize
from data219 import HERE,digest
from horizon224 import event_at,intervened,unpack
from lab225 import require,tick,monitored,clone,readback
import forecast225 as f


def first(x,y,key):
    return next((j for j,(a,b) in enumerate(zip(x,y,strict=True),1) if key(a)!=key(b)),None)


def command(row):
    return row[0]&7


def gap(row):
    return int(bool(row[1]&16))


def history(case,key,z):
    return unpack(case["by"][key]["trials"][z]["actions"],f.H)


def reenter(start,line,tools,case,key,z,swap):
    """Retain the exact same lottery result, including its conditional quantile."""
    a,w=clone(*start)
    g=a.network222
    if key=="base":
        g.policy225="no192_225"
    at=case["at"]
    q=case["by"][key]
    other="base" if key=="learn" else "learn"
    old=q["event"]
    with intervened(g,old,z):
        first_row=tick(a,w,line[at],tools)
    g.policy225="adaptive225"
    require(event_at(g,at)==q["trials"][z]["current"] and g.block["n"]==1 and
            list(g.block["p"])==old[2],"missed intervention")
    if swap:
        g.block["p"]=tuple(case["by"][other]["event"][2])
    path=[first_row]
    votes=[]
    credit={}
    for j in range(1,f.H):
        path.append(tick(a,w,line[at+j],tools))
        if g.opened:
            event=event_at(g,at+j)
            votes.append([j+1,event[1],event[2],event[3]])
        if j in (11,47,191):
            end={11:g.last_settlement,47:g.matured224,191:g.trail.latest}[j]
            require(end["start"]==at+1,"maturity")
            credit[str(j+1)]=list(end["credit"])
    require(swap or path==history(case,key,z),"natural path mismatch")
    return path,votes,credit


def one(start,line,tools,case,z):
    before,after=history(case,"learn",z),history(case,"base",z)
    seen={}
    for key in ("learn","base"):
        for swap in (False,True):
            seen[key,swap]=reenter(start,line,tools,case,key,z,swap)
    def checks(k,other):
        swapped=seen[k,True]
        original=seen[other,False]
        return dict(same_observations=swapped[0]==original[0],
                    same_commands=all(command(a)==command(b) for a,b in zip(swapped[0],original[0],strict=True)),
                    same_later_ballots=swapped[1]==original[1],
                    same_inception_credits=swapped[2]==original[2])
    a,b=seen["learn",False],seen["base",False]
    return dict(code=z,first_action=first(before,after,command),
        first_plan_mask=first(before,after,lambda m:m[2]),
        first_severe=first(before,after,gap),
        severe=[sum(map(gap,path)) for path in (before,after)],
        learning=[a[2],b[2]],learn_gets_base=checks("learn","base"),
        base_gets_learn=checks("base","learn"))


def report():
    source=HERE/(f.NAME+".jsonl.gz")
    seal=f.check()
    c=Counter()
    detail=[]
    for spec,row in zip(f.specs(),readback(f.NAME,seal,f.specs()),strict=True):
        seed,scene,stream=spec
        path=unpack(row["factual"],f.SIZE)
        cases=[]
        for case in row["tests"]:
            changed=[]
            for z in case["by"]["learn"]["trials"]:
                c["codes"]+=1
                if first(history(case,"learn",z),history(case,"base",z),command):
                    changed.append(z)
            c["windows"]+=1
            if changed:
                cases.append((case,changed))
        if not cases:
            continue
        c["worlds"]+=1
        with monitored() as tools:
            a=f.Individual225(stream=stream)
            w,parts=f.world(seed,scene,f.SIZE)
            line=[part for part in parts for _ in range(part.count)]
            for case,codes in sorted(cases,key=lambda x:x[0]["at"]):
                while a.t<case["at"]:
                    j=a.t
                    require(tick(a,w,line[j],tools)==path[j],"history mismatch")
                    c["history_steps"]+=1
                require(a.t==case["at"],"case order")
                c["affected_windows"]+=1
                for z in codes:
                    res=one((a,w),line,tools,case,z)
                    detail.append(dict(seed=seed,scene=scene,at=a.t,**res))
                    c["affected_codes"]+=1
                    c["branch_steps"]+=4*f.H
                    for q in ("learn_gets_base","base_gets_learn"):
                        c["swaps"]+=1
                        for k,value in res[q].items():
                            c[k]+=int(value)
                    c["different_S"]+=int(res["severe"][0]!=res["severe"][1])
    registered=json.loads((HERE/"forecast_stats225.json").read_bytes())
    require(registered["archive"]==digest(source) and
            c["affected_windows"]==registered["counts"]["within_code_action_change"]
            and c["windows"]==registered["counts"]["windows"],"population")
    return dict(lock=seal,archive=digest(source),source=digest(HERE/"feedback225.py"),
                counts=dict(c),outcomes=detail)


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--write",action="store_true")
    d=report()
    print(d["counts"])
    finalize("feedback225.json",d,parser.parse_args().write)
