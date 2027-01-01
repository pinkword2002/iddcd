"""Optional integration check against the native recovery fixture, with no hosted inference.

Use the pinned Python environment and Letta Code npm package documented in
README226.md. The main study never constructs the optional SDKs.
"""
from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from calibrate221 import world
from check218 import require
from data219 import HERE,digest,load_rows,save_json,jsonline
from kernel226 import Live226,study_id
from mind226 import Individual226
from plugins215 import CONTEXT_PERIOD, PARTITION
from journal226 import SEED
from scenarios221 import advance,enter
from signals221 import cached
from state215 import encode_state

OUTPUT=HERE/"sdk226.json"
REFERENCE=HERE/"journal226.json"


def sources():
    return {f:digest(HERE/f) for f in ("sdk226.py","journal226.json","graph215.py","external215.py",
        "plugins215.py","memory215.py","letta215.py","letta_check215.mjs",
        "sdk/lock-py312.txt","sdk/package-lock.json")}


def one(root,backend,length):
    env,schedule=world(SEED,"cycle",2240)
    start=dict(observe=asdict(env.public),gaps=env.gaps)
    settings=dict(mode="adaptive226",actor="A",epoch=0)
    control=Individual226(**settings)
    line=[p for p in schedule for _ in range(p.count)]
    log=sha256()
    checkpoints=[]
    with Live226(root,start,backend=backend,**settings) as live:
        for t,part in enumerate(line[:length],1):
            enter(env,part)
            cmd=control.decide(env.public,env.gaps)
            cost=control.last["tokens"]
            task=live.request()
            intent=task["intent"]
            require(task["status"]=="new" and intent["action"]==cmd and intent["tokens"]==cost
                    and intent["seq"]==t and len(intent["six"])==6,"non-native action",backend,t)
            log.update(bytes([cmd])+cost.to_bytes(2,"little"))
            feedback=advance(env,cmd,cost,part)
            control.receive(feedback)
            packet=json.loads(jsonline(dict(key=intent["key"],receipt=asdict(feedback))))
            final=live.confirm(packet)
            require(final["receipt"]==packet["receipt"] and
                live.agent.trace226==control.trace226 and live.agent.report226()==control.report226() and
                live.agent.forecasts226()==control.forecasts226() and
                live.agent.trace225==control.trace225 and live.agent.report225()==control.report225(),
                "non-native state",backend,t)
            if t in (512,1024,length-240,length):
                require(encode_state(live.agent)==encode_state(control),"snapshot differs",backend,t)
                summary=control.report225()
                checkpoints.append(dict(step=t,open=bool(control.network222.block),pending=summary["pending192"],
                    long=summary["windows192"],queries=live.agent.queries215))
                print(backend,t,flush=True)
        s=live.status()
        plugs=s["plugins"]
        require(plugs["searches"]==control.queries215 and
                plugs["entries_checked"]-plugs.get("copied",0)==live.agent.encoded and
                plugs["contexts"]==1+(length-1)//CONTEXT_PERIOD,"auxiliary calls")
        require(s["scheduler"]["visits"]==3*length,"live schedule")
        require(plugs.get("rotations",0)==(length//PARTITION if backend=="rolling" else 0),
                "memory rotation")
        summary={k:plugs.get(k,0) for k in ("entries_checked","searches","contexts","rotations","copied")}
        result=dict(backend=backend,steps=live.log.done,visits=s["scheduler"]["visits"],
            state=sha256(encode_state(live.agent)).hexdigest(),actions=log.hexdigest(),
            progress=s["progress225"],timing=s["progress226"],checkpoints=checkpoints,**summary)
    with Live226(root,start,backend=backend,**settings) as fresh:
        require(fresh.log.done==length and encode_state(fresh.agent)==encode_state(control),
                "lost external observations or delayed credit")
        result.update(restored=fresh.restored,replayed=fresh.replayed)
    return result


def run(target):
    require(not target.exists(),"select a fresh target")
    os.environ.update(MEM0_TELEMETRY="false",LANGCHAIN_TRACING_V2="false",LANGSMITH_TRACING="false")
    packages={k:version(k) for k in ("langgraph","mem0ai","qdrant-client","langgraph-checkpoint-sqlite")}
    packages["node"]=subprocess.check_output(["node","--version"],text=True).strip()
    versions=HERE/".runtime/node_modules/@letta-ai/letta-code/package.json"
    packages["letta-code"]=json.loads(versions.read_text())["version"]
    length=json.loads(REFERENCE.read_bytes())["steps"]
    with TemporaryDirectory() as folder,cached():
        cases=[one(Path(folder)/key,key,length) for key in ("sdk","rolling")]
    report=dict(study=study_id(),inputs=sources(),versions=packages,cases=cases)
    verify(report)
    save_json(target,report)


def verify(info):
    base=json.loads(REFERENCE.read_bytes())
    require(info["study"]==base["study"]==study_id() and info["inputs"]==sources(),"changed bridge")
    require([x["backend"] for x in info["cases"]]==["sdk","rolling"],"both storage modes")
    for x in info["cases"]:
        require(x["steps"]==base["steps"]==x["restored"]+x["replayed"]and
             x["actions"]==base["actions"] and x["state"]==base["state"] and
             x["timing"]==base["timing"] and x["progress"]==base["authority"] and x["visits"]==3*x["steps"] and
             x["contexts"]==1+(x["steps"]-1)//CONTEXT_PERIOD and x["searches"]>0 and x["checkpoints"][2]["pending"]>0 and x["progress"]["windows192"]>0,
             "integration drift")
    return True


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--run",action="store_true")
    cli.add_argument("--output",type=Path,default=OUTPUT)
    args=cli.parse_args()
    if args.run:
        run(args.output)
    info=json.loads(args.output.read_bytes())
    verify(info)
    print(jsonline(info["versions"]))
