"""Reproducible process-fault experiments for four supported backends.

Only synthetic, isolated directories. An injected failure uses os._exit, without
running finally/close handlers. Parent retains no Python objects from the child.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from benefit217 import HORIZON
from foresight218 import WINDOW
from kernel215 import PHASES, BACKENDS
from journal215 import PERIOD
from kernel221 import Kernel221
from mind221 import Individual221
from world221 import World221,EXPERIMENTS
from scenes217 import World217
from state215 import dump, encode_state, digest

HERE = Path(__file__).resolve().parent
SHORT = (233, 254, 277, 511, 639)
LONG = (233, 273, 1024, 4096, 8192)
SCENES = ("wide48", "near96", "pulses", "patch")
SEEDS = (32170001, 32170002, 32170003, 32170004)
LONG_SCENE, LONG_SEED = "renewal", 32170005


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
    with Kernel221(path, fault=send, **cfg) as k:
        status = k.run_until(target)
        if cut:
            raise AssertionError("missing crash hook")
        print(dump(status))


def crosscheck(k, cfg, steps):
    """Compare every receipt and decision input against a live, uninterrupted mind."""
    world = (World221 if cfg["scene"] in EXPERIMENTS else World217)(cfg["seed"], cfg["scene"])
    reference = Individual221(mode=cfg["mode"],actor=cfg["actor"],epoch=cfg["epoch"])
    actions, fee, routes = [], 0., Counter()
    first_n, known, refs = 0, set(), 0
    timing = sha256()
    predictions = sha256()
    priorities = sha256()
    sources = sha256()
    roots=roles=weighted=0
    invitations = matured = launched = active_labels = natural = 0
    last_invitation = 1-WINDOW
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
                           ("trace216",reference.trace216),("trace217",reference.trace217),
                           ("trace221",reference.trace221),("trace220",reference.trace220),("trace219",reference.trace219),("trace218",reference.trace218),("origin",view["objective"]["sources"]),
                           ("kind",reference.last["kind"]), ("path",view["route"])):
            require(dump(value) == dump(event[key]),n,key,event[key],value)
        trace, offer = event["trace218"], event["trace217"]["offer"]
        quote = trace["timing"]
        require((quote is not None) == bool(offer and offer["kind"] == "cross"),
                "missing or spurious timing decision", n)
        if quote is not None:
            require(quote["start"] == n and tuple(quote["origin"]) == world.public.site,
                    "misaligned timing forecast", n)
            require(offer["chosen"] == quote["chosen"] and offer["p"] == quote["p"],
                    "conflicting decisions", n)
            require(n-last_invitation >= WINDOW, "overlapping arrival labels", n)
            last_invitation = n
            invitations += 1
            launched += int(quote["chosen"])
            matured += int(n+HORIZON-1 <= steps)
            if n+WINDOW-1 <= steps:
                active_labels += int(quote["chosen"])
                natural += int(not quote["chosen"])
        # Decisions see only previously settled outcomes. Include the starting
        # tick in each window, then expose the label at the next decision.
        arrival, last = trace["arrival"], trace["last"]
        require(arrival is None or arrival["start"] == n-WINDOW, "arrival timing", n)
        require(last is None or (last["start"], last["stop"]) == (n-HORIZON, n-1),
                "outcome timing", n)
        timing.update((dump(event["trace218"])+"\n").encode())
        predictions.update((dump(event["trace219"])+"\n").encode())
        priorities.update((dump(event["trace220"])+"\n").encode())
        trial = event["trace221"]
        roots+=int(bool(trial["source"]))
        roles+=int(bool(trial["probe"]))
        weighted+=int(bool(trial["brake"]))
        sources.update((dump(trial)+"\n").encode())
        if trial["source"]:
            require(trial["source"]["begin"]<n and
                    all(x[1][0]<n for x in trial["source"]["receipts"]),
                    "unsettled evidence",n)
        require(len(event["six"])==6 and event["six"][1] is None and event["six"][5] is None,
                "unobserved mental state inferred",n)
        actions.append(act)
        routes[event["route"]] += 1
        first_n += int(act in (4,5) and world.public.ready and event["kind"] != "trial")
        r = world.step(act,reference.last["tokens"])
        fee += sum(r.expense)
        require(dump(event["receipt"]) == dump(asdict(r)), "feedback mismatch",n)
        reference.receive(r)
    # A frozen public percept can be the same immutable instance on both sides
    # in process, but crosses a JSON boundary in Kernel221. Compare complete
    # graphs separately inside each trust boundary.
    expected = encode_state(reference) + encode_state(world)
    actual = encode_state(k.agent) + encode_state(k._world)
    require(expected == actual, "state mismatch", digest(expected), digest(actual))
    progress = k.agent.progress218()
    expected_counts = dict(invited=invitations, authorized=launched, completed=matured,
                           pending=invitations-matured, labels=natural+active_labels,
                           natural=natural, active_labels=active_labels)
    require(all(progress[name] == count for name,count in expected_counts.items()),
            "timing outcome accounting", expected_counts, progress)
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
                progress217=k.agent.progress217(),progress218=progress,
                trace218_sha256=timing.hexdigest(),progress219=k.agent.progress219(),
                trace219_sha256=predictions.hexdigest(), progress220=k.agent.progress220(),
                trace220_sha256=priorities.hexdigest(),progress221=k.agent.progress221(),
                trace221_sha256=sources.hexdigest(), witnessed_steps=roots,
                role_invitations=roles,adjustments=weighted)


def series(backend, scene, seed, steps, cuts, mode="adaptive221"):
    require(len(cuts)==len(PHASES) and 0<cuts[0] and cuts[-1]<steps
            and all(a<b for a,b in zip(cuts,cuts[1:])),"invalid fault schedule",cuts)
    cfg = dict(backend=backend,scene=scene,seed=seed,actor="study-A",epoch=7,mode=mode)
    tmp = HERE / ".runtime"
    tmp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=tmp) as directory:
        path = Path(directory)/"person"
        parts = []
        for i,(phase,n) in enumerate([*zip(PHASES,cuts,strict=True),("",steps)]):
            run = subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"_child",
                                  str(path),dump(cfg),str(n),phase],capture_output=True,
                                 timeout=900,text=True,env={**os.environ,"TMPDIR":directory,
                                 "MEM0_TELEMETRY":"false","PYTHONHASHSEED":str(510+i)})
            require(run.returncode == (73 if phase else 0),cfg,phase,run.stderr[-2200:])
            metrics = json.loads(run.stdout.strip().splitlines()[-1])
            wanted = n if phase in ("","settled") else n-1
            require(metrics["settled"] == wanted,(n,phase,metrics))
            if phase:
                require(metrics["cut"]==phase and metrics["target"]==n,"wrong interruption",metrics)
            require(metrics["replayed"] <= PERIOD and not metrics["rebuilt"],"slow recovery",metrics)
            # Git commit times may differ. They are never cognitive observations.
            metrics["plugins"].pop("commit",None)
            parts.append(metrics)
        with Kernel221(path,**cfg) as k:
            previous = encode_state((k.agent,k._world))
            require(k.agent.t==steps,"reopen advanced or lost time")
            k.run_until(steps)
            require(previous==encode_state((k.agent,k._world)),"absolute target not idempotent")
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
    jobs = [(LONG_SCENE,LONG_SEED,10000,LONG)] if args.backend=="native" else []
    jobs += [(s,n,720,SHORT) for s,n in zip(SCENES,SEEDS,strict=True)]
    for scene, seed, steps, cuts in jobs:
        row = series(args.backend,scene,seed,steps,cuts)
        cases.append(row)
        print(args.backend,scene,steps,row["actions_sha256"],flush=True)
    require(sum(c["witnessed_steps"] for c in cases)>0 and
            sum(c["role_invitations"] for c in cases)>0,"no active version test")
    info=dict(backend=args.backend,steps=sum(c["steps"] for c in cases),
              exits=sum(c["interruptions"] for c in cases),cases=cases)
    (args.out/f"continuity_{args.backend}221.json").write_text(json.dumps(info,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
