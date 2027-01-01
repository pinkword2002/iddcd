"""A single uninterrupted SDK lifetime, real local I/O, no cloud inference."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import sys
from continuity221 import LONG_SCENE, LONG_SEED, crosscheck, network_guard, require
from journal215 import PERIOD
from kernel221 import Kernel221
from plugins215 import CONTEXT_PERIOD, PARTITION
from state215 import encode_state, digest, dump


def run(path, target, backend="sdk"):
    if backend not in ("sdk","rolling") or type(target) is not int or target<=0:
        raise ValueError("expected SDK backend and positive horizon")
    cfg = dict(backend=backend,scene=LONG_SCENE,seed=LONG_SEED,actor="study-A",epoch=7,mode="adaptive221")
    intervals = []
    start=monotonic()
    with Kernel221(path,**cfg) as k:
        for n in range(1,target+1):
            k.step()
            if n%250==0 or n==target:
                stats=k.status()
                segment=dict(at=n, seconds=round(monotonic()-start,2), active=stats["active"],
                             indexed=k.plugins.stats["entries_checked"],
                             searches=k.plugins.stats["searches"],contexts=k.plugins.stats["contexts"],
                             switches=k.agent.reg.switches,graded=k.agent.reg.score_count,
                             blocks=k.agent.reg.blocks,crossings=k.agent.reg.crossings,
                             size_bytes=sum(f.stat().st_size for f in path.rglob("*") if f.is_file()))
                print(segment, file=sys.stderr, flush=True)
                intervals.append(segment)
        require(k.agent.queries215==k.plugins.stats["searches"],"unaccounted memory request")
        require(k.agent.encoded == k.plugins.stats["entries_checked"] - k.plugins.stats.get("copied",0),"Mem0 write gap")
        if backend=="rolling":
            require(k.plugins.stats["rotations"] == target//PARTITION,"partition drift")
            intervals[-1]["copied"]=k.plugins.stats["copied"]
            intervals[-1]["rotations"]=k.plugins.stats["rotations"]
        require(k.plugins.stats["contexts"] == 1+(target-1)//CONTEXT_PERIOD,"Letta projection gap")
        require(k.graph.stats["visits"] == 4*target,"skipped graph node")
        result=crosscheck(k,cfg,target)
    with Kernel221(path,**cfg) as k:
        require(k.agent.t==target and k.restored==target//PERIOD*PERIOD,"final checkpoint failed")
        require(k.run_until(target)["settled"]==target,"idempotency failure")
        actual=encode_state(k.agent)+encode_state(k._world)
        require(result["state_sha256"]==digest(actual),"state drift after reopening")
        require(result["progress219"]==k.agent.progress219(),"timing state drift after reopening")
        require(dump(result["progress221"])==dump(k.agent.progress221()),"role evidence changed")
        result["reopened_at"]=k.agent.t
        result["snapshot"]=k.restored
        require(dump(result["progress220"])==dump(k.agent.progress220()),"priority state drift after reopening")
    return dict(**result, **cfg, intervals=intervals)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--ticks",type=int,default=10000)
    p.add_argument("--backend",choices=("sdk","rolling"),default="sdk")
    args=p.parse_args()
    if args.ticks<=0: p.error("positive horizon required")
    sys.addaudithook(network_guard)
    root=Path(__file__).resolve().parent/".runtime"
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root) as folder:
        print(json.dumps(run(Path(folder)/"life",args.ticks,args.backend),indent=2,sort_keys=True))
