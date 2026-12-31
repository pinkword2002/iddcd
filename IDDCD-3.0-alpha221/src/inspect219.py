"""Look up one archived pair and reconstruct each step from its archived action."""
from argparse import ArgumentParser
import json
from data219 import HERE,load_rows
from check218 import calendar
from paired219 import reconstruct,cases,STEPS,SCENES

NAMES=("生理","安全","认可","尊重","满足他人")
COMMANDS=("休息","移动①","移动②","移动③","试键甲","试键乙","付费读数")

def step(q):
    state,D,S,site,cmd,signal,label,hit,closed,y,fee=q
    kind=next((j for j,v in enumerate(y) if v),None)
    return dict(site=site,cmd=cmd,act=COMMANDS[cmd],d=D,gaps=state[1],signal=signal,
                high=S,hit=hit,closed=bool(closed),needs=kind,
                event=NAMES[kind] if hit else "双键落空" if closed else "·",
                intake=sum(y),fee=fee)

def sample(row,start):
    key=next((r for r in cases(row) if r["start"]==start),None)
    if key is None:
        raise ValueError("此处没有完整的 12 步跨站邀约")
    item=next(i for i in row["events"] if i["pre"]["start"]==start)
    root,ticks=calendar(row["seed"],row["scene"],STEPS)
    history=row["history"]; i=start-1
    old=reconstruct(root,ticks,history[:i],0)
    for arm in ("yes","no"):
        branches=reconstruct(old[-1][0],ticks,item[arm],i,history[:i])
        view=[step(q) for q in branches]
        key[arm]["steps"]=view
    return key

def get(which="harm",seed=None,scene=None,tick=None,base=HERE):
    if any(x is not None for x in (seed,scene,tick)):
        if any(x is None for x in (seed,scene,tick)):
            raise ValueError("必须同时给出 seed、scene 和 tick")
    else:
        x=json.loads((base/"paired219.json").read_bytes())["examples"][which]
        if x is None:
            raise ValueError("没有符合预案的例子")
        seed,scene,tick=x["seed"],x["scene"],x["start"]
    row=next((r for r in load_rows(base/"paired219.jsonl.gz")
              if (r["seed"],r["scene"])==(seed,scene)),None)
    if row is None:
        raise ValueError("未知世界")
    return sample(row,tick)

def describe(x):
    v=x["pre"]
    print(f'环境 {x["scene"]}  种子 {x["seed"]}  第 {x["start"]} 步  原站 {v["origin"]}  目标 {v["target"]}')
    print(f'预计改动作 {v["p_change"]:.1%}  预计缺口收益 {v["gain"]:+.5f}  核验概率 {v["p"]:.1%}  实际选择 {"核验" if v["chosen"] else "暂缓"}')
    print('步     核验 · 站   行动    结案     缺口     暂缓 · 站   行动    结案     缺口')
    for i,(a,b) in enumerate(zip(x["yes"]["steps"],x["no"]["steps"],strict=True),1):
        print(f'{i:2}    ',end="")
        for e in (a,b):
            print(f'  {e["site"]:2}  {e["act"]}   {e["event"]}   {e["d"]:.4f}      ',end="")
        print()
    print(f'核验 D = {x["yes"]["D"]:.5f}  暂缓 D = {x["no"]["D"]:.5f}  暂缓减核验 = {x["G"]:+.5f}')
    print(f'最紧缺项为{NAMES[x["anchor"]]}，该项的平均收益为 {x["focus"]:+.5f}。正值表示缓解。')

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--example",choices=("harm","help","unchanged","tradeoff"),default="harm")
    p.add_argument("--seed",type=int)
    p.add_argument("--scene",choices=SCENES)
    p.add_argument("--tick",type=int)
    p.add_argument("--json",action="store_true")
    a=p.parse_args()
    try:
        x=get(a.example,a.seed,a.scene,a.tick)
    except ValueError as error:
        p.error(str(error))
    if a.json:
        print(json.dumps(x,ensure_ascii=False,allow_nan=False))
    else:
        describe(x)
