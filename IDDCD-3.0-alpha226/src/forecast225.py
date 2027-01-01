"""Offline 192-step test of frozen forecasts, joint actions and changed propensities.

The simulated actor receives one real receipt per step. A test branch changes the
first lottery quantile, not the public history, the ID list, or other RNGs.
"""
from argparse import ArgumentParser
from copy import deepcopy
from random import Random
from math import prod,isclose
from contextlib import nullcontext
from calibrate221 import world
from horizon224 import arms,event_at,intervened,pack,unpack
from kernel225 import FILES,study_id
from lab225 import require,monitored,clone,tick,contract,bind,collect
from mind225 import Individual225
from value225 import bounded
from value224 import logistic
from math import log

NAME = "forecast225"
FIRST,N,SIZE,CUT,H = 32530000,128,2240,1344,192
SCENES = ("pair","cycle","split","relay")
SEED = 32530713
CODES = ("learn","base")


def specs():
    r = Random("225/marginal-value/holdout")
    return [(FIRST+j,SCENES[j%4],r.getrandbits(64)) for j in range(N)]


def check(freeze=False):
    source=(*FILES,"forecast225.py","forecast225_plan.md","policy225.md")
    return bind(NAME,contract(source,dict(study=study_id(),first=FIRST,n=N,length=SIZE,
                cut=CUT,horizon=H,scenes=SCENES,conditions=CODES,resampling=[SEED,50000])),freeze)


def rollout(a,w,parts,tools,event=None,assignment=None):
    """When intervening, draw every other candidate and later decision normally."""
    g=a.network222
    at=a.t
    traces=[]
    info={}
    for j in range(H):
        ctx=intervened(g,event,assignment) if j==0 and event else nullcontext()
        with ctx:
            traces.append(tick(a,w,parts[at+j],tools))
        if j==0:
            current=event_at(g,at)
            require(current and current[:3]==event[:3] and current[3]==assignment,"intervention mismatch")
            info.update(current=deepcopy(current),est=g.opened["forecast225"])
            g.policy225="adaptive225"
        if j==11:
            b=g.last_settlement
            require(b and b["start"]==at+1 and not b["override"],"invalid short receipt")
            info.update(short=b["action"])
    b=g.trail.latest
    require(b and b["start"]==at+1 and b["stop"]==a.t,"missing 192-tick return")
    return dict(info,actions=pack(traces),final=b)


def variant(a,w,parts,tools,arm):
    """A one-tick policy toggle, reset immediately after the first permission."""
    b,v=clone(a,w)
    if arm=="base":
        b.network222.policy225="no192_225"
    tick(b,v,parts[b.t],tools)
    event=event_at(b.network222,a.t)
    require(event is not None,"lost ballot")
    return event


def branches(a,w,parts,tools,original,factual):
    candidates={}
    for condition in CODES:
        event=original if condition=="learn" else variant(a,w,parts,tools,condition)
        require(event[1]==original[1] and event[4]==original[4],"changed nominees or random tape")
        trials={}
        for code in arms(len(event[1])):
            b,v=clone(a,w)
            if condition=="base":
                b.network222.policy225="no192_225"
            trials[code]=rollout(b,v,parts,tools,event,code)
        result=trials[event[3]]
        require(result["current"]==event,"not a natural draw")
        reference=result["est"]
        require(all(z["est"]==reference for z in trials.values()),"conditioned on realized future")
        if condition=="learn":
            require(unpack(result["actions"],H)==factual[a.t:a.t+H],"failed factual reproduction")
        else:
            on=candidates["learn"]
            require(reference==on["forecast"],"predictions changed before draw")
            for p,q,e in zip(original[2],event[2],reference["estimates"],strict=True):
                x=log((q-.15)/(.80-q))
                require(abs(x)<11.6 and isclose(p,.15+.65*logistic(x+3*bounded(24*e[0],.36)),
                        abs_tol=1.e-10,rel_tol=0),"unintended probability change")
        for code,row in trials.items():
            idx=(sum(int(x)<<j for j,x in enumerate(code)))
            match=row["final"]["match"]
            require(idx in match,"missing assigned code")
            for m in match:
                alt="".join(str(m>>j & 1) for j in range(len(code)))
                require(row["actions"]==trials[alt]["actions"] and
                        row["final"]["credit"]==trials[alt]["final"]["credit"],
                        "false equivalent histories",condition,a.t,code,alt)
            del row["est"]
        candidates[condition]=dict(event=event,trials=trials,forecast=reference)
    return candidates


def run(spec):
    seed,scene,s=spec
    with monitored() as tools:
        a=Individual225(stream=s)
        w,parts=world(seed,scene,SIZE)
        line=[p for p in parts for _ in range(p.count)]
        actual,selected=[],{}
        found=set()
        for t,part in enumerate(line):
            actual.append(tick(a,w,part,tools))
            if CUT<=t<=SIZE-H and a.network222.opened:
                q=event_at(a.network222,t)
                if len(q[1]) not in found:
                    selected[t]=q
                    found.add(len(q[1]))
        a=Individual225(stream=s)
        w,_=world(seed,scene,SIZE)
        tests=[]
        for t in range(max(selected,default=-1)+1):
            if t in selected:
                tests.append(dict(at=t,by=branches(a,w,line,tools,selected[t],actual)))
            require(tick(a,w,line[t],tools)==actual[t],"retraced action mismatch")
        return dict(factual=pack(actual),tests=tests,routes=dict(tools[1]))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("command",choices=("pilot","freeze","run"))
    p.add_argument("--workers",type=int,default=1)
    args=p.parse_args()
    if args.command=="pilot":
        for i,c in enumerate(SCENES):
            row=run((32500091+i,c,456+i))
            print(c,[(x["at"],x["by"]["learn"]["event"][1]) for x in row["tests"]],flush=True)
    elif args.command=="freeze":
        print(check(True))
    else:
        collect(NAME,check(),specs(),run,args.workers)
