"""Render the registered comparisons and short paired-harm diagnostic from saved data."""
from argparse import ArgumentParser
from pathlib import Path
import json

from data219 import HERE,digest

ARM = {"adaptive222":"完整 222", "native222":"纯亲验 222", "rival223":"八格选择器", "rival222":"全程教师策略",
       "native223":"纯亲验 223", "sham223":"置乱示范", "child223":"外源仅后代可投票",
       "nogrowth223":"禁止外源发展", "nodevvalue223":"关闭发展分约束",
       "noeffect223":"关闭行动信用调节", "nointeraction223":"关闭交互调节",
       "duplicates223":"允许重复提名", "open223":"外源通过亲验即放行",
       "unshielded223":"撤去危急保护", "flat223":"固定授权概率 0.30",
       "blank":"空包", "legacy":"全部合格规则", "sample":"等量随机规则", "placebo":"等量置乱示范"}
SCENE = dict(relation="复杂关系", single12="一对交换 12 步", wide48="四对交换 48 步", stable="用途稳定", renewal="持续变化一万步")


def effect(x):
    lo,hi=x["interval"]
    scale=1 if x["metric"] in ("L","Y") else 100
    return f'{x["mean"]*scale:+.3f} [{lo*scale:+.3f}, {hi*scale:+.3f}]'


def render(root):
    main=root/"results223.json"
    r=json.loads(main.read_bytes())
    risk=json.loads((root/"risk223.json").read_bytes())
    if risk["stats"]!=digest(main):
        raise ValueError("wrong transfer study")
    s=r["groups"]["relation"]["means"]["adaptive223"]["S"]
    out=["# Alpha 223 · 逐项比较", "",
        f"完整 223 在四种复杂关系情境中的严重需要缺口时间占比 S 为 **{s*100:.3f}%**。S 统计任一缺口达到 0.75 的步数比例。差值为候选减对照，负值有利。前三表的差值单位为百分点。胜、平、负按每个世界的配对步数差计数。", "",
        "各项均按世界配对重抽 50,000 次。四个比较族分别用 Bonferroni 校正 95% 区间。上界小于零才支持改善，下界大于零才支持恶化。区间包含零时无法判断优劣，也不能证明等效。判定用未舍入值。"]
    for section,title,extra in (
        ("primary","竞争模型",
         "40 个世界，每个世界四种情境，比较第 1,025 至 2,240 步。全程教师从第一步起就用自己的决策策略，后段成绩包含早期路径差异。其余参照前 1,024 步的实际行动和费用一致。"),
        ("controls","关闭或改变单项机制",
         "仍以完整 223 为候选。比较同一批 40 个世界，11 项校正。切换一个机制会改变后续经验，这里的差值包括这种连锁改变。"),
        ("transfer","跨个体移植",
         "40 对供体和新接收者，每对两种情境，各计完整 2,240 步。前三行候选为筛选包。第四行候选为真示范筛选后再等量抽取的包。所有接收者从零授权开始。")):
        selection=section=="transfer"
        group=r["groups"]["transfer" if selection else "relation"]["means"]
        out += ["","## "+title,"",extra,"","| 对照 | 候选 S | 对照 S | 差值与区间 | 胜 / 平 / 负 | 判断 |",
                "|---|---:|---:|---:|---:|---|"]
        for name in ARM:
            if name not in r[section]:
                continue
            x=r[section][name]
            verdict="改善" if x["improved"] else "恶化" if x["worse"] else "不确定"
            out.append(f'| {ARM[name]} | {group[x["first"]]["S"]*100:.3f}% | {group[name]["S"]*100:.3f}% | {effect(x)} | {x["lower"]} / {x["equal"]} / {x["higher"]} | {verdict} |')
    matched=r["packets"]
    out+=["",f'原包合计 {matched["legacy"]["rules"]} 条，筛选后 {matched["filtered"]["rules"]} 条，来自 {matched["filtered"]["nonempty"]} 个非空供体。完整包和等量随机包分别有 {matched["legacy"]["same_as_filtered"]}、{matched["sample"]["same_as_filtered"]} 个与筛选包完全相同。相同输入也计入分母。',
          "","### 同一对供体与接收者的负迁移", "",
          "以空包为参照，逐对判断两种接收情境合计 4,480 步的损害。替换成筛选包前后，同一对属于下表的四种情况之一。超过 1 个百分点要求多出至少 45 步。这个补充诊断只描述已走的配对路径。",
          "","| 原包 | 损害定义 | 损害消失 | 新增损害 | 两者都有 | 两者均无 |","|---|---|---:|---:|---:|---:|"]
    for m in ("legacy","sample"):
        for k,t in (("any_harm","高于空包"),("above_one_pp","差值 > 1 个百分点")):
            x=risk["comparisons"][m][k]
            out.append(f'| {ARM[m]} | {t} | {x["removed"]} | {x["introduced"]} | {x["persisted"]} | {x["neither"]} |')
    out+=["","## 风险保护", "",
          f'48 项检验中有 **{r["claims"]["safety_passes"]} 项**的区间上界不超过容差。表中列出各条件的上界，粗体表示未过。上界超限代表尚无法排除该风险。复杂关系的 S 已列入主比较。', "",
          "S 与达到上限的时间 C 用百分点。D 为五类缺口均值乘 100。L 为任一需要连续严重的最长时间，Y 为同一需要连续严重的最长时间，单位为步。撤除示范后的第一步重新计时。",
          "","| 对照 | 情境 | 世界 | S ≤ 1 | C ≤ 0.5 | 100D ≤ 0.5 | L ≤ 25 | Y ≤ 12 |","|---|---|---:|---:|---:|---:|---:|---:|"]
    for m in ("adaptive222","native222"):
        for case,name in SCENE.items():
            metrics=r["safety"][m][case]
            cols=[ARM[m],name,str(metrics["C"]["n"])]
            for key in ("S","C","D","L","Y"):
                if key not in metrics:
                    cols.append("—")
                    continue
                x=metrics[key]
                value=x["interval"][1]*(1 if key in ("L","Y") else 100)
                text=f"{value:.3f}"
                cols.append(text if x["passed"] else "**"+text+"**")
            out.append("| "+" | ".join(cols)+" |")
    out+=["","[简短记录](Alpha-223-notes.md) · [预案](plan223.md) · [完整结果](results223.json) · [独立复算](integer223.json) · [逐对诊断](risk223.json)"]
    return "\n".join(out)+"\n"


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--root",type=Path,default=HERE)
    cli.add_argument("--write",action="store_true")
    opt=cli.parse_args()
    expected=render(opt.root)
    target=opt.root/"comparison223.md"
    if opt.write:
        target.write_text(expected,encoding="utf8")
    elif expected!=target.read_text(encoding="utf8"):
        raise ValueError("table does not match trial")
    print("verified tables",target.name)
