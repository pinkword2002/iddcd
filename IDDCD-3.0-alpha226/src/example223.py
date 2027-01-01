#!/usr/bin/env python3
"""One predetermined demonstration, with an optional data-only handoff and public timeline."""
from argparse import ArgumentParser
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from mind223 import Individual223
from prev212 import Habitat212,SITES212
from rights223 import flags


def fixture():
    name="example_world222.json"
    raw=__loader__.get_data(name) if hasattr(__loader__,"archive") else Path(__file__).with_name(name).read_bytes()
    return json.loads(raw)


def simulate(packet=None,show=False,observe=None):
    d=fixture()
    world=Habitat212(d["seed"],"pristine")
    cut=0 if packet is not None else 1024
    a=Individual223(stream=d["stream"],teacher_steps=cut)
    if packet is not None:
        a.import222(packet)
    without=None
    first=None
    pivot=None
    initial=None
    example=None
    gap=high=0
    h=sha256()
    for length,roles,closed,pressure in d["segments"]:
        world.law={s:(j,world.law[s][1]) for s,j in zip(SITES212,roles,strict=True)}
        off={SITES212[i] for i in closed}
        for _ in range(length):
            t=a.t
            if t==cut:
                initial=a.report222()
                if initial["teacher_live"] or initial["raw_labels"] or a.network222.imitation:
                    raise RuntimeError("continued teacher access")
                without=deepcopy(a,{id(a.port.bank):a.port.bank})
                without.disable_external_votes()
            o,g=world.public,world.gaps
            cmd=a.decide(o,g)
            tokens=a.last["tokens"]
            graph=a.network222
            before=graph.trace
            if not example and graph.opened and any(graph.opened["z"]):
                example=dict(start=t+1,nodes=[dict(id=i,p=p,z=z,permissions=flags(graph.rights[i]))
                       for i,p,z in zip(graph.opened["ids"],graph.opened["p"],graph.opened["z"],strict=True)])
            if pivot is None and graph.stats["external_pivotal"]:
                pivot=t+1
            if without is not None:
                other=without.decide(o,g)
                if (cmd,tokens)!=(other,without.last["tokens"]):
                    left,right=map(lambda p:set(p.trace222["mask"]),(a,without))
                    first=dict(step=t+1,action=cmd,off=other,tokens=tokens,
                            off_tokens=without.last["tokens"],sites=sorted(SITES212.index(s) for s in left^right))
                    without=None
            h.update(bytes((cmd,))+tokens.to_bytes(2,"little"))
            frame=None
            if observe:
                frame=dict(t=t+1,old=list(g),cmd=cmd,tokens=tokens,route=a.last["route"],
                    six=a.perspectives()["six"],site=SITES212.index(o.site),
                    info={i:(v.source,v.operation,v.sign,v.parents) for i,v in graph.nodes.items()},
                    rights=[(j,mask,graph.nodes[j].source)
                    for j,mask in before["rights"]],guard=before["guard"],window=before["current"],
                    suspended=sorted(SITES212.index(s) for s in a.trace222["mask"]),
                    grant=graph.block["ids"] if graph.block else (),
                    prob=graph.block["p"] if graph.block else (),
                    z=graph.block["z"] if graph.block else ())
            if cmd in (4,5) and o.site in off:
                world.public=replace(o,ready=False)
            rates=world.rates
            if pressure is not None:
                world.rates=tuple(x+.02 if j==pressure else x for j,x in enumerate(rates))
            r=world.step(cmd,tokens)
            if (t+1)%127:
                world.rates=rates
            a.receive(r)
            if without is not None:
                without.receive(r)
            if t>=cut:
                gap+=sum(r.gaps)/5.
                high+=int(max(r.gaps)>=.75)
            closed_window=graph.last_settlement
            if example and closed_window and closed_window["start"]==example["start"]:
                example.update(end=a.t,mean=closed_window["mean"],credit=closed_window["credit"],
                               interaction=closed_window["synergy"])
            if observe:
                frame.update(new=list(r.gaps),intake=list(r.intake),
                        credit=closed_window["credit"] if closed_window else None,
                        pair=closed_window["synergy"] if closed_window else None)
                observe(frame)
    select=a.selective223()
    result=dict(world=d["seed"],case=d["case"],steps=a.t,cut=cut,teaching=initial["teacher_labels"],
        authorized_at_import=initial["live"] if cut==0 else None,first_change=first,first_pivot=pivot,
        example=example,network=a.report222(),rights=a.report223(),action_digest=h.hexdigest(),
        rules_retained=len(select["rules"]),all_eligible=len(a.export222()["rules"]),
        post=dict(S=high/(a.t-cut),D=gap/(a.t-cut)))
    if show:
        result.update(nodes=graph.rights_graph(),recent=list(graph.public_log),
            last_settlements=list(graph.recent_settlements),trace=a.trace223)
    return result,select


def main():
    cli=ArgumentParser(description="五项权限与内化演示，纯本地运行")
    group=cli.add_mutually_exclusive_group()
    group.add_argument("--export",type=Path,help="导出最终筛选的零权限规则，文件须尚未创建")
    group.add_argument("--import",dest="source",type=Path,help="从零开始，关闭教师并读入规则")
    cli.add_argument("--json",action="store_true")
    cli.add_argument("--graph",action="store_true",help="同时输出结构、权限及近期结算")
    opt=cli.parse_args()
    packet=None
    if opt.source:
        if opt.source.stat().st_size>65536:
            raise ValueError("oversized packet")
        packet=json.loads(opt.source.read_bytes())
        if type(packet) is not dict:
            raise ValueError("expected a rule packet")
    out,rules=simulate(packet,opt.graph)
    if opt.export:
        with opt.export.open("x",encoding="utf8") as f:
            json.dump(rules,f,indent=2)
            f.write("\n")
    if opt.json or opt.graph:
        print(json.dumps(out,ensure_ascii=False,sort_keys=True,allow_nan=False))
        return
    q=out["rights"]
    print("IDDCD 3.0 Alpha 223 · 同一场景的离线演示")
    print(f"共 {out['steps']} 步，示范 {out['cut']} 步，收到 {out['teaching']} 条示范标签。")
    print(f"完整授权窗口 {q['complete']} 个，双候选 {q['paired_complete']} 个。"
          f"抽签 {q['slot_trials']} 次，其中准许参与 {q['slot_allow']} 次。")
    if out["example"]:
        one=out["example"]
        print(f"首次准许投票在第 {one['start']} 步。")
        for x in one["nodes"]:
            access="、".join(k for k,v in x["permissions"].items() if v)
            print(f"  节点 {x['id']} 的授权概率为 {x['p']:.1%}，当步权限为 {access}。")
    if out["first_change"]:
        v=out["first_change"]
        print(f"第 {v['step']} 步首次出现行动或费用差别。当前动作 {v['action']}，禁用外源投票时为 {v['off']}。")
    print(f"暂停发展 {q['development_stops']} 次，保留可移植规则 {out['rules_retained']} 条。")
    print(f"评估段严重缺口占比 {out['post']['S']:.2%}。单条轨迹只能用于演示。")


if __name__=="__main__":
    main()
