"""Two portable 225 episodes with a true delayed decision and optional import."""
from argparse import ArgumentParser
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json

from mind225 import Individual225
from prev212 import Habitat212,SITES212
from rights223 import flags


def fixture(receiver=False):
    name="example_world225.json"
    content=(__loader__.get_data(name) if hasattr(__loader__,"archive")
             else Path(__file__).with_name(name).read_bytes())
    return json.loads(content)["receiver" if receiver else "donor"]


def steps(agent,scene):
    """The schedule belongs only to the test world. The actor sees local receipts."""
    env=Habitat212(scene["seed"],"pristine")
    for length,roles,blocked,extra in scene["segments"]:
        env.law={s:(v,env.law[s][1]) for s,v in zip(SITES212,roles,strict=True)}
        closed={SITES212[s] for s in blocked}
        for _ in range(length):
            obs=env.public
            cmd=agent.decide(obs,env.gaps)
            fee=agent.last["tokens"]
            if cmd in (4,5) and obs.site in closed:
                env.public=replace(obs,ready=False)
            rates=env.rates
            if extra is not None:
                env.rates=tuple(x+.02 if i==extra else x for i,x in enumerate(rates))
            outcome=env.step(cmd,fee)
            if outcome.serial%127:
                env.rates=rates
            agent.receive(outcome)
            yield cmd,fee,outcome


def simulate(packet=None,graph=False):
    receiver=packet is not None
    scene=fixture(receiver)
    cut=768 if receiver else 1024
    a=Individual225(stream=scene["stream"],teacher_steps=0 if receiver else cut)
    if receiver:
        a.start225(packet,observe=cut)
    initial=a.report222()
    if receiver and initial["live"]:
        raise RuntimeError("authority inherited")
    g=a.network222
    digest=sha256()
    severe=cost=0
    average=0.
    ledger={}
    first_hold=first_closed=first_nonzero=None
    for cmd,fee,r in steps(a,scene):
        digest.update(bytes([cmd])+fee.to_bytes(2,"little"))
        if a.t==cut:
            profile=a.report222()
            warning=g.warning()
            if (profile["teacher_live"] or profile["raw_labels"] or g.imitation
                    or g.meter["starts"] or g.extra["high_votes"]):
                raise RuntimeError("demonstration or escrow leak")
        if a.t<=cut:
            continue
        severe+=max(r.gaps)>=.75
        average+=sum(r.gaps)/5
        cost+=fee
        if first_hold is None and a._report225["new"]:
            first_hold=dict(step=a.t,held=a._report225["hold"],voted=a._report225["voted"],
                            added=a._report225["new"],high=a._report225["high"],action=cmd)
        if g.opened:
            item=g.opened
            start=item["start"]
            forecast=item["forecast225"]
            ledger[start]=dict(start=start,ids=item["ids"],probabilities=item["p"],
                permission=item["z"],predicted_reduction=[v[0] for v in forecast["estimates"]],
                baseline=forecast["base"],rights=[flags(g.rights[i]) for i in item["ids"]],
                closed12=None,closed48=None,closed192=None)
        for key,item in (("closed12",g.last_settlement),("closed48",g.matured224)):
            if not item:
                continue
            ledger[item["start"]][key]=dict(step=a.t,burden=item["mean"],credit=item["credit"])
        if g.trail.latest:
            q=g.trail.latest
            window=ledger[q["start"]]
            window["closed192"]=dict(step=a.t,S=q["means"],credit=q["credit"],
                                     raw=q["raw"],equivalent_draws=q["match"])
            if first_closed is None:
                first_closed=window
            if first_nonzero is None and any(q["credit"]):
                first_nonzero=window
    selected=a.select225()
    summary=a.report225()
    if (len(ledger)!=g.meter["starts"] or
        sum(w["closed192"] is not None for w in ledger.values())!=summary["windows192"] or
        summary["windows192"]+summary["pending192"]!=g.meter["complete"]):
        raise RuntimeError("settlement accounting")
    post=a.t-cut
    result=dict(version="225",mode=a.mode225,world=scene["seed"],case=scene["case"],
        steps=a.t,cut=cut,imported=initial["imported"],authorized_at_import=initial["live"] if receiver else None,
        examples=profile["teacher_labels"],at_cut_warning=warning if receiver else None,
        action_digest=digest.hexdigest(),summary=summary,opened=len(ledger),
        after=dict(S=severe/post,D=average/post,severe=severe,steps=post,token_units=cost),
        first_hold=first_hold,first_closed=first_closed,first_nonzero_credit=first_nonzero,
        retained=len(selected["rules"]),links=len(selected["links"]))
    if graph:
        result.update(nodes=g.rights_graph(),windows=list(ledger.values()))
    return result,selected


def unique(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):
        raise ValueError("duplicate JSON keys")
    return obj


def run(argv=None):
    p=ArgumentParser(description="用开发世界演示从示范或继承到实际行动的过程。")
    file=p.add_mutually_exclusive_group()
    file.add_argument("--export",type=Path,help="保存最多两条表达式和一条待验证联系")
    file.add_argument("--import",dest="source",type=Path,help="在另一个新世界重新取信，前 768 步禁外源票")
    p.add_argument("--json",action="store_true",help="输出结果、首次隔离与首次长期结算")
    p.add_argument("--graph",action="store_true",help="另列全部窗口、最终结构及五权")
    opt=p.parse_args(argv)
    packet=None
    if opt.source:
        with opt.source.open("rb") as stream:
            buf=stream.read(65537)
        if len(buf)>65536:
            raise ValueError("oversized packet")
        packet=json.loads(buf,object_pairs_hook=unique)
        if type(packet) is not dict:
            raise ValueError("expected a rule packet")
    row,payload=simulate(packet,opt.graph)
    if opt.export:
        with opt.export.open("x",encoding="utf8") as writer:
            json.dump(payload,writer,ensure_ascii=False,allow_nan=False,indent=2)
            writer.write("\n")
    if opt.json or opt.graph:
        print(json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True))
        return
    q=row["summary"]
    after=row["after"]
    print("IDDCD 3.0 Alpha 225 · 离线开发演示")
    print(f"情境 {row['case']}，世界 {row['world']}，共 {row['steps']} 步。")
    if packet is None:
        print(f"前 {row['cut']} 步有本地示范，随后撤去。")
    else:
        print(f"导入 {row['imported']} 条表达式，初始获得决策权 0 条。前 {row['cut']} 步只积累亲验。")
    print(f"后续 {after['steps']} 步中有 {after['severe']} 步严重缺口，占 {after['S']:.2%}。")
    print(f"发生 {row['opened']} 次许可抽签，{q['windows192']} 次完成 192 步结算，"
          f"{q['pending192']} 次已满 12 步、仍待长期结算。")
    print(f"版本隔离额外拦下 {q['added_hold']} 个站点时次，另有 {q['changed_pair']} 次因联系改变提名。")
    print(f"可导出 {row['retained']} 条表达式和 {row['links']} 条待核验联系。")
    print("单个世界只演示运行方法，效果由配对试验判断。")


if __name__=="__main__":
    run()
