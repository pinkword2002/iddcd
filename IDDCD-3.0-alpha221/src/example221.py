#!/usr/bin/env python3
"""离线试跑 IDDCD 3.0 Alpha 221。导入 run_demo 可读取每个实际决策的公开记录。"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from kernel221 import Kernel221
from prev212 import LABELS179
from world221 import EXPERIMENTS

ACTIONS=("静止","沿一号路径移动","沿二号路径移动","沿三号路径移动","按甲键","按乙键","测量")
ROUTES={"direct":"直达","normal":"通常","familiar":"熟练"}


def run_demo(steps=376, scene="wide48", seed=32100055, on_step=None):
    """从空白的临时账本开始。返回结算后的状态。on_step 只读已发生的事件。"""
    if type(steps) is not int or steps<=0:
        raise ValueError("steps 必须是正整数")
    with TemporaryDirectory() as directory:
        with Kernel221(Path(directory), mode="adaptive221", scene=scene, seed=seed) as mind:
            for _ in range(steps):
                event=mind.step()
                if on_step:
                    on_step(event)
            return mind.status()


def show(event):
    """把动作和实测结果分开显示。需要 0 至 4 的名字沿用原定义。"""
    record=event["receipt"]
    actual=next((f"{LABELS179[i]} +{v:.3f}" for i,v in enumerate(record["intake"]) if v),
                "无补入")
    trace=event["trace221"]
    proposal=trace["probe"]
    info=""
    if proposal:
        choice="启动" if proposal["chosen"] else "暂缓"
        info=f"　提议核验，授权概率 {proposal['p']:.1%}，{choice}"
    view=trace["lens"]
    if view:
        denied=sum(fields[3] is None for site,fields in view)
        swapped=sum(fields[3] is not None and fields[0]!=fields[3] for site,fields in view)
        info+=f"　规划暂缓 {denied} 站，临时改判 {swapped} 站"
    print(f"第 {event['seq']:>4} 步　{ROUTES[event['route']]}通路　{ACTIONS[record['action']]}"
          f"　{actual}{info}")


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--scene",default="wide48",choices=(*EXPERIMENTS,"clean","switch","burst","patch","outage"))
    parser.add_argument("--seed",type=int,default=32100055)
    parser.add_argument("--steps",type=int,default=376)
    parser.add_argument("--all",action="store_true",help="逐步显示，包括没有邀请的时点")
    args=parser.parse_args()
    if args.steps<=0:
        parser.error("步数应为正整数")
    def watch(event):
        if (args.all or event["seq"]<=3 or event["trace221"]["probe"] or
            event["seq"]==args.steps):
            show(event)
    print("IDDCD 3.0 Alpha 221　离线研究候选")
    result=run_demo(args.steps,args.scene,args.seed,watch)
    x=result["progress221"]
    print(f"已结算 {result['settled']} 步，发现 {x['changes']} 次用途矛盾。"
          f"提出 {x['offers']} 次用途核验，实际启动 {x['started']} 次。")
    print("通路计数　"+"　".join(f"{label} {result['routes'].get(k,0)}" for k,label in ROUTES.items()))
    print("模型版本摘要",result["study"])


if __name__=="__main__":
    main()
