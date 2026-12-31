"""用开发种子检查主试验的实际调用。仅诊断组件使用情况，不作策略比较。"""
from argparse import ArgumentParser
from cProfile import Profile
from hashlib import sha256
from unittest.mock import patch
import json

import bench221
from belief221 import Field221
from check218 import require
from data219 import HERE,save_json,jsonline
from graph215 import Schedule215
from letta215 import focus215,export215
from memory215 import Mem0Index215,recall215,score_and_rank
from mind221 import Individual221
from models214 import Competition214
from plugins215 import LocalSDKs
from prev212 import Port,Lens,Local177,Local178
from world213 import World213,Workspace213


def trace(scene):
    # Fixed development seed and authorization stream, separate from all three trials.
    config=(32100055,scene,88244,10000,"adaptive221")
    baseline=bench221.trajectory(*config)
    subject=bench221.agent(config[-1],config[2])
    p=Profile()
    with patch.object(bench221,"agent",return_value=subject):
        data=p.runcall(bench221.trajectory,*config)
    require(jsonline(baseline)==jsonline(data),"profiling changed raw data")
    stats={entry.code:entry.callcount for entry in p.getstats()}
    online=(Local177.infer,Local178.infer,Schedule215.advance,Mem0Index215.search,LocalSDKs.prepare,export215)
    functions=(Individual221._navigate,Individual221.receive,Port.read,Lens.six,focus215,recall215,
               score_and_rank,World213.learn,Workspace213.compile,Workspace213.latent,
               Workspace213.simulate,Competition214.predict,Competition214.update,
               Field221.step,Individual221.planning_view,Individual221._probe221,*online)
    calls={f.__qualname__:stats.get(f.__code__,0) for f in functions}
    require(all(not calls[f.__qualname__] for f in online),"unexpected live SDK path")
    require(calls["Individual221.receive"]==calls["Field221.step"]==calls["World213.learn"]==
            calls["Individual221._navigate"]==config[3],"unmatched steps")
    require(data["reads"]==calls["recall215"] and data["tokens"]==subject.tokens,
            "mismatched ledger")
    return dict(seed=config[0],scene=scene,stream=config[2],steps=config[3],arm=config[4],
                replay_table=subject.port.model,replay_table_hits=subject.calls,
                recorded_tokens=subject.tokens,episodes_requested=data["reads"],
                role_invitations=data["role_offers"],role_authorized=data["role_checks"],
                projections=subject.rolls,profile=calls,
                baseline_sha256=sha256(jsonline(baseline).encode()).hexdigest())


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--check",action="store_true")
    p.add_argument("--record",action="store_true")
    opts=p.parse_args()
    require(not (opts.check and opts.record),"choose only one")
    path=HERE/"usage221.json"
    result=dict(frozen=bench221.frozen(),samples=[trace(s) for s in ("wide48","patch")])
    if opts.record:
        save_json(path,result)
    if opts.check:
        require(json.loads(path.read_bytes())==result,"different instrumented output")
    print(json.dumps(result,ensure_ascii=False,indent=2))
