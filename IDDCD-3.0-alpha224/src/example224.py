"""Offline, reproducible Alpha 224 episode. The actor sees only its local receipts."""
from argparse import ArgumentParser
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from mind224 import Individual224
from prev212 import Habitat212, SITES212
from rights223 import flags


def fixture():
    path="example_world224.json"
    raw=(__loader__.get_data(path) if hasattr(__loader__,"archive")
         else Path(__file__).with_name(path).read_bytes())
    return json.loads(raw)


def simulate(packet=None,graph=False):
    scene=fixture()
    env=Habitat212(scene["seed"],"pristine")
    cut=1024 if packet is None else 0
    agent=Individual224(stream=scene["stream"],teacher_steps=cut)
    if packet is not None:
        agent.start224(packet)
        if agent.report222()["live"]:
            raise RuntimeError("imported authority")
    network=agent.network222
    windows={}
    digest=sha256()
    severe=charged=0
    burden=0.
    for length,roles,blocked,pressure in scene["segments"]:
        env.law={s:(v,env.law[s][1]) for s,v in zip(SITES212,roles,strict=True)}
        closed={SITES212[i] for i in blocked}
        for _ in range(length):
            if agent.t==cut:
                before=agent.report222()
                if before["teacher_live"] or before["raw_labels"] or network.imitation:
                    raise RuntimeError("continued teacher access")
            obs=env.public
            cmd=agent.decide(obs,env.gaps)
            fee=agent.last["tokens"]
            digest.update(bytes([cmd])+fee.to_bytes(2,"little"))
            if network.opened:
                o=network.opened
                windows[o["start"]]=dict(start=o["start"],ids=o["ids"],prob=o["p"],
                    draw=o["z"],backup=o["guard"],short=None,long=None,
                    rights=[flags(network.rights[i]) for i in o["ids"]])
            if cmd in (4,5) and obs.site in closed:
                env.public=replace(obs,ready=False)
            rates=env.rates
            if pressure is not None:
                env.rates=tuple(x+.02 if i==pressure else x for i,x in enumerate(rates))
            receipt=env.step(cmd,fee)
            if receipt.serial%127:
                env.rates=rates
            agent.receive(receipt)
            if agent.t>cut:
                severe+=int(max(receipt.gaps)>=.75)
                burden+=sum(receipt.gaps)/5
                charged+=fee
            for k,item in (("short",network.last_settlement),("long",network.matured224)):
                if not item:
                    continue
                w=windows[item["start"]]
                w[k]=dict(end=agent.t,observed=item["mean"],forecast=item["anchor"],
                          score=item["credit"],interaction=item["synergy"])
                if k=="short":
                    w.update(evidence=item["action"],same_draws=item["match"])
    chosen=agent.select224()
    state=agent.report224()
    if (len(windows)!=state["starts"] or
        sum(bool(v["long"]) for v in windows.values())!=state["delayed"]):
        raise RuntimeError("settlement count mismatch")
    def first(label):
        return next((w for w in windows.values() if w["long"] and label in w["evidence"]),None)
    result=dict(version="224",mode=agent.mode224,world=scene["seed"],case=scene["case"],steps=agent.t,
        cut=cut, imported=before["imported"],authorized_at_import=before["live"] if not cut else None,
        examples=before["teacher_labels"],action_digest=digest.hexdigest(),summary=state,
        after=dict(S=severe/(agent.t-cut),D=burden/(agent.t-cut),fees=charged),
        first_difference=first(1),first_same=first(0),first_unknown=first(None),
        retained=len(chosen["rules"]),eligible=len(agent.select224("all")["rules"]))
    if graph:
        result.update(nodes=network.rights_graph(),windows=list(windows.values()))
    return result,chosen


def run(argv=None):
    p=ArgumentParser(description="在开发世界重放一次 2,240 步的学习过程。")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--export",type=Path,help="把选定规则写入新文件，只含方向与条件")
    group.add_argument("--import",dest="source",type=Path,help="从头运行，使用规则包替代示范")
    p.add_argument("--json",action="store_true",help="输出摘要和三个首次发生的案例")
    p.add_argument("--graph",action="store_true",help="输出所有窗口、最终网络及五项权限")
    options=p.parse_args(argv)
    data=None
    if options.source:
        with options.source.open("rb") as f:
            buf=f.read(65537)
        if len(buf)>65536:
            raise ValueError("oversized packet")
        data=json.loads(buf)
        if type(data) is not dict:
            raise ValueError("expected a rule packet")
    row,packet=simulate(data,options.graph)
    if options.export:
        with options.export.open("x",encoding="utf8") as f:
            json.dump(packet,f,ensure_ascii=False,allow_nan=False,indent=2)
            f.write("\n")
    if options.json or options.graph:
        print(json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True))
        return
    q=row["summary"]
    print("IDDCD 3.0 Alpha 224 · 开发世界演示")
    if data is None:
        print(f"前 {row['cut']:,} 步得到 {row['examples']} 条示范，随后撤去教师。")
    else:
        print(f"读入 {row['imported']} 条规则，初始授权为零。全程不接教师。")
    print(f"完成 {q['complete']} 个 12 步窗口，其中 {q['delayed']} 个已追踪至 48 步。")
    print(f"检查 {q['credited']} 个候选位置的授权差异，能证明行动会改变的有 {q['verified_diff']} 个，"
          f"能证明不变的有 {q['certified_same']} 个，证据不足的有 {q['unknown']} 个。")
    first=row["first_difference"]
    if first:
        idx=first["evidence"].index(1)
        status="获准" if first["draw"][idx] else "未获准"
        print(f"第 {first['start']} 步提名的节点 {first['ids'][idx]} {status}投票，切换其权限会影响命令。"
              f"12 步估计分 {first['short']['score'][idx]:+.4f}，48 步估计分 {first['long']['score'][idx]:+.4f}。")
    print(f"评估段严重缺口时间占比 {row['after']['S']:.2%}，可移植规则 {row['retained']} 条。")
    print("估计分依据一条真实路径计算。一次运行不能说明策略整体更优。")


if __name__=="__main__":
    run()
