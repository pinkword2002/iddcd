"""Deterministic Alpha 226 releases. No credentials, run folders or live journals."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import subprocess
import sys
from build221 import INIT,put,invoke
import build223
import build224
import build225
from data219 import HERE,digest
from kernel226 import FILES,study_id

BASE="IDDCD-3.0-Alpha-226"
MANIFEST="SHA256SUMS226"
CODE=(*build225.CODE,*FILES,"iddcd226.py","example226.py","example_world226.json")
TESTS=("test_core226","test_theory226")
EXTRA=("model-guide226.md","model226.md","runtime226.mmd","policy226.md","theory226.md",
       "theory226.py","theory226.json","core226.sha256",*(name+".py" for name in TESTS))
DEMO="1991c265005097883b6b89fe993cdae011031267ec02acdc2f7ff18dccd60a58"
ENTRY=b'''import sqlite3
import sys
from iddcd226 import main
try:
    main()
except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
    print(f"Alpha 226: {exc}",file=sys.stderr)
    sys.exit(2)
'''
KINDS=("app","model","research","handoff")


def check_path(name):
    p=HERE/name
    if (not name or Path(name).is_absolute() or ".." in Path(name).parts
            or p.is_symlink() or not p.resolve().is_relative_to(HERE)
            or not p.is_file() and name not in INIT
            or any(x in (".venv",".runtime",".git","__pycache__",".codex") for x in Path(name).parts)
            or name.endswith((".env",".pyc",".zip",".pyz",".db",".sqlite",".bak"))):
        raise RuntimeError("invalid release member "+str(name))


def selection(kind):
    if kind not in KINDS:
        raise ValueError(kind)
    if kind=="app":
        chosen=set(CODE+INIT)
    else:
        local=(HERE/".git").is_dir()
        if local:
            tracked=build223.files()
            chosen=set(build225.selection("model" if kind=="model" else "research"))
        else:
            if not (HERE/MANIFEST).exists():
                raise ValueError("rebuild requires the research distribution")
            tracked={s.split("  ",1)[1] for s in (HERE/MANIFEST).read_text().splitlines()}
            if kind=="model":
                chosen=set(build223.CODE+build223.EXTRA+build224.CODE+build224.EXTRA+
                           build225.CODE+build225.EXTRA+INIT)|{
                           x for x in tracked if x.startswith(("sdk/","definitions/","vendor/"))}
            else:
                chosen=set(tracked)
        chosen.update(CODE+EXTRA+INIT+("handoff226.md",))
        if kind in ("research","handoff"):
            chosen.update(x for x in tracked if "226" in Path(x).name or x=="handoff227.md")
            required={"verify226.py","Alpha-226-notes.md","comparison226.md","README226.md",
                      "stats226.json","check226.json","indexes226.sha256","handoff227.md",
                      "score226.json","replay226.jsonl.gz","duration226.json","school226.json",
                      "trials226.jsonl.gz","duration226.jsonl.gz","school226.jsonl.gz"}
            if required-chosen:
                raise RuntimeError(("missing final evidence",sorted(required-chosen)))
            if kind=="handoff":
                light={"attribution220.jsonl.gz","audit220.jsonl.gz","develop221.jsonl.gz",
                       "fork223.jsonl.gz","horizon224_v224.jsonl.gz","forecast225.jsonl.gz",
                       "replay226.jsonl.gz"}
                if light-chosen:
                    raise RuntimeError(("missing compact evidence",sorted(light-chosen)))
                chosen={n for n in chosen if not n.endswith(".jsonl.gz") or n in light}
        if chosen-tracked-set(INIT):
            raise RuntimeError(("untracked release source",sorted(chosen-tracked-set(INIT))))
    if MANIFEST in chosen or ("README.md" in chosen and kind=="model"):
        raise ValueError("generated member present")
    for name in chosen:
        check_path(name)
    return sorted(chosen)


def demo(row):
    q=json.loads(row)
    z=q["summary"]
    if not (q["version"]=="226" and q["steps"]==3904 and q["cut"]==1024 and
            q["samples"]==4008 and q["action_digest"]==DEMO and q["after"]["severe"]==41
            and z["program"]["expr"]==[2,0,24,-1] and z["program"]["ties"]==3
            and z["release"]["right_count"]==1917 and z["release"]["released"]==41
            and q["events"]["release"]["step"]==1066):
        raise ValueError("changed portable demo")


def smoke(temp,file):
    for requested in ("adaptive226","shadow"):
        opt=["--mode",requested] if requested=="adaptive226" else []
        m=json.loads(invoke(temp,file,"demo",*opt,"--scene","wide48",
                       "--seed","32600404","--until","16").splitlines()[-1])
        if (m.get("study"),m["mode"],m["settled"],m["version"])!=(study_id(),requested,16,"226"):
            raise RuntimeError("wrong public runtime")
    demo(invoke(temp,file,"example","--json"))


def deliver(archive,output):
    if output.exists():
        if not output.is_file() or digest(output)!=digest(archive):
            raise RuntimeError("different artifact already present, choose another output path")
    else:
        archive.replace(output)


def application(dest):
    output=dest/(BASE+".pyz")
    with TemporaryDirectory(dir=dest) as temp:
        archive=Path(temp)/output.name
        with ZipFile(archive,"w") as z:
            for name in selection("app"):
                put(z,name,build223.get(name))
            put(z,"__main__.py",ENTRY)
        build224.inspect(archive)
        smoke(temp,archive)
        deliver(archive,output)
    return output


def bundle(dest,kind):
    small=kind=="model"
    title="IDDCD-3.0-Alpha-227-handoff" if kind=="handoff" else BASE+"-"+kind
    folder=title if small else title+"/src"
    output=dest/(title+".zip")
    manifest="SNAPSHOT.sha256" if small else MANIFEST
    members=selection(kind)
    with TemporaryDirectory(dir=dest) as temp:
        root=Path(temp)/folder
        archive=Path(temp)/output.name
        with ZipFile(archive,"w",allowZip64=True) as z:
            if not small:
                intro=("# IDDCD 3.0 Alpha 226\n\n[简短研究记录](src/Alpha-226-notes.md)"
                       " · [对照结果](src/comparison226.md) · [模型图](src/model226.md)"
                       " · [复核方法](src/README226.md) · [接续 227](src/handoff227.md)\n\n"
                       "请在 src 目录运行脚本。src/README.md 是用于复核的历史资料。\n")
                if kind=="handoff":
                    intro+="\n这是交接精简包。保留源码、摘要、历史核心校验所需轨迹及 226 交互回放数据。请先运行 python3 -BES verify226.py --core。完整重算请用研究包。\n"
                put(z,title+"/README.md",intro.encode("utf8"))
            checks=[]
            for name in (["README.md",*members] if small else members):
                blob=build223.get("model-guide226.md" if small and name=="README.md" else name)
                put(z,folder+"/"+name,blob)
                checks.append(sha256(blob).hexdigest()+"  "+name)
            put(z,folder+"/"+manifest,("\n".join(checks)+"\n").encode())
        build224.inspect(archive)
        with ZipFile(archive) as z:
            z.extractall(temp)
        for line in (root/manifest).read_text().splitlines():
            expected,name=line.split("  ",1)
            if digest(root/name)!=expected:
                raise RuntimeError("member changed "+name)
        if small:
            subprocess.run([sys.executable,"-BES","-m","unittest",*TESTS],cwd=root,check=True)
            smoke(temp,root/"iddcd226.py")
        else:
            invoke(temp,root/"verify226.py","--core" if kind=="handoff" else "--quick")
            demo(invoke(temp,root/"iddcd226.py","example","--json"))
        deliver(archive,output)
    return output


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("kind",choices=(*KINDS,"all"))
    p.add_argument("--out",type=Path,default=HERE.parent)
    args=p.parse_args()
    dest=args.out.resolve()
    dest.mkdir(exist_ok=True,parents=True)
    for kind in KINDS:
        if args.kind in (kind,"all"):
            file=application(dest) if kind=="app" else bundle(dest,kind)
            print(file.name,digest(file),file.stat().st_size,flush=True)
