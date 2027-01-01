"""Verify the archived results. Reproduction always writes to a fresh temporary tree."""
import argparse
from hashlib import sha256
from importlib.metadata import version, PackageNotFoundError
import json
import os
from pathlib import Path
import shutil
from statistics import fmean
import subprocess
import sys
from tempfile import TemporaryDirectory

import audit218
import bench218
import bound218
import bridge218
import cost218
import delay218
import foresight218
import frontier218
import limit218
import quota218
import repeat218
import reserve218
import scope_study218
import test_rival218
import tune218
import value218
from bench216 import check
from kernel215 import BACKENDS, PHASES

HERE=Path(__file__).resolve().parent
DEFINITIONS={
    "IDDCD-core-designs.md":"7b2a03f065878a78723df1ddb050668be5b463eac35791efd3ed199744cc6811",
    "IDDCD-six-way-interaction.md":"7de7a5013ddb02eef59803eadf09f53e42fa07fc0f3d4cb2974e97d803dceee7",
}


def read(file,root=HERE):
    return json.loads((root/file).read_bytes())


def records(name):
    with (HERE/(name+"218.jsonl")).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def manifest():
    frozen=dict(DEFINITIONS)
    history=read("frozen218.json")
    for group in history:
        for name,digest in group["files"].items():
            check(frozen.setdefault(name,digest)==digest,"conflicting frozen digest",name)
    check(all(n in frozen for n in ("plan218.md","mind218.py","foresight218.py",
          "audit_plan218.md","bench218.py","value218.py","delay218.py","check218.py",
          "bridge218.py","limit218.py","census218.py","ledger218.py","scope_study218.py",
          "repeat218.py","repeat_plan218.md","quota218.py","quota_plan218.md","frontier218.py",
          "reserve218.py","reserve_plan218.md")),
          "incomplete local archive")
    listing=HERE/"SHA256SUMS"
    if listing.exists():
        included=set()
        for line in listing.read_text().splitlines():
            digest,name=line.split("  ",1)
            check(name not in included and frozen.setdefault(name,digest)==digest,
                  "duplicated name or changed study",name)
            included.add(name)
        check(included==set(frozen),"incomplete manifest")
    for name,digest in frozen.items():
        p=HERE/name
        check(not p.is_symlink() and p.resolve().is_relative_to(HERE) and
              sha256(p.read_bytes()).hexdigest()==digest,"wrong digest",name)
    print("verified digests",len(frozen),flush=True)


def archived(name,long,saved):
    rows=records(name)
    report=bench218.summarize(rows,long)
    check(report==read(name+"218.json"),"study statistics",name)
    ledger=HERE/("ledger_"+name+"218.jsonl")
    check(sha256(ledger.read_bytes()).hexdigest()==saved["ledger_sha256"] and
          report["actions"]==saved["steps"],"archived timelines",name)
    check(len(rows)*len(report["arms"])==saved["trajectories"],"all subjects")
    for m in report["arms"]:
        q=saved["arms"][m]
        g=[r["arms"][m] for r in rows]
        check(q["steps"]==report["steps"]*len(rows) and
              q["high"]==sum(x["high"] for x in g) and
              q["worst"]==max(x["longest"] for x in g) and
              q["longest_sum"]==sum(x["longest"] for x in g) and
              q["tokens"]==sum(x["tokens"] for x in g) and
              q["hits"]==sum(round(x["service"]*report["steps"]) for x in g) and
              abs(q["fees"]-fmean(x["fees"] for x in g)*len(g))<1.e-9,"physical totals",m)
    print(name,report["actions"],"external tests",report["external_passed"],
          "of",report["external_total"],flush=True)
    return report["external_all"]


def statistics():
    tuning=read("tune218.json")
    raw=tuning.pop("rows")
    check(tune218.summarize(raw)==tuning and
          tuning["selection"]==[foresight218.BASE,foresight218.SLOPE],"selected policy")
    test_rival218.verify(read("rival_check218.json"))
    bound=json.loads(json.dumps(bound218.report(),default=str))
    check(bound==read("bound218.json"),"decision boundary")
    census=read("census218.json")
    short=archived("main",False,census["main"])
    long=archived("longrun",True,census["longrun"])
    rows=records("value")
    v=value218.summarize(rows)
    check(v==read("value218.json"),"paired decisions")
    print("matched histories",v["pairs"],"conditional effects checked",flush=True)
    u=scope_study218.summarize(rows)
    u["source_sha256"]=sha256((HERE/"value218.jsonl").read_bytes()).hexdigest()
    check(u==read("scope218.json"),"concurrent labels")
    check(frontier218.report()==read("frontier218.json"),"exploration price sensitivity")
    audit218.check_sources()
    r=read("audit218.json")
    check(r["plan"]==audit218.PREREG and r["results"]==
          audit218.aggregate(r["trajectories"],r["forks"]),"adversarial comparisons")
    delay218.sources()
    t=read("delay218.json")
    check(t["plan"]==delay218.PLAN and t["fields"]==list(delay218.FIELDS) and
          t["results"]==delay218.summarize(t["rows"]),"supplementary scheduling")
    for x in t["rows"]:
        delay218.validate(x)
    limit218.sources()
    limits=read("limit218.json")
    check(limits["plan"]==limit218.PLAN and limits["results"]==
          limit218.summarize(limits["rows"]),"hidden-road boundary")
    bridge218.check_lock()
    path=HERE/"bridge218.jsonl"
    bridge=bridge218.load_bridge(path)
    check(bridge218.report(bridge,path,HERE)==read("bridge218.json"),"exclusion bridge")
    check(repeat218.measure(repeat218.read())==read("repeat218.json"),"new assignment streams")
    quota218.sources()
    quota=read("quota218.json")
    check(quota["protocol"]==quota218.protocol() and quota["results"]==
          quota218.summarize(quota["rows"]),"one slot opportunity cost")
    reserve218.check_lock()
    path=HERE/"reserve218.jsonl"
    check(reserve218.report(reserve218.load_reserve(path),path,HERE)==read("reserve218.json"),
          "disable only future quota pricing")
    timing=read("cost218.json")
    for k,value in cost218.summarize(timing["runs"]).items():
        check(timing[k]==value,"resource accounting",k)
    print("primary gates",short and long,"adversarial broad benefit",
          r["results"]["wide_advantage"],flush=True)


def signature(c):
    return {f:c[f] for f in ("seed","actor","epoch","scene","steps","verified_firsts","fee",
        "queries","six_views_checked","effect_receipts","distinct_keys","state_sha256",
        "actions_sha256","memory_calls","scored","policies","switches","blocks","paired",
        "active","referenced","routes","mode","progress217","progress218","trace218_sha256")}


def recover(root=HERE,subset=BACKENDS,include_long=True):
    seen={}
    for b in subset:
        data=read(f"continuity_{b}218.json",root)
        check(data["backend"]==b and len(data["cases"])==(5 if b=="native" else 4),"backends")
        check(data["steps"]==sum(r["steps"] for r in data["cases"]),"ticks",b)
        check(data["exits"]==sum(r["interruptions"] for r in data["cases"]),"exits",b)
        for c in data["cases"]:
            key=c["scene"],c["seed"]
            state=signature(c)
            check(seen.setdefault(key,state)==state,"cross-runtime divergence",key,b)
            check(c["steps"]==c["distinct_keys"]==c["effect_receipts"]==c["six_views_checked"]
                  ==sum(c["policies"].values())==sum(c["routes"].values()),"missing step",key)
            q=c["progress218"]
            check(q["invited"]==q["pending"]+q["completed"]==c["progress217"]["offered"]["cross"]
                  and q["labels"]==q["natural"]+q["active_labels"],"checkpointed labels")
            check(c["absolute_target_idempotent"] and c["interruptions"]==len(PHASES),"repeat")
            stages=c["boundaries"]
            check(tuple(v["cut"] for v in stages[:-1])==PHASES and
                  stages[-1]["settled"]==c["steps"] and all(v["replayed"]<=64 for v in stages),
                  "interruption boundaries",key)
            if b in ("sdk","rolling"):
                check(sum(r["plugins"]["searches"] for r in stages)>0 and
                      sum(r["plugins"]["contexts"] for r in stages)>0,"unused SDK")
            if b=="rolling":
                check(sum(r["plugins"]["rotations"] for r in stages)>0,"no rotation")
        print(b,data["steps"],"steps",data["exits"],"forced exits",flush=True)
    check(len(seen)==5,"recovery reference cases")
    if include_long:
        for b in ("sdk","rolling"):
            c=read(f"long_{b}218.json",root)
            check(c["backend"]==b and signature(c)==seen[c["scene"],c["seed"]],"long recovery",b)
            last=c["intervals"][-1]
            check(c["reopened_at"]==last["at"]==c["steps"]==10000,"long end")
            check(last["contexts"]==313 and last["searches"]==c["memory_calls"]
                  and last["indexed"]-last.get("copied",0)==c["verified_firsts"],"SDK coverage")
            check(last.get("rotations",0)==(19 if b=="rolling" else 0),"rotation count")
            check(all(q["active"]<=64 for q in c["intervals"]),"unbounded memory")
    return seen


def sdk_dependencies(p):
    for line in (HERE/"sdk/requirements.txt").read_text().splitlines():
        name,want=line.split("==")
        try:
            got=version(name)
        except PackageNotFoundError:
            p.error("请先按 README.md 安装本地 SDK，缺少 "+name)
        if got!=want:
            print("version differs",name,got,want,file=sys.stderr)
    if (not all(shutil.which(k) for k in ("node","git")) or
        not (HERE/".runtime/node_modules/@letta-ai/letta-code/package.json").is_file()):
        p.error("SDK 模式需要 Node、Git 和本地 Letta Code 包")


def populate(dst,sdk):
    """The replica receives source, preregistered plans and no result files."""
    files=[*HERE.glob("*.py"),*HERE.glob("*.md"),HERE/"letta_check215.mjs",HERE/"reference216.json"]
    for f in files:
        shutil.copy2(f,dst)
    shutil.copytree(HERE/"vendor",dst/"vendor",ignore=shutil.ignore_patterns("__pycache__"))
    runtime=dst/".runtime"
    runtime.mkdir()
    if sdk:
        (runtime/"node_modules").symlink_to(HERE/".runtime/node_modules",target_is_directory=True)
    return runtime


def rerun(all_trials,sdk,jobs,reference):
    tmp=HERE/".runtime"
    tmp.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=tmp) as t:
        dst=Path(t)
        runtime=populate(dst,sdk)
        def run(name,*args,capture=None):
            print("running",name,*args,flush=True)
            task=subprocess.run([sys.executable,"-B",name,*args],cwd=dst,check=True,
                 env=dict(os.environ,TMPDIR=str(runtime),MEM0_TELEMETRY="false",PYTHONHASHSEED="389"),
                 stdout=subprocess.PIPE if capture else subprocess.DEVNULL)
            if capture:
                (dst/capture).write_bytes(task.stdout)
        def match(name,folder=dst):
            check((folder/name).read_bytes()==(HERE/name).read_bytes(),"different output",name)
        if all_trials:
            for prefix,params in (("main",()),("longrun",("--long",))):
                run("ledger218.py","--out","store","--jobs",str(jobs),*params)
                for ext in (".json",".jsonl"):
                    match(prefix+"218"+ext,dst/"store")
                match("ledger_"+prefix+"218.jsonl",dst/"store")
            run("census218.py","--root","store","--jobs",str(jobs))
            match("census218.json",dst/"store")
            run("tune218.py","--jobs",str(jobs))
            match("tune218.json")
            run("value218.py","--jobs",str(jobs))
            match("value218.jsonl")
            match("value218.json")
            run("scope_study218.py")
            match("scope218.json")
            run("frontier218.py",capture="frontier218.json")
            match("frontier218.json")
            for script in ("audit218","delay218","limit218"):
                run(script+".py")
                match(script+".json")
            run("bridge218.py","--source","store")
            match("bridge218.jsonl")
            match("bridge218.json")
            run("repeat218.py","--jobs",str(jobs))
            match("repeat218.jsonl")
            match("repeat218.json")
            run("quota218.py","--jobs",str(jobs))
            match("quota218.json")
            run("reserve218.py","--source","store")
            match("reserve218.jsonl")
            match("reserve218.json")
            run("test_rival218.py","--study",capture="rival_check218.json")
            match("rival_check218.json")
            run("bound218.py",capture="bound218.json")
            match("bound218.json")
            run("cost218.py")
            def stable(root):
                return [{m:cost218.stable(x) for m,x in r["arms"].items()}
                         for r in read("cost218.json",root)["runs"]]
            check(stable(dst)==stable(HERE),"profile outcomes")
        for b in BACKENDS if sdk else ("native",):
            run("continuity218.py",b)
        if sdk:
            for b in ("sdk","rolling"):
                run("long218.py","--backend",b,capture=f"long_{b}218.json")
        seen=recover(dst,BACKENDS if sdk else ("native",),sdk)
        check(seen==reference,"recovery differs from archive")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--replay",action="store_true",help="在空的临时目录重新模拟原生实验")
    p.add_argument("--sdk",action="store_true",help="另跑四种后端的恢复测试与两条 SDK 万步轨迹")
    p.add_argument("--quick",action="store_true",help="只检查归档、主要统计、物理账本摘要与恢复签名")
    p.add_argument("--physical",action="store_true",help="按归档动作逐步重建全部主试和万步轨迹")
    p.add_argument("--jobs",type=int,default=3)
    args=p.parse_args()
    if args.jobs<1 or args.quick and (args.sdk or args.replay):
        p.error("检查参数不兼容")
    if args.sdk:
        sdk_dependencies(p)
    manifest()
    statistics()
    reference=recover()
    tmp=HERE/".runtime"
    if not args.quick:
        tmp.mkdir(exist_ok=True)
        subprocess.run([sys.executable,"-B","check218.py"],cwd=HERE,check=True)
        subprocess.run([sys.executable,"-B","-m","unittest","discover"],cwd=HERE,check=True,
                       env=dict(os.environ,TMPDIR=str(tmp),MEM0_TELEMETRY="false"))
    if args.physical and not args.replay:
        subprocess.run([sys.executable,"-B","census218.py","--jobs",str(args.jobs),"--check"],
                       cwd=HERE,check=True)
    if args.sdk or args.replay:
        rerun(args.replay,args.sdk,args.jobs,reference)
    print("Alpha 218 verified",flush=True)


if __name__=="__main__":
    main()
