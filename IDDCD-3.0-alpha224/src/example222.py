#!/usr/bin/env python3
"""Offline, 2,240-action example. Uses the first paired world, not an optimal run.

Run without arguments to observe detachment. Use --export rules.json to
write only predicates, or --import rules.json in a separate process to test
a cold recipient with no teacher. A repeat on this one scene is only a demo.
"""
from argparse import ArgumentParser
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from hashlib import sha256

from mind222 import Individual222
from prev212 import Habitat212, SITES212


def simulate(packet=None,show=False):
    filename="example_world222.json"
    data=(__loader__.get_data(filename) if hasattr(__loader__,"archive") else
          Path(__file__).with_name(filename).read_bytes())
    d=json.loads(data)
    world=Habitat212(d["seed"],"pristine")
    initialized=packet is not None
    cut=0 if initialized else 1024
    person=Individual222(mode="native222" if initialized else "adaptive222",
                         stream=d["stream"],teacher_steps=cut)
    if initialized:
        person.import222(packet)
    shadow=None
    gap=high=0
    divergence=None
    exported=before=None
    records=sha256()
    first_change=None
    for length,roles,closed,pressure in d["segments"]:
        # The environment owns private laws. Neither subject receives this object.
        world.law={s:(j,world.law[s][1]) for s,j in zip(SITES212,roles,strict=True)}
        off={SITES212[i] for i in closed}
        for _ in range(length):
            t=person.t
            if t==cut:
                before=person.report222()
                if before["teacher_live"] or before["raw_labels"] or person.network222.imitation:
                    raise RuntimeError("source not severed")
                exported=person.export222()
                shadow=deepcopy(person,{id(person.port.bank):person.port.bank})
                shadow.disable_external_votes()
            o,g=world.public,world.gaps
            cmd=person.decide(o,g)
            tokens=person.last["tokens"]
            if shadow is not None:
                other=shadow.decide(o,g)
                if (other,shadow.last["tokens"])!=(cmd,tokens):
                    actual=set(person.trace222["mask"])
                    muted=set(shadow.trace222["mask"])
                    delta=actual^muted
                    refs={i for s,ids,v in person.trace222["decisions"] if s in delta
                          for i in ids if i}
                    divergence=dict(step=t+1,actual=cmd,external_off=other,
                                    changed_sites=sorted(SITES212.index(s) for s in delta),
                                    rules=[p for p in person.network222.graph() if p["id"] in refs])
                    shadow=None  # never train the copy on a different action
            records.update(bytes((cmd,))+tokens.to_bytes(2,"little"))
            if cmd in (4,5) and o.site in off:
                world.public=replace(o,ready=False)
            rates=world.rates
            if pressure is not None:
                world.rates=tuple(x+.02 if j==pressure else x for j,x in enumerate(rates))
            receipt=world.step(cmd,tokens)
            if (t+1)%127:
                world.rates=rates
            person.receive(receipt)
            if shadow is not None:
                shadow.receive(receipt)
            if t>=cut:
                gap+=sum(receipt.gaps)/5.
                high+=int(max(receipt.gaps)>=.75)
            if first_change is None and person.network222.stats["external_pivotal"]:
                first_change=t+1
    stats=person.report222()
    result=dict(world=d["seed"],case=d["case"],steps=person.t,cut=cut,
                teaching=before["teacher_labels"],export_at_cut=len(exported["rules"]),
                first_changed_record=first_change,first_changed_command=divergence,
                after_cut=dict(S=high/(person.t-cut),D=gap/(person.t-cut)),
                action_digest=records.hexdigest(),network=stats)
    if show:
        result["nodes"]=person.network222.graph()
        result["recent_events"]=list(person.network222.events)
    return result,exported


def main():
    p=ArgumentParser()
    group=p.add_mutually_exclusive_group()
    group.add_argument("--export",type=Path,help="仅导出撤源时活跃的外源表达式")
    group.add_argument("--import",dest="source",type=Path,help="新个体重新验权，不启动教师")
    p.add_argument("--json",action="store_true")
    p.add_argument("--graph",action="store_true",help="输出 JSON 结构与最近事件")
    args=p.parse_args()
    packet=None
    if args.source:
        if args.source.stat().st_size>65536:
            raise ValueError("oversized packet")
        packet=json.loads(args.source.read_text(encoding="utf8"))
        if type(packet) is not dict:
            raise ValueError("expected predicate object")
    result,exported=simulate(packet,args.graph)
    if args.export:
        with args.export.open("x",encoding="utf8") as f:
            json.dump(exported,f,indent=2)
            f.write("\n")
    if args.json or args.graph:
        print(json.dumps(result,ensure_ascii=False,sort_keys=True))
        return
    z=result["network"]
    print("IDDCD 3.0 Alpha 222 · 单一模拟世界")
    print(f"共 {result['steps']} 步。示范标签 {result['teaching']} 条。"
          f"撤源边界为第 {result['cut']} 步。")
    print(f"自主生成 {z['generated']}，外源诱导 {z['external']}，导入 {z['imported']}，"
          f"分化 {z['differentiated']}，融合 {z['fused']}，撤权 {z['revoked']}，淘汰 {z['eliminated']}。")
    x=result["first_changed_command"]
    if x:
        print(f"第 {x['step']} 步首次分叉。原动作 {x['actual']}，关闭外源投票后为 {x['external_off']}。")
        print("暂停决定有差异的站点",x["changed_sites"])
    else:
        print("未见动作或代价分叉。")
    print(f"后段严重缺口占比 {result['after_cut']['S']:.2%}。单次演示不能判断平均获益。")


if __name__=="__main__":
    main()
