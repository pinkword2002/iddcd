"""Regenerate examples or one matched 14-policy trial without the full data archive."""
from argparse import ArgumentParser
from hashlib import sha256
import json

from bench216 import check
from data219 import HERE, jsonline
import bench219
import census219
import inspect219
import paired219

LABELS={"adaptive219":"219 完整","adaptive218":"218 完整","adaptive217":"217 完整",
        "passive218":"218 关闭核验","rival218":"218 简化规则","rival219":"219 简化规则",
        "shadow":"默认策略","passive219":"219 关闭核验","legacy219":"旧核验规则",
        "fixed219":"固定半数概率","info219":"获证时机调度","first219":"仅首选站",
        "offline219":"关闭在线修正","routeoff219":"关闭路线降权"}


def hash_row(row,n=None):
    # Deflate output can vary by platform. Hash decoded lanes when relevant.
    if n is not None:
        decoded={k:sha256(b"".join(census219.lanes(b,n))).hexdigest()
                 for k,b in row["ledger"].items()}
        row=dict(row,ledger=decoded)
    return sha256(jsonline(row).encode()).hexdigest()


def example(manifest, name):
    x=manifest["examples"][name]
    k,s,n=x["seed"],x["scene"],x["start"]
    task=next(j for j in paired219.jobs() if j[:2]==(k,s))
    row=paired219.simulate(task)
    check(hash_row(row)==x["sha256"],"recreated pair history changed",name)
    view=inspect219.sample(row,n)
    check(view["G"]==x["gain"] and view["focus"]==x["focal_gain"],"case changed")
    print("已重跑同一世界的完整轨迹与全部可用分叉，记录摘要一致。")
    print("以下两列比较同一时点两种选择。个体只使用实际选择一侧的回执。")
    inspect219.describe(view)
    print("首个异站结案步数按前 6 步统计")
    for key,label in (("yes","核验"),("no","暂缓")):
        when=view[key]["arrival"]
        print(label,when if when<=6 else "6 步内无结案")


def compare(manifest):
    ref=manifest["comparison"]
    task=next(j for j in bench219.plans() if j[:2]==(ref["seed"],ref["scene"]))
    row=bench219.trial(task)
    n=task[-1]
    bench219.validate(row,n)
    independent=census219.job((row,*task,False))
    check(len(independent)==14 and hash_row(row,n)==ref["sha256"],"competition history changed")
    print(f"环境 {task[1]}　种子 {task[0]}　每种策略 {n} 步　独立行动重放通过")
    print("策略                平均缺口   严重时间占比   最长严重期   核验次数")
    for m in bench219.ARMS:
        v=row["arms"][m]
        print(f'{m:17}   {v["gap"]:.5f}       {v["severe"]:6.2%}       {v["longest"]:4}     {v["cross"]:5}   {LABELS[m]}')
    print("这里只复现一个世界。整体比较按主试全部 64 个种子和五种场景计算。")


def main():
    data=json.loads((HERE/"sample219.json").read_bytes())
    p=ArgumentParser(description="Alpha 219 单例重跑，使用本地固定种子和锁定权重")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--example",choices=("harm","help","tradeoff","unchanged"),default="harm",
                   help="提前获证受损、提前获证受益、总体和最紧缺项相反、动作完全相同")
    g.add_argument("--compare",action="store_true",help="重跑一个 14 策略主试世界")
    a=p.parse_args()
    if a.compare:
        compare(data)
    else:
        example(data,a.example)


if __name__=="__main__":
    main()
