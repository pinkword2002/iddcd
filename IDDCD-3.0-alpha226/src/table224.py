"""Render all registered main comparisons from immutable statistics and raw counts."""
from argparse import ArgumentParser
import json
from pathlib import Path

from check218 import require
from data219 import HERE,digest

TITLES={"primary":"复杂关系的六项主比较","mechanism":"单项机制与示范",
        "transfer":"跨世界迁移","continuous":"连续变化中的名单再学习","protection":"风险保护"}
LABELS={
    "adaptive224":"完整 224","adaptive223":"完整 223","adaptive222":"完整 222",
    "native222":"222 纯亲验","rival224":"单时限竞争者","rival223":"八格选择器",
    "rival222":"教师本人","native224":"224 纯亲验","sham224":"置乱示范",
    "raw224":"不合并等价授权","short224":"仅用 12 步分","nopair224":"交互分不调授权",
    "noveto224":"不提名互补搭档","fixed224":"互补名单概率固定","norisk224":"关闭风险拦截",
    "nograde224":"不按后代行动暂停发展","predict224":"仅看预测，固定名单概率",
    "quiet224":"禁止外源参与决策","fixedprob224":"固定授权并去除行动反馈",
    "oldmap224":"保留临时掩码的邻域写入","joint":"联合筛选","blank":"空包","all":"全量规则",
    "positive":"只按单项正分","sample":"同量随机","legacy":"223 筛选","shuffle":"等量置乱示范",
    "equal":"等量真实示范","unsafe":"全量且不拦截风险"}
SCOPE={"relation":"复杂关系","subset":"关系子样本","stable":"稳定","duration":"连续变化",
       "single12":"单点 12 步","wide48":"广域 48 步","transfer":"迁移","guard":"风险（三情境合并）"}
NOTES={
    "primary":"每个世界合并四个情境。教师从首步独立行动，与其余方法的早期经历不同。",
    "mechanism":"前两项为全部 96 个世界，其余为预设的前 64 个世界。通过表示保留机制优于该消融。",
    "transfer":"每行按供体与两条接收轨迹成组。相同包和空包全部计入。最后一项对照的表达式完全相同。",
    "continuous":"每条轨迹不间断运行五段。须两项均通过才支持名单自适应的长期优势。",
    "protection":"使用 48 项保护比较共同校正。通过仅表示区间上界不超过预设容差。"
}
OUT=HERE/"comparison224.md"


def num(x,signed=False):
    if abs(x)<.00005:
        return "0"
    return (f"{x:+.4f}" if signed else f"{x:.4f}").replace("-","−")


def render(root=HERE):
    r=json.loads((root/"results224.json").read_bytes())
    stats=json.loads((root/"integer224.json").read_bytes())
    require(r["archive"]==stats["archive"]==digest(root/"runs224.jsonl.gz") and
        stats["stats"]==digest(root/"results224.json") and
        len(r["contrasts"])==stats["count"]==76,"mismatched source")
    report=["# Alpha 224 · 主试验完整对照",
        "[预案](plan224.md) · [原始行动](runs224.jsonl.gz) · [汇总与逐世界差值](results224.json) · "
        "[独立统计与逐一剔除诊断](integer224.json)",
        "共 8,648 条轨迹，21,529,600 步。每个对比先在世界内等权合并，再按世界配对重抽 50,000 次。"
        "每组单独以 Bonferroni 校正到 95%，没有把五组一起校正。除迁移全程计分外，均在前 1,024 步后计分。",
        "S 为至少一类缺口达到 0.75 的时间占比，C 为至少一类达到 1 的时间占比，D 为五类缺口的平均。"
        "这三项的均值用百分数，差和区间用百分点。L 为任一需要严重的最长连续步数，Y 为同一需要严重的最长连续步数。"
        "D 在此表是缺口指标，与决策权 D 分开使用。",
        "**差为前者减后者，越低越好。** 胜平负按世界计数。优效项目要求校正上界小于零。"
        "未过不说明两个方案等效。所有判断使用未舍入值。各行的样本量 N 均为世界数或供受体对数。"]
    summary=["| 检验组 | 通过 | 未通过 |","|---|---:|---:|"]
    for tag,title in TITLES.items():
        n=r["families"][tag]
        x=r["claims"]["passes"][tag]
        summary.append(f"| {title} | {x} | {n-x} |")
    report.append("\n".join(summary))
    for tag,title in TITLES.items():
        sel=[v for v in r["contrasts"] if v["family"]==tag]
        require(len(sel)==r["families"][tag] and sum(v["passed"] for v in sel)==r["claims"]["passes"][tag],
                "bad split")
        report.extend(["## "+title,NOTES[tag]])
        lines=["| 情境 | 对比 | N | 指标 | 前者 | 后者 | 差 | 校正区间 | 胜 / 平 / 负 | 界值 | 结论 |",
               "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|"]
        for v in sel:
            x,y=LABELS[v["first"]],LABELS[v["second"]]
            k=v["metric"]
            f=100 if k in ("S","C","D") else 1
            a,b=(num(f*q,True) for q in v["interval"])
            decision=("通过" if v["passed"] else "未过")
            if tag!="protection" and v["worse"]:
                decision="反向"
            w,t,l=(v[key] for key in ("lower","equal","higher"))
            limit=("≤ "+num(v["margin"]*f) if tag=="protection" else "＜ 0")
            lines.append(f"| {SCOPE[v['cohort']]} | {x} − {y} | {v['worlds']} | {k} | "
                         f"{num(f*v['first_mean'])} | {num(f*v['second_mean'])} | {num(f*v['mean'],True)} | "
                         f"[{a}, {b}] | {w} / {t} / {l} | {limit} | {decision} |")
        report.append("\n".join(lines))
    report.extend(["## 操作是否真的改变了行为",
        "仅列优效比较。轨迹数包含同一世界的多个情境。不同命令只比较执行动作，不同账本还包含费用和回执标记。"
        "损害和受益按世界平均 S 变化严格超过 1 个百分点计算。"])
    tab=["| 对比 | 轨迹 | 动作改变的世界 | 逐步不同命令数 | 不同账本的轨迹 | 受益世界 | 受损世界 |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    for v in r["contrasts"]:
        if v["family"]=="protection":
            continue
        a,b=v["first"],v["second"]
        q=r["paths"]["/".join((v["family"],a,b))]
        name=LABELS[a]+" − "+LABELS[b]
        if v["family"]=="continuous":
            name+="（长程）"
        tab.append(f"| {name} | {q['trajectories']} | {q['worlds_with_changed_commands']} | "
                   f"{q['differing_commands']:,} | {q['distinct_ledgers']} | {v['helped']} | {v['hurt']} |")
    report.append("\n".join(tab))
    report.extend(["## 迁移损害的变化","每种方案均与空包比较。在同一供受体对上由右侧方案改用左侧方案，列出跨越门槛的对数。"])
    tab=["| 改用方案 ← 原方案 | 损害门槛 | 避免 | 新增 | 仍受损 | 均未受损 |","|---|---:|---:|---:|---:|---:|"]
    for pair,by in r["migration"]["relative_harm"].items():
        a,b=pair.split("-")
        for key,v in sorted(by.items()):
            require(sum(v.values())==96,"missing donor")
            tab.append(f"| {LABELS[a]} ← {LABELS[b]} | 超过 {key} 个百分点 | {v['saved']} | {v['new']} | "
                       f"{v['sustained']} | {v['neither']} |")
    report.append("\n".join(tab))
    report.extend(["## 持续运行的五段","每段为 2,240 步。第一段剔除前 1,024 步。授权和结算按开窗所在段计，允许跨段结算。"])
    tab=["| 段 | 每人计分步数 | 224 的 S | 223 的 S | 有提名个体 / 24 | 开窗 | 获准票数 | 到期 48 步 |",
         "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for i,part in enumerate(r["duration"],1):
        q=part["adaptive224"]
        tab.append(f"| {i} | {q['n']} | {q['S']:.3%} | {part['adaptive223']['S']:.3%} | "
                   f"{q['paths']} | {q['offers']} | {q['assigned']} | {q['late']} |")
    report.append("\n".join(tab))
    report.extend(["## 224 的信用与授权记录",
            "下表描述完整 224 的计数。行动差异证据指翻转授权会改变一个命令，不能直接说明收益为正。"
            "后代预测对照为恒零，只在获得提名并存活至首次 48 步结算的子节点上评价。"])
    tab=["| 组 | 完整窗口 | 候选位置 | 有变化证据 | 确定不变 | 未判定 | 互补名单 | 后备位有变化证据 | 发展暂停 |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    pred=["| 组 | 后代数 | 出生预测 RMSE | 恒零 RMSE | 12 步预测 / 当前负担 RMSE | 48 步预测 / 当前负担 RMSE |",
          "|---|---:|---:|---:|---:|---:|"]
    for group in ("relation","duration","guard"):
        item=r["activity"][group]
        q=item["counts"]
        tab.append(f"| {SCOPE[group]} | {q['complete']} | {q['credited']} | {q['verified_diff']} | "
                   f"{q['certified_same']} | {q['unknown']} | {q['veto_chosen']} | {q['rescued']} | {q['growth_halts']} |")
        def rm(y):
            return "—" if y is None else f"{y:.6f}"
        def compare(k):
            m=item[k]
            return rm(m["predicted_rmse"])+" / "+rm(m["fallback_rmse"])
        v=item["child"]
        pred.append(f"| {SCOPE[group]} | {v['n']} | {rm(v['predicted_rmse'])} | {rm(v['fallback_rmse'])} | "
                    f"{compare('presample12')} | {compare('presample48')} |")
    report.extend(["\n".join(tab),"\n".join(pred),
        "最后两列预测的是未来综合负担。信用估计相对穷举边际的误差见独立分叉试验。"
        "均方根误差（RMSE）越小越好。表中破折号表示无样本。"])
    return "\n\n".join(report)+"\n"


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--save",type=Path)
    args=p.parse_args()
    doc=render()
    if args.save:
        require(not args.save.exists(),"choose an unused output")
        args.save.write_text(doc)
    else:
        require(OUT.read_text()==doc,"table changed")
    print(len(doc),"characters")
