"""Reproducible process-fault experiments for four supported backends.

Only synthetic, isolated directories. An injected failure uses os._exit, without
running finally/close handlers. Parent retains no Python objects from the child.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from kernel215 import PHASES, BACKENDS
from kernel217 import Kernel217
from mind217 import Individual217
from scenes217 import World217
from state215 import dump, encode_state, digest

HERE = Path(__file__).resolve().parent
SHORT = (33, 64, 129, 320, 511)
LONG = (65, 280, 1024, 4096, 8192)
SCENES = ("outage", "switch", "burst","patch")
SEEDS = (2174101, 2174102, 2174103, 2174104)


def require(condition, *message):
    if not condition:
        raise AssertionError(message)


def network_guard(event,args):
    if event in ("socket.connect","socket.getaddrinfo","socket.gethostbyname"):
        raise RuntimeError("experiment disallows network")


def child(path, cfg, target, cut):
    def send(stage):
        if stage != cut:
            return
        count = k.agent.t + int(stage not in ("before_settle","settled"))
        if count == target:
            blob = dump(dict(cut=stage,target=target, **k.status())) + "\n"
            os.write(1,blob.encode())
            os._exit(73)
    with Kernel217(path, fault=send, **cfg) as k:
        status = k.run_until(target)
        if cut:
            raise AssertionError("missing crash hook")
        print(dump(status))


def crosscheck(k, cfg, steps):
    """Compare every receipt and decision input against a live, uninterrupted mind."""
    world = World217(cfg["seed"], cfg["scene"])
    reference = Individual217(mode=cfg["mode"],actor=cfg["actor"],epoch=cfg["epoch"])
    actions, fee, routes = [], 0., Counter()
    first_n, known, refs = 0, set(), 0
    for n in range(1,steps+1):
        event = k.event(n)
        act = reference.decide(world.public,world.gaps)
        view = reference.perspectives()
        have = {r["seq"] for r in reference.episodes}
        require(event["seq"] == n and event["key"] not in known, "key collision", n)
        known.add(event["key"])
        require(set(event["refs"]) <= have, "expired or unknown memory", n)
        refs += len(event["refs"])
        for key, value in (("action",act), ("tokens",reference.last["tokens"]),
                           ("focus",reference.focal),("refs",reference.refs),
                           ("route",reference.last["route"]),("six",view["six"]),
                           ("verify_remaining", reference.last["remaining"]),
                           ("risk",reference.bindings), ("goal",reference.last["goal"]),
                           ("trace216",reference.trace216),("trace217",reference.trace217), ("origin",view["objective"]["sources"]),
                           ("kind",reference.last["kind"]), ("path",view["route"])):
            require(dump(value) == dump(event[key]),n,key,event[key],value)
        actions.append(act)
        routes[event["route"]] += 1
        first_n += int(act in (4,5) and world.public.ready and event["kind"] != "trial")
        r = world.step(act,reference.last["tokens"])
        fee += sum(r.expense)
        require(dump(event["receipt"]) == dump(asdict(r)), "feedback mismatch",n)
        reference.receive(r)
    # A frozen public percept can be the same immutable instance on both sides
    # in process, but crosses a JSON boundary in Kernel217. Compare complete
    # graphs *within* each trust boundary, not inter-process pointer identity.
    expected = encode_state(reference) + encode_state(world)
    actual = encode_state(k.agent) + encode_state(k._world)
    require(expected == actual, "state mismatch", digest(expected), digest(actual))
    require(first_n == k.agent.encoded == k.agent.models.n, "learned an imaginary observation")
    require(k.log.done == k.log.count == len(known) == steps, "duplicate or missing effect")
    return dict(steps=steps,distinct_keys=len(known),effect_receipts=steps,
                verified_firsts=first_n,fee=fee,queries=k.agent.queries,
                six_views_checked=steps, routes=dict(routes),referenced=refs,
                state_sha256=digest(actual),actions_sha256=digest(bytes(actions)),
                memory_peak_bound=k.agent.episodes.maxlen,active=len(k.agent.episodes),
                memory_calls=k.agent.queries215, scored=k.agent.reg.score_count,
                blocks=k.agent.reg.blocks, switches=k.agent.reg.switches,
                policies=k.agent.reg.by_strategy, paired=k.agent.reg.closed,
                progress217=k.agent.progress217())


def series(backend, scene, seed, steps, cuts, mode="adaptive217"):
    cfg = dict(backend=backend,scene=scene,seed=seed,actor="study-A",epoch=7,mode=mode)
    tmp = HERE / ".runtime"
    tmp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=tmp) as directory:
        path = Path(directory)/"person"
        parts = []
        for i,(phase,n) in enumerate([*zip(PHASES,cuts),("",steps)]):
            run = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"_child",
                                  str(path),dump(cfg),str(n),phase],capture_output=True,
                                 timeout=900,text=True,env={**os.environ,"TMPDIR":directory,
                                 "MEM0_TELEMETRY":"false","PYTHONHASHSEED":str(510+i)})
            require(run.returncode == (73 if phase else 0),cfg,phase,run.stderr[-2200:])
            metrics = json.loads(run.stdout.strip().splitlines()[-1])
            wanted = n if phase in ("","settled") else n-1
            require(metrics["settled"] == wanted,(n,phase,metrics))
            require(metrics["replayed"] <= 64 and not metrics["rebuilt"],"slow recovery",metrics)
            # Git commit times may differ. They are never cognitive observations.
            metrics["plugins"].pop("commit",None)
            parts.append(metrics)
        with Kernel217(path,**cfg) as k:
            previous = k.agent.t
            k.run_until(steps)
            require(previous == steps == k.agent.t,"absolute target not idempotent")
            checked = crosscheck(k,cfg,steps)
            require(k.log.db.execute("SELECT count(*) FROM turns WHERE effect IS NOT NULL").fetchone()[0] == steps,"effects")
            if backend!="native":
                require(sum(r["scheduler"]["resumed"] for r in parts)>=3,"scheduler never resumed")
                require(sum(r["scheduler"]["reconciled"] for r in parts)>=1,"lost settled cursor")
            if backend in ("sdk","rolling"):
                require(sum(r["plugins"]["contexts"] for r in parts)>3,"no compiled memory")
                require(sum(r["plugins"]["searches"] for r in parts)>0,"no real retrieval")
                if backend=="rolling":
                    require(sum(r["plugins"]["rotations"] for r in parts)>=1,"no index renewal")
                require(k.plugins.stats["entries_checked"]==len(k.agent.episodes),"incomplete Mem0 view")
        return dict(**cfg,**checked,interruptions=len(cuts),boundaries=parts,
                    absolute_target_idempotent=True)


def main():
    sys.addaudithook(network_guard)
    if sys.argv[1:2]==["_child"]:
        child(sys.argv[2],json.loads(sys.argv[3]),int(sys.argv[4]),sys.argv[5])
        return
    p = argparse.ArgumentParser()
    p.add_argument("backend",choices=BACKENDS)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    cases = []
    jobs = [("patch",2174121,10000,LONG)] if args.backend=="native" else []
    jobs += [(s,n,576,SHORT) for s,n in zip(SCENES,SEEDS)]
    for scene, seed, steps, cuts in jobs:
        row = series(args.backend,scene,seed,steps,cuts)
        cases.append(row)
        print(args.backend,scene,steps,row["actions_sha256"],flush=True)
    info=dict(backend=args.backend,steps=sum(c["steps"] for c in cases),
              exits=sum(c["interruptions"] for c in cases),cases=cases)
    (args.out/f"continuity_{args.backend}217.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
