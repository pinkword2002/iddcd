"""One fresh matched world, full monitoring, and all eligible one-turn interventions.

Does not use the heavy action archives. No world or counterfactual is visible to
a live actor. This inspector is descriptive and never changes the study.
"""
from argparse import ArgumentParser
from pathlib import Path
import json,sys
if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import bench239 as b
import check239 as audit
import fork239 as f
from stats239 import reduce_one, COHORT
from data219 import load_rows, jsonline
from check218 import require


def match(path,data):
    for row in load_rows(path):
        if all(row[k]==data[k] for k in ("seed","scene","group")):
            require(jsonline(row)==jsonline(data),"published record mismatch",path)
            return
    raise ValueError("world missing from "+path.name)


def inspect(spec,*,published=True):
    seed,scene,_,n,g=spec
    b.check()
    if g in f.GROUPS:
        f.check()
    raw=json.loads(jsonline(b.run(spec)))
    _,paid,_,routes=audit.one((spec,raw))
    reduced=reduce_one(spec,raw)
    if published:
        match(COHORT,reduced)
    target=raw["arms"][b.FULL]
    steps=n-b.CUT
    result=dict(seed=seed,scene=scene,group=g,steps=steps,checked=paid,
        cases={arm:dict(severe=round(x["metrics"]["S"]*steps),
                      cap=round(x["metrics"]["C"]*steps),**x["metrics"])
               for arm,x in raw["arms"].items()},
        candidate=target["agent"],published=published)
    if g in f.GROUPS:
        lead=f.pick(spec,raw)
        record=f.execute(spec,lead)
        graded=f.grade(spec,lead,record)
        if published:
            match(f.ROWS,graded)
        result.update(fork_steps=graded["steps"],tail=graded["tail"],arrivals=graded["arrivals"],
                      forks=[{**event,"t":obs["t"],"net":[-x[0] for x in event["effects"]]}
                             for obs,event in zip(record["events"],graded["windows"],strict=True)])
    return result


def show(x):
    print(x["group"],x["seed"],x["scene"],"评分步数",x["steps"],"含对照复核步数",x["checked"])
    print("策略                 严重步数    严重占比     触顶步数     最长连续严重")
    for arm,r in x["cases"].items():
        print(f'{arm:<19} {r["severe"]:>6}     {r["S"]:>8.3%}   {r["cap"]:>8}     {r["L"]:>8}')
    z=x["candidate"]["counters"]
    print("完整候选改道",z["changed"],"局部",z["local"],"整组",z["group"],"紧迫",z["high_changed"])
    if "forks" in x:
        print("有完整窗口的改道",len(x["forks"]),"尾部无完整窗口",x["tail"])
        print("同史退回一步相比，正值表示改道减少严重步数。观察期为 12、48、192 步。")
        print("决策步  类别   紧迫    12步预报    实际净减少")
        for e in x["forks"]:
            print(f'{e["t"]:>5}   {e["kind"]:<5}   {int(e["high"])}     {e["forecast"]:+.3f}      '+
                  "   ".join(f"{v:+d}" for v in e["net"]))
    print("单一历程仅作检查。全体结论按独立世界和预定比较族判定。")


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--seed",type=int,default=33910000)
    cli.add_argument("--scene",help="optional scene, otherwise the first for this ID")
    cli.add_argument("--json",action="store_true")
    opt=cli.parse_args()
    q=next((s for s in b.specs() if s[0]==opt.seed and opt.scene in (None,s[1])),None)
    if not q: cli.error("unknown world or scene; see plan239.md")
    data=inspect(q)
    if opt.json:print(jsonline(data))
    else:show(data)
