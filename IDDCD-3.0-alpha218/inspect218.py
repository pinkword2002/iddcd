"""Inspect real, matched branch ledgers without running an agent or writing files."""
from argparse import ArgumentParser
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ACTIONS=("休息","移动1","移动2","移动3","按键1","按键2","测量")
LABELS={"earlier_loss":"提前获证但缺口较大","earlier_gain":"提前获证且缺口较小",
        "same":"整段动作相同"}
SCENES={"clean":"基础","switch":"属性切换","burst":"共同波动","outage":"交替停用","patch":"随机区域停用"}


def timelines(root):
    with (root/"value218.jsonl").open(encoding="utf-8") as f:
        for line in f:
            row=json.loads(line)
            originals={x["start"]:x for x in row["trials"] if x["kind"]=="cross"}
            for q in row["pairs"]:
                if q["start"] in originals:
                    yield row,originals[q["start"]],q


def classify(pair):
    a,b=pair["launch"],pair["skip"]
    if a["actions"]==b["actions"]:
        return "same"
    if a["arrival"]<min(7,b["arrival"]) and abs(pair["delta"])>.01:
        return "earlier_gain" if pair["delta"]>0 else "earlier_loss"
    return None


def unpack(row,t,q):
    z=t["timing"]
    output=dict(seed=row["seed"],scene=row["scene"],tick=q["start"],
                deadline=z["deadline"],initial=t["initial"],chosen=t["chosen"],
                natural=z["due"],p=t["p"],cost=z["opportunity"],net=z["net"],
                origin=z["origin"],candidate=z["target"],ordinary=z["ordinary"],
                delta=q["delta"],example=classify(q))
    for k in ("launch","skip"):
        arm=q[k]
        steps=[]
        for j,a in enumerate(arm["actions"]):
            hit=arm["hit"][j]=="1"
            closed=arm["closed"][j]=="1"
            steps.append(dict(n=j+1,action=ACTIONS[int(a)],site=arm["sites"][j],
                              gap=arm["losses"][j],hit=hit,closed=closed,
                              alternate=closed and arm["sites"][j]!=z["origin"]))
        first=next((x["n"] for x in steps if x["alternate"]),None)
        served=next((x["n"] for x in steps if x["alternate"] and x["hit"]),None)
        if (first or 13)!=arm["arrival"] or (served or 13)!=arm["successful"]:
            raise ValueError("inconsistent branch clock")
        output[k]=dict(first=first,served=served,gap=arm["gap"],steps=steps)
    return output


def examples(root=HERE):
    """First case of each kind by seed, registered scene order, and decision tick."""
    selected={}
    for row,t,q in timelines(root):
        key=classify(q)
        if key and key not in selected:
            selected[key]=unpack(row,t,q)
        if len(selected)==len(LABELS):
            break
    return [selected[tag] for tag in LABELS if tag in selected]


def show(x):
    def step(q):
        evt="补入" if q["hit"] else "落空" if q["closed"] else "　　"
        return f'站{q["site"]:02} {q["action"]} {evt} {q["gap"]:.4f}'
    def when(t):
        return f"第{t}步" if t is not None else "12步内无"
    print(f'{SCENES[x["scene"]]}  种子 {x["seed"]}  第 {x["tick"]} 拍  '+LABELS.get(x["example"],""))
    print(f'期限 {x["deadline"]} 步  预测自然按期率 {x["natural"]:.1%}  核验概率 {x["p"]:.1%}  '
          f'原选择 {"主动" if x["chosen"] else "跳过"}')
    a,b=x["launch"],x["skip"]
    print("步   立即核验                   跳过本次核验")
    for i,j in zip(a["steps"],b["steps"],strict=True):
        print(f'{i["n"]:2}   {step(i)}     {step(j)}')
    for name,z in (("立即核验",a),("本次跳过",b)):
        print(f'{name}   异站结案 {when(z["first"])}   异站补入 {when(z["served"])}   平均缺口 {z["gap"]:.5f}')
    print(f'净收益 {x["delta"]:+.5f}  正值表示主动时平均缺口更低\n')


def main():
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--seed",type=int)
    p.add_argument("--scene",choices=SCENES)
    p.add_argument("--tick",type=int)
    p.add_argument("--json",action="store_true")
    opts=p.parse_args()
    key=opts.seed,opts.scene,opts.tick
    if all(v is None for v in key):
        records=examples(opts.root)
    elif any(v is None for v in key):
        p.error("请同时指定种子、场景和起始拍")
    else:
        records=[unpack(r,t,q) for r,t,q in timelines(opts.root)
                 if (r["seed"],r["scene"],q["start"])==key]
    if not records:
        p.error("没有相符的已结算跨站分支")
    if opts.json:
        print(json.dumps(records,ensure_ascii=False,allow_nan=False,indent=2))
    else:
        for record in records:
            show(record)


if __name__=="__main__":
    main()
