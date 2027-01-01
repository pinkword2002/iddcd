"""Deterministic Alpha 225 releases. No credentials, run folders or live journals."""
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
from data219 import HERE,digest
from kernel225 import FILES,study_id

BASE="IDDCD-3.0-Alpha-225"
MANIFEST="SHA256SUMS225"
CODE=(*build224.CODE,*FILES,"iddcd225.py","example225.py","example_world225.json")
TESTS=("test_public225","test_value225","test_theory225")
EXTRA=("model-guide225.md","model225.md","runtime225.mmd","policy225.md","theory225.md",
       "theory225.py","theory225.json","core225.sha256",*(name+".py" for name in TESTS))
DEMO="88bf573339b03dfdae9aaa3af7233a1a1f42de3886f8f75acbacdc23d773fd7e"
IMPORT="8ed2eb8abf7b1bec0c0b5f440208b16ee9751ee3e329fd432abb1d6feb27ea55"
ENTRY=b'''import sqlite3
import sys
from iddcd225 import main
try:
    main()
except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
    print(f"Alpha 225: {exc}",file=sys.stderr)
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
    local=(HERE/".git").is_dir()
    if kind=="app":
        chosen=set(CODE+INIT)
    else:
        if local:
            tracked=build223.files()
            portable=set(build224.selection(False))
        else:
            path=HERE/MANIFEST
            if not path.exists():
                raise ValueError("use the full research distribution to rebuild")
            tracked={s.split("  ",1)[1] for s in path.read_text().splitlines()}
            portable=set(build223.CODE+build223.EXTRA+build224.CODE+build224.EXTRA+INIT)|{
                x for x in tracked if x.startswith(("sdk/","definitions/","vendor/"))}
        chosen=portable|set(CODE+EXTRA+INIT)
        if kind in ("research","handoff"):
            if local:
                chosen.update(build224.selection(True))
                chosen.update(n for n in tracked if "225" in Path(n).name or n=="handoff226.md")
            else:
                chosen.update(tracked)
            required={"verify225.py","Alpha-225-notes.md","comparison225.md","README225.md",
                      "stats225.json","check225.json","indexes225.sha256","handoff226.md"}
            if kind=="research":
                required.update(("trials225.jsonl.gz","transfer225.jsonl.gz","runs224.jsonl.gz"))
            if required-chosen:
                raise ValueError(("missing data or source",sorted(required-chosen)))
            if kind=="handoff":
                # The old core locks also hash three historical data files.
                light={"attribution220.jsonl.gz","audit220.jsonl.gz","develop221.jsonl.gz",
                       "fork223.jsonl.gz","horizon224_v224.jsonl.gz","forecast225.jsonl.gz"}
                if light-chosen:
                    raise ValueError(("missing handoff inputs",sorted(light-chosen)))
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
    s=q["summary"]
    if not (q["version"]=="225" and q["steps"]==2240 and q["cut"]==1024 and
            q["examples"]==4012 and q["action_digest"]==DEMO and q["after"]["severe"]==149
            and (q["opened"],s["windows192"],s["pending192"])==(66,59,7) and
            q["retained"]==2 and q["links"]==1 and
            q["first_nonzero_credit"]["start"]==1048):
        raise ValueError("changed donor demo")


def imported(row):
    q=json.loads(row)
    if not (q["action_digest"]==IMPORT and q["steps"]==2240 and q["cut"]==768 and
            q["examples"]==q["authorized_at_import"]==0 and q["imported"]==2 and
            q["summary"]["changed_pair"]==5 and q["after"]["severe"]==319):
        raise ValueError("changed recipient demo")


def smoke(temp,file,root=None):
    m=json.loads(invoke(temp,file,"demo","--mode","adaptive225","--scene","wide48",
                   "--seed","32500012","--until","16").splitlines()[-1])
    if (m.get("study"),m["mode"],m["settled"],m["version"])!=(study_id(),"adaptive225",16,"225"):
        raise RuntimeError("wrong public runtime")
    target=Path(temp)/"learned.json"
    demo(invoke(temp,file,"example","--export",str(target),"--json"))
    obj=json.loads(target.read_bytes())
    if set(obj)!={"format","rules","links"} or obj["links"]!=[[0,1]]:
        raise RuntimeError("unexpected packet")
    if root is not None:
        # This is the extracted disposable release, never the workspace.
        (root/"rival222.py").rename(root/"rival222.nonruntime")
    imported(invoke(temp,file,"example","--import",str(target),"--json"))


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
        archive.replace(output)
    return output


def bundle(dest,kind):
    small=kind=="model"
    title="IDDCD-3.0-Alpha-226-handoff" if kind=="handoff" else BASE+"-"+kind
    folder=title if small else title+"/src"
    output=dest/(title+".zip")
    manifest="SNAPSHOT.sha256" if small else MANIFEST
    members=selection(kind)
    with TemporaryDirectory(dir=dest) as temp:
        root=Path(temp)/folder
        archive=Path(temp)/output.name
        with ZipFile(archive,"w",allowZip64=True) as z:
            if not small:
                intro=("# IDDCD 3.0 Alpha 225\n\n[简短研究记录](src/Alpha-225-notes.md)"
                       " · [对照结果](src/comparison225.md) · [模型图](src/model225.md)"
                       " · [复核方法](src/README225.md) · [接续 226](src/handoff226.md)\n\n"
                       "请在 src 目录运行脚本。src/README.md 是用于复核的历史资料。\n")
                if kind=="handoff":
                    intro+="\n这是交接精简包。保留源码、摘要、历史核心校验所需轨迹及 225 首批预测档案。请先运行 python3 -BES verify225.py --core。完整重算请用研究包。\n"
                put(z,title+"/README.md",intro.encode("utf8"))
            checks=[]
            for name in (["README.md",*members] if small else members):
                blob=build223.get("model-guide225.md" if small and name=="README.md" else name)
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
            smoke(temp,root/"iddcd225.py",root)
        else:
            invoke(temp,root/"verify225.py","--core" if kind=="handoff" else "--quick")
            demo(invoke(temp,root/"iddcd225.py","example","--json"))
        archive.replace(output)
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
