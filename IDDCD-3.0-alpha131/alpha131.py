#!/usr/bin/env python3
"""IDDCD 3.0 Alpha 131 · 离线复算、实验设计与最小自主智能体。标准库，Python 3.12。"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze131 import analyze
from bench131 import benchmark, bridge, fixed_opportunities
from drive131 import require
from ident131 import theory
from kernel131 import POLICIES
from page131 import BASE, page
from plan131 import PROTOCOL, ROLES, plan, read_csv, write_csv
from reliability131 import analyze_public, audit_public
from simulate131 import CASES, power, response_examples, synth
from world131 import SCENARIOS, demo


def read_data(name):
    return json.loads((BASE/name).read_text(encoding="utf-8"))


def public(source):
    if source:
        return audit_public(analyze_public(source))
    return audit_public(read_data("reliability.json"))


def tidy(obj):
    if isinstance(obj,dict):
        return {str(k):tidy(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):
        return [tidy(x) for x in obj]
    if isinstance(obj,float):
        return round(obj,12)
    return obj


def pretty(obj):
    return json.dumps(tidy(obj),ensure_ascii=False,indent=2,allow_nan=False)


def calculations(source=None):
    return tidy(dict(version="IDDCD 3.0 Alpha 131",theory=theory(),engine_readout=bridge(),
                     power=power(),synthetic=response_examples(),attention=public(source),
                     engineering=benchmark(),extra=fixed_opportunities()))


def compare(a,b,key="results"):
    if type(a) is dict and type(b) is dict:
        require(a.keys()==b.keys(),key+" keys")
        for k,v in a.items():
            compare(v,b[k],key+"."+str(k))
    elif type(a) is list and type(b) is list:
        require(len(a)==len(b),key+" length")
        for i,(u,v) in enumerate(zip(a,b)):
            compare(u,v,key+f"[{i}]")
    elif type(a) in (float,int) and type(b) in (float,int):
        require(math.isclose(a,b,abs_tol=2e-10,rel_tol=1e-10),key+f" differs: {a} vs {b}")
    else:
        require(type(a)==type(b) and a==b,key+" mismatch")


def manifest():
    pairs=(BASE/"SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for line in pairs:
        hexd,name=line.split("  ",1)
        require(name and "/" not in name and "\\" not in name and not name.startswith("."),
                "manifest path")
        require(hashlib.sha256((BASE/name).read_bytes()).hexdigest()==hexd,name+" checksum")
    return len(pairs)


def summary(data):
    predicted=data["theory"]["allocation"]
    e=data["engineering"]["summary"]
    ext=data["extra"]["comparison"]["changed"]
    p=data["power"]["batches"]
    print(data["version"],"　模拟和既有资料复核，未开展新人体实验")
    print("三项分配差预测　"+"  ".join(f"{100*x:+.3f} 个百分点" for x in predicted))
    print("内核默认动作差　",*[x["delta_action"] for x in data["engine_readout"].values()])
    print("合成正式组方向检查　",data["synthetic"]["allocation"]["joint_direction"])
    print("合成校准检查　",data["synthetic"]["calibrate"]["gate"])
    print("假设单次噪声 .12、640 人、每人 96 轮，仅正式组的条件检出率　",
          *(f'{q["0.12/640"]["two"]["joint"]:.2%}' for q in p))
    print("主场景平均缺口　完整 %.4f　去记忆 %.4f　单速 %.4f" %
          tuple(e[m]["avg_gap"] for m in ("full","no_memory","single")))
    print("追加对照平均缺口　同节奏原策略 %.4f　考虑在途供给 %.4f" %
          (ext["full"]["avg_gap"],ext["fixed_anticipate"]["avg_gap"]))
    print("使用 --help 查看模拟、演练、复算和分析命令。")


def save(path, body):
    if path is None:
        print(body)
        return
    with Path(path).open("x",encoding="utf-8",newline="") as f:
        f.write(body)
        if not body.endswith("\n"):
            f.write("\n")


def read_files(files):
    for file in files:
        with Path(file).open(encoding="utf-8-sig",newline="") as f:
            yield from read_csv(f)


def interface():
    cli=argparse.ArgumentParser(description=__doc__)
    modes=cli.add_mutually_exclusive_group()
    modes.add_argument("--check",action="store_true",help="核验文件、测试并复算全部结果")
    modes.add_argument("--tests",action="store_true",help="只运行离线回归测试")
    modes.add_argument("--json",action="store_true",help="重新计算并向标准输出写完整结果")
    cli.add_argument("--source",type=Path,help="公开注意任务两份原表所在目录，配合 --check 或 --json")
    sub=cli.add_subparsers(dest="action",metavar="command")
    sub.add_parser("protocol",help="查看操作定义、控制条件与统计判据")
    sub.add_parser("theory",help="重算预测、参数恢复、竞争解释和读出对照")
    sub.add_parser("power",help="重算正式组与校准组规划模拟")
    sub.add_parser("bench",help="重算智能体对照")
    g=sub.add_parser("agent",help="运行一个无外部评分的最小智能体")
    g.add_argument("--steps",type=int,default=512,help="本次推进帧数")
    g.add_argument("--seed",type=int,default=None)
    g.add_argument("--scenario",choices=SCENARIOS)
    g.add_argument("--mode",choices=POLICIES)
    g.add_argument("--trace",action="store_true",help="逐帧 JSON Lines，末行为汇总")
    g.add_argument("--save",type=Path,help="保存当前主体和世界状态到新文件")
    g.add_argument("--load",type=Path,help="从先前保存的检查点继续")
    for name,desc in (("plan","生成平衡日程 CSV"),("synth","生成明确标记的合成作答 CSV")):
        item=sub.add_parser(name,help=desc)
        item.add_argument("role",choices=ROLES)
        item.add_argument("--pid",type=int,default=1,help="首个研究编号，不用真实身份")
        item.add_argument("--count",type=int,default=1,help="连续编号的数量")
        item.add_argument("--out",type=Path,help="输出到新文件，默认打印")
        if name=="synth":
            item.add_argument("--model",choices=CASES,default="two")
            item.add_argument("--sd",type=float,default=.12)
            item.add_argument("--missing",type=float,default=0.)
    exp=sub.add_parser("page",help="生成按编号固定的离线页面，默认仅作演练")
    exp.add_argument("role",nargs="?",choices=ROLES)
    exp.add_argument("--candidate",action="store_true",help="仅供审查的单组完整计划，须明确角色和编号")
    exp.add_argument("--pid",type=int)
    exp.add_argument("--out",type=Path,required=True)
    act=sub.add_parser("analyze",help="校验并按人分析 CSV，拒绝混合数据来源")
    act.add_argument("files",nargs="+",type=Path)
    act.add_argument("--out",type=Path)
    return cli


def execute(a):
    if a.action and (a.check or a.tests or a.json):
        raise ValueError("全局复算选项与子命令请分开使用")
    if a.source and not (a.check or a.json):
        raise ValueError("--source 需配合 --check 或 --json")
    if a.check or a.tests:
        from test131 import run_tests
        if a.check:
            print("校验文件",manifest(),"项",flush=True)
        n=run_tests()
        if a.tests:
            return
        print("复算理论、实验与配对世界，约 1–2 分钟。",flush=True)
        out=calculations(a.source)
        compare(out,read_data("results.json"))
        summary(out)
        print("已通过",n,"项测试并匹配全部结果。公开资料",
              "由原表复算。" if a.source else "使用随包汇总。")
    elif a.json:
        print(pretty(calculations(a.source)))
    elif a.action=="protocol":
        print(PROTOCOL)
    elif a.action=="theory":
        print(pretty(dict(theory=theory(),bridge=bridge())))
    elif a.action=="power":
        print(pretty(power()))
    elif a.action=="bench":
        print(pretty(dict(main=benchmark(),extra=fixed_opportunities())))
    elif a.action=="agent":
        if a.load:
            require(a.mode is None and a.seed is None and a.scenario is None,
                    "恢复时沿用原模式、世界与种子")
        saved=json.loads(a.load.read_text(encoding="utf-8")) if a.load else None
        report,final=demo(a.steps,131 if a.seed is None else a.seed,
                          a.scenario or "changed",a.mode or "full",saved,a.trace)
        if a.save:
            # 检查点须保留双精度，不能按汇总表的精度舍入。
            save(a.save,json.dumps(final,ensure_ascii=False,indent=2,allow_nan=False))
        print(json.dumps({"summary":tidy(report)},ensure_ascii=False) if a.trace else pretty(report))
    elif a.action in ("plan","synth"):
        require(1<=a.count<=100000 and a.pid>0 and a.pid+a.count<=1000000,"编号或人数超出范围")
        if a.action=="plan":
            rows=(r for j in range(a.pid,a.pid+a.count) for r in plan(a.role,j))
        else:
            require(0<a.sd<1 and 0<=a.missing<=1,"noise or missing rate")
            rows=synth(a.role,a.pid,a.count,a.model,a.sd,a.missing)
        if a.out:
            with a.out.open("x",encoding="utf-8",newline="") as f:
                write_csv(f,rows)
        else:
            write_csv(sys.stdout,rows)
    elif a.action=="page":
        require(not a.candidate or (a.pid is not None and a.role is not None),
                "完整日程需要指定组别和编号")
        save(a.out,page(a.role,1 if a.pid is None else a.pid,a.candidate))
    elif a.action=="analyze":
        save(a.out,pretty(analyze(read_files(a.files))))
    else:
        summary(read_data("results.json"))


def main():
    cli=interface()
    args=cli.parse_args()
    try:
        execute(args)
    except (ValueError,TypeError,KeyError,OSError,csv.Error) as e:
        cli.error(str(e))


if __name__=="__main__":
    main()
