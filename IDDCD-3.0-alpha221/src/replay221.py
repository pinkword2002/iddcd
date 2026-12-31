"""Re-execute a paired fork or a complete preset policy cohort from the portable release."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json

from bench221 import STUDY,trajectory,simulate,frozen,tasks,OWN
from check218 import require
from data219 import HERE,load_rows,save_json,digest,jsonline
from extra221 import assignments,check_source
from fork221 import trial,CONDITIONS,COLS,H
from physical221 import manifest,verify_game,decode
from statistics221 import aslight
from prev212 import LABELS179

MOVES=("静止","移动一","移动二","移动三","按甲","按乙","测量")
EXAMPLES=(("matrix",32110060,"wide48"),("matrix",32110082,"split12"),
          ("retention",32120095,"patch"),("sustained",32130017,"unmarked"))
NAMES={"probe":("立即核验","本次暂缓"),"brake":("折减紧迫加分","保留紧迫加分"),
       "view":("临时调整旧经验","沿用原账")}


def witness(folder,condition,side):
    stats=json.loads((folder/"fork221.json").read_bytes())
    require(stats["build"]==check_source("fork"),"different code")
    found=stats["relevant"][condition][side]
    seed=found["seed"]
    stream=dict(assignments("fork"))[seed]
    record=trial(seed,stream,found["scene"],(found["t"],condition))
    require(record["digest"]==found["digest"] and
            record["pair"][0][0][0]-record["pair"][1][0][0]==found["delta"],
            "paired decision not reproduced")
    return dict(seed=seed,scene=found["scene"],stream=stream,side=side,**record)


def report(branch,n):
    kind=branch["kind"]
    names=NAMES[kind]
    u=branch["meta"]["focus"]
    print("IDDCD 3.0 Alpha 221　同一时点的两个选择")
    print(f'环境 {branch["seed"]}　{branch["scene"]}　第 {branch["t"]} 步　'
          f'起点 {branch["begins"][0]}　当前最大缺口 {LABELS179[u]} {branch["start"][u]:.4f}')
    print(f'选取依据为 12 步平均缺口差的{"最小" if branch["side"]=="best" else "最大"}值。'
          '个案用于查错，不能代替所有历史的统计比较。')
    print("观测站",branch["meta"]["site"])
    if kind=="probe":
        print(f'核验授权概率 {branch["meta"]["p"]:.4f}　原运行'
              f'{"接受" if branch["meta"]["chosen"] else "暂缓"}')
    print("步数　选择　平均缺口　高危占时　当前项　其余项　观测站是否获证　费用")
    for h,num in enumerate(H):
        for label,row in zip(names,branch["pair"]):
            v=dict(zip(COLS,row[h],strict=True))
            print(f'{num}　{label}　{v["D"]:.5f}　{v["S"]:.2%}　{v["focus"]:.5f}　'
                  f'{v["others"]:.5f}　{"是" if v["evidence"] else "否"}　{v["expense"]:.5f}')
    print("下表每格从左到右给出当前站、命令、本步实际补入、结算后五项平均缺口。")
    print("步　"+"　｜　".join(names))
    def detail(step):
        job=LABELS179[step.need] if step.need>=0 else "无"
        return f'{step.site:02d} {MOVES[step.command]} {job} {sum(step.gaps)/5:.4f}'
    for i,(a,b) in enumerate(zip(*branch["trajectories"],strict=True)):
        if i>=n:
            break
        print(f'{i+1:02d}　{detail(a)}　｜　{detail(b)}')
    print("两路 32 步记录均与留存摘要相符",branch["digest"])


def check_one(task):
    folder,stage,seed,case,arm=task
    lock=frozen()
    spec=next((x for x in tasks(stage) if x[0]==seed and x[1]==case),None)
    if spec is None or (arm and arm not in spec[4]):
        raise ValueError("种子、日历或策略不属于所选试验组")
    archive=folder/(stage+"_seeds221.jsonl.gz")
    example=next(x for x in load_rows(archive) if x["seed"]==seed and x["case"]==case)
    require(example["build"]==lock and example["stream"]==spec[2],"wrong release")
    if arm:
        row=trajectory(seed,case,spec[2],spec[3],arm)
        row["action_digest"]=sha256(decode(row.pop("actions"),spec[3])).hexdigest()
        require(jsonline(example["arms"][arm])==jsonline(row),"unmatched trajectory")
        return dict(stage=stage,case=case,seed=seed,arm=arm,
               steps=spec[3],S=row["S"],D=row["D"],action_digest=row["action_digest"])
    # The verifier independently generates its schedule and carries a build id.
    # The simulator instead takes (seed, case, stream, steps, arms).
    audit=next((x for x in manifest(stage) if x[0]==seed and x[2]==case),None)
    require(audit is not None and (audit[0],audit[2],audit[1],audit[3],tuple(audit[4]))==spec
            and audit[5]==lock,"independent manifest differs",stage,seed,case)
    row=dict(build=lock,**simulate(spec))
    k,name,count,actions,_,identity=verify_game((audit,row))
    require(jsonline(example)==jsonline(aslight(row,audit)),"re-execution mismatch",stage,seed,case)
    return dict(stage=stage,seed=k,case=name,policies=count,actions=actions,identity=identity)


def suite(folder,workers):
    jobs=[(folder,stage,k,s,None) for stage,k,s in EXAMPLES]
    with ProcessPoolExecutor(max_workers=workers) as p:
        out=[]
        for row in p.map(check_one,jobs):
            out.append(row)
            print(row,flush=True)
    return dict(trial=frozen(),examples=out,actions=sum(r["actions"] for r in out))


def main():
    p=ArgumentParser()
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--case",choices=CONDITIONS)
    group.add_argument("--study",choices=tuple(STUDY))
    group.add_argument("--suite",action="store_true")
    p.add_argument("--side",choices=("best","worst"),default="worst")
    p.add_argument("--rows",choices=range(33),type=int,default=12)
    p.add_argument("--seed",type=int)
    p.add_argument("--scene")
    p.add_argument("--arm",default=OWN,help="all 重放该种子的全部策略")
    p.add_argument("--jobs",type=int,default=1)
    p.add_argument("--check",action="store_true")
    p.add_argument("--json",action="store_true")
    a=p.parse_args()
    if a.suite:
        result=suite(a.data,a.jobs)
        dest=a.out/"replay221.json"
        if a.check:
            require(json.loads(dest.read_bytes())==result,"preset replay failed")
        else:
            save_json(dest,result)
    elif a.study:
        if not a.scene or not a.seed:
            p.error("指定 --scene 与 --seed")
        print(jsonline(check_one((a.data,a.study,a.seed,a.scene,None if a.arm=="all" else a.arm))))
    else:
        branch=witness(a.data,a.case or "probe",a.side)
        if a.json:
            print(jsonline(branch))
        else:
            report(branch,a.rows)


if __name__=="__main__":
    main()

