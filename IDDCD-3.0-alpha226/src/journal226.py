"""Interrupt the live journal during simultaneous open and delayed ballots.

A reference subject with no journal and an independent Live226 observer receive
the same public stream. Only the caller is allowed to execute the one action.
"""
from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from calibrate221 import world
from check218 import require
from data219 import HERE,digest,save_json,jsonline
from kernel226 import Live226,study_id
from mind226 import Individual226
from scenarios221 import advance,enter
from signals221 import cached
from state215 import encode_state

OUT=HERE/"journal226.json"
SEED=32600404


class Interrupted(Exception):
    pass


def interrupt(stage):
    def crash(where):
        if where==stage:
            raise Interrupted(where)
    return crash


def experiment(root):
    env,parts=world(SEED,"cycle",2240)
    start=dict(observe=asdict(env.public),gaps=env.gaps)
    options=dict(mode="adaptive226",actor="A",epoch=0)
    reference=Individual226(**options)
    table=[part for part in parts for _ in range(part.count)]
    attempted=["before_intent","intent","effect","before_settle","settled"]
    anchor=None
    incidents=[]
    extra={640:"effect",1024:"before_settle",1025:"intent"}
    first_release=None
    h=sha256()
    result=Live226(root,start,**options)
    try:
        for n,part in enumerate(table,1):
            enter(env,part)
            expected=reference.decide(env.public,env.gaps)
            lane=reference.network222
            if anchor is None and lane.block and lane.delayed and lane.trail.wait and reference.versions.watch:
                anchor=n
            phase=attempted[n-anchor] if anchor and n-anchor<len(attempted) else None
            if first_release is None and reference._report226["released"]:
                first_release=n
                extra[n]="effect"
            if n in extra:
                require(not phase,"development interrupts collided")
                phase=extra[n]
            detail=json.loads(jsonline(dict(plan=reference._report226,
                hypotheses=lane.program.report()["expr"],active=tuple(lane.duration.open.items()))))
            if phase:
                result.fault=interrupt(phase)
            def reconnect():
                result.close()
                recovered=Live226(root,start,**options)
                stats=recovered.status()
                require(stats["recovered_from"]>0 and not stats["rebuilt"],"invalid checkpoint")
                incidents.append(dict(tick=n,interrupt=phase,saved=stats["phase"],
                    recovered=stats["recovered_from"],replayed=stats["replayed"],
                    delayed=stats["progress225"]["pending192"],settled=stats["settled"]))
                return recovered
            try:
                proposal=result.request()
                require(phase not in ("before_intent","intent"),"missed interruption")
            except Interrupted:
                result=reconnect()
                proposal=result.request()
                require(proposal["status"]==("new" if phase=="before_intent" else "reconcile"),
                    "wrong retry type")
            current=proposal["intent"]
            require(current["isolation226"]==detail and current["action"]==expected and current["tokens"]==reference.last["tokens"]
                    and current["seq"]==n and len(current["six"])==6,"different decision",n)
            charge=current["tokens"]
            receipt=advance(env,expected,charge,part)
            reference.receive(receipt)
            data=json.loads(jsonline(dict(key=current["key"],receipt=asdict(receipt))))
            try:
                event=result.confirm(data)
                require(phase not in ("effect","before_settle","settled"),"missed interruption")
            except Interrupted:
                result=reconnect()
                if phase=="settled":
                    event=result.event(n)
                else:
                    q=result.request()
                    require(q["status"]=="settled","duplicated external effect")
                    event=q["event"]
            require(event["isolation226"]==detail and event["receipt"]==data["receipt"],"lost receipt")
            if phase:
                require(result.confirm(data)==event,"retry changed receipt")
                require(encode_state(result.agent)==encode_state(reference),"retry changed state",phase)
            require(result.agent.trace224==reference.trace224 and
                result.agent.trace225==reference.trace225 and
                result.agent.trace226==reference.trace226 and
                result.agent.report226()==reference.report226() and
                result.agent.forecasts226()==reference.forecasts226() and
                result.agent.report225()==reference.report225(),"different credit",n)
            h.update(bytes([expected])+charge.to_bytes(2,"little"))
            if anchor and n==anchor+240:
                break
        require(anchor and first_release and len(incidents)==len(attempted)+4 and n==anchor+240,"no joint pending window")
        require(reference.report225()["windows192"]>0,"unsettled long-term score")
        final=encode_state(reference)
        require(encode_state(result.agent)==final,"final state differs")
    finally:
        result.close()
    with Live226(root,start,rebuild=True,**options) as rebuilt:
        require(rebuilt.status()["replayed"]==n and encode_state(rebuilt.agent)==final,
                "full replay mismatch")
    with Live226(root,start,**options) as fresh:
        require(fresh.status()["replayed"]==0 and fresh.status()["settled"]==env.t==n
                and encode_state(fresh.agent)==final,"refreshed snapshot mismatch")
    return dict(source=digest(HERE/"journal226.py"),study=study_id(),seed=SEED,case="cycle",
        steps=n,anchor=anchor,actual_effects=env.t,full_replay=n,incidents=incidents,
        first_release=first_release,timing=json.loads(jsonline(reference.report226())),
        authority=json.loads(jsonline(reference.report225())),actions=h.hexdigest(),
        state=sha256(final).hexdigest())


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--save",type=Path)
    p.add_argument("--write",dest="save",action="store_const",const=OUT)
    options=p.parse_args()
    with TemporaryDirectory() as root,cached():
        result=experiment(root)
    if options.save:
        require(not options.save.exists(),"choose a fresh output path")
        save_json(options.save,result)
    else:
        require(result==json.loads(OUT.read_text()),"different recovery")
    print(result["steps"],result["state"],jsonline(result["incidents"]))
