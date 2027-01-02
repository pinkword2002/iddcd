"""Portable example for Alpha 226. No tools, hosted inference or file writes."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json

from example225 import steps
from mind226 import Individual226, MODES
from rights223 import flags
from prev212 import SITES212


CUT = 1024
CONTROL = ("noopen226", "mute226", "prior226")


def fixture():
    name = "example_world226.json"
    content = (__loader__.get_data(name) if hasattr(__loader__, "archive")
               else Path(__file__).with_name(name).read_bytes())
    return json.loads(content)


def learned(expr):
    if expr is None:
        return "未选中时间规则"
    scope, renew, span, tail = expr
    area = ("旧用途", "新用途", "新旧两种用途", "全部用途")[scope]
    how = "重开批次" if renew else "尽量保留批次"
    last = "不缩短" if tail < 0 else f"原记录复验仍对时最多再等 {tail} 步"
    return f"{area}，{how}，隔离 {span} 步，{last}"


def simulate(mode="adaptive226", graph=False):
    scene = fixture()
    subject = Individual226(stream=scene["stream"], mode=mode, teacher_steps=CUT)
    ledger = subject.network222
    costs = severe = 0
    gaps = [0.]*5
    events,graph_events = {},[]
    digest = sha256()
    commands = bytearray()
    changes = []
    for cmd, fee, receipt in steps(subject, scene):
        t = subject.t
        commands.append(cmd)
        digest.update(bytes([cmd])+fee.to_bytes(2, "little"))
        if ledger.program.grants + ledger.program.revoked > len(changes):
            changes.append(dict(step=t, live=ledger.program.live, tests=ledger.program.checked))
        if t == CUT:
            at_cut = subject.report226()
            history = digest.hexdigest()
            label_count = subject.report222()["teacher_labels"]
            if (subject.teacher222 is not None or not ledger.program.sealed
                    or ledger.program.search or ledger.program.book or ledger.imitation
                    or ledger.sources or ledger.examples):
                raise RuntimeError("raw demonstrations retained")
        if t <= CUT:
            continue
        costs += fee
        severe += max(receipt.gaps) >= .75
        for j, v in enumerate(receipt.gaps):
            gaps[j] += v
        plan = subject._report226
        if "forecast" not in events:
            fresh = [q for q in subject.forecasts226() if q["since"] == t]
            if fresh:
                events["forecast"] = dict(step=t, **fresh[0])
        if "return" not in events and ledger.duration.change:
            if ledger.duration.change[0] == "return":
                _, site, ep, seen = ledger.duration.change
                events["return"] = dict(step=t, site=site, old=ep[0], other=ep[1],
                                        conflict=ep[2], last_abnormal=ep[3], confirmed=seen)
        if "takeover" not in events and plan["source"] == "program":
            events["takeover"] = dict(step=t, rights=flags(plan["rights"]),
                                      proposed=plan["proposed"], legacy=plan["legacy"])
        if plan["released"]:
            release = dict(step=t, source=plan["source"], action=cmd, before=plan["before"],
                           released=plan["released"], hidden=subject._report222["mask"],
                           scores=[q for q in plan["evidence"] if q[0] in plan["released"]],
                           high=subject._report225["high"], after=receipt.gaps)
            events.setdefault("release", release)
            if graph:
                graph_events.append(release)
    if subject.teacher222 is not None or label_count != subject.report222()["teacher_labels"]:
        raise RuntimeError("teacher returned after withdrawal")
    n = subject.t-CUT
    result = dict(version="226", mode=mode, world=scene["seed"], case=scene["case"],
                  steps=subject.t, cut=CUT, samples=label_count,
                  history_digest=history, action_digest=digest.hexdigest(),
                  induction=at_cut, events=events, summary=subject.report226(),
                  rule=learned(at_cut["program"]["expr"]), permission_changes=changes,
                  after=dict(steps=n, severe=severe, S=severe/n, token_units=costs,
                             means=[x/n for x in gaps]))
    if graph:
        result.update(graph=ledger.graph226(), releases=graph_events,
                      positions=SITES212, paths=subject.perspectives())
    return result, bytes(commands)


def compare(graph=False):
    out, commands = simulate(graph=graph)
    out["paired"] = {}
    for mode in CONTROL:
        row, other = simulate(mode)
        if row["history_digest"] != out["history_digest"] or row["induction"] != out["induction"]:
            raise RuntimeError("unequal history")
        where = [t for t, (a,b) in enumerate(zip(commands, other, strict=True),1) if a != b]
        out["paired"][mode] = dict(first_different=where[0] if where else None,
                                   changed_actions=len(where), after=row["after"],
                                   delta_S=out["after"]["S"]-row["after"]["S"],
                                   action_digest=row["action_digest"])
    return out


def run(argv=None):
    p = ArgumentParser(description="单个固定开发世界。只演示机制，不估计总体效应。")
    p.add_argument("--mode", choices=MODES, default="adaptive226")
    p.add_argument("--compare", action="store_true", help="从相同经历分别运行三个对照")
    p.add_argument("--graph", action="store_true", help="导出末态网络和每次放行的公开分值")
    p.add_argument("--json", action="store_true", help="输出完整 JSON")
    args = p.parse_args(argv)
    if args.compare and args.mode != "adaptive226":
        p.error("--compare 以 adaptive226 为参照")
    row = compare(args.graph) if args.compare else simulate(args.mode,args.graph)[0]
    if args.json or args.graph:
        print(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2))
        return
    print("IDDCD 3.0 Alpha 226 · 单个开发世界", row["world"], row["mode"])
    print("前",CUT,"步收到",row["samples"],"个站点建议。此后撤除教师。")
    print("选中规则", row["rule"])
    q = row["events"].get("forecast")
    if q:
        print("第",q["step"],"步新发现冲突的站点",q["site"])
        print("自发现起，仍未首次恢复的预测", "  ".join(
            f"{h} 步 {v:.1%}" for h,v in zip(q["horizons"], q["survival"], strict=True)))
    for key, title in (("return","亲自确认某站回归"), ("release","暂时放行旧版本"),
                       ("takeover","时间规则获得本步决策权")):
        if key in row["events"]:
            print("撤源后首次"+title,"在第",row["events"][key]["step"],"步")
    z = row["after"]
    print(f'撤源后有 {z["severe"]}/{z["steps"]} 步出现严重需要缺口，占 {z["S"]:.3%}。')
    for mode,v in row.get("paired",{}).items():
        print(f'{mode} 的占比为 {v["after"]["S"]:.3%}，与候选有 {v["changed_actions"]} 步行动不同。')
    print("行动与代价摘要", row["action_digest"])


if __name__ == "__main__":
    run()
