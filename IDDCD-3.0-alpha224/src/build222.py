"""Build portable Alpha 222 artifacts locally. Only explicit source/experiment files enter ZIPs."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import subprocess
import sys

from build221 import CODE as PREVIOUS, INIT, put, invoke
from data219 import HERE,digest
from kernel222 import FILES,study_id

BASE="IDDCD-3.0-Alpha-222"
CODE=(*PREVIOUS,"run221.py","run222.py",*FILES,"example222.py","example_world222.json")
UNIT=("test_network222.py","test_rival222.py","test_guard222.py")
EXTRA=("model222.md","runtime222.mmd","guard222.py","letta_check215.mjs",*UNIT)
START=b'''import sys
if sys.argv[1:2] == ["example"]:
    del sys.argv[1]
    from example222 import main
else:
    from run222 import main
main()
'''


def files():
    if (HERE/".git").is_dir():
        names=subprocess.check_output(["git","ls-files","-z"],cwd=HERE).decode().rstrip("\0").split("\0")
    else:
        names=[x.split("  ",1)[1] for x in (HERE/"SHA256SUMS222").read_text().splitlines()]
    for name in names:
        path=HERE/name
        if (not path.is_file() or path.is_symlink() or Path(name).is_absolute() or ".." in Path(name).parts
            or not path.resolve().is_relative_to(HERE) or any(q in (".git",".runtime",".venv","__pycache__")
               for q in Path(name).parts) or name.endswith((".sqlite",".db",".zip",".pyz",".env",".pyc"))):
            raise ValueError(("not an exportable input",name))
    return set(names)


def selection(research):
    tracked=files()
    shared={n for n in tracked if n.startswith(("definitions/","vendor/","sdk/"))}
    chosen=set(CODE+EXTRA)|shared
    if research:
        frozen=json.loads((HERE/"frozen221.json").read_text())["files"]
        chosen.update(frozen)
        chosen.update(n for n in tracked if (n.endswith(".py") or "222" in Path(n).name
                       or n in ("frozen221.json","README221.md","Alpha-221-notes.md","model221.md",
                                "alerts221.json","audit221.md","runtime221.mmd")))
        chosen.update(("README222.md","Alpha-222-notes.md","verify222.py","runs222.jsonl.gz",
            "audit222.jsonl.gz","guard222.jsonl.gz","rival222.jsonl.gz","mechanism222.jsonl.gz",
            "integer222.json","results222.json","replay222.json","cost222.json"))
        chosen.discard("SHA256SUMS222")
    if chosen-tracked-set(INIT):
        raise ValueError(("missing tracked input",sorted(chosen-tracked-set(INIT))))
    return sorted(chosen|set(INIT))


def get(n):
    return b"" if n in INIT else (HERE/n).read_bytes()


def example(answer):
    sample=json.loads(answer)
    if (sample["steps"]!=2240 or sample["cut"]!=1024 or sample["network"]["teacher_live"]
        or sample["first_changed_command"]["step"]!=1165
        or (sample["first_changed_command"]["actual"],sample["first_changed_command"]["external_off"])!=(3,2)):
        raise ValueError("packaged demonstration did not reproduce")
    return sample


def app(dest):
    out=dest/(BASE+".pyz")
    with TemporaryDirectory(dir=dest) as root:
        p=Path(root)/out.name
        with ZipFile(p,"w") as z:
            for name in sorted(set(CODE+INIT)):
                put(z,name,get(name))
            put(z,"__main__.py",START)
        status=json.loads(invoke(root,p,"demo","--until","12","--mode","adaptive222").splitlines()[-1])
        if status["study"]!=study_id() or status["settled"]!=12:
            raise ValueError("different portable runtime")
        example(invoke(root,p,"example","--json"))
        p.replace(out)
    return out


def release(dest,research):
    slug=BASE+("-research" if research else "-model")
    out=dest/(slug+".zip")
    prefix=slug+("/experiment" if research else "")
    with TemporaryDirectory(dir=dest) as temp:
        root=Path(temp)/prefix
        p=Path(temp)/out.name
        with ZipFile(p,"w",allowZip64=True) as z:
            lines=[]
            members=selection(research)
            if research:
                intro=("# IDDCD 3.0 Alpha 222\n\n请先打开[简短记录](experiment/Alpha-222-notes.md)"
                       "或[复现实验说明](experiment/README222.md)。所有命令在 `experiment` 目录内运行。"
                       "下级目录的 `README.md` 是旧版封存输入，保留原文。\n")
                put(z,slug+"/README.md",intro.encode())
            else:
                members=["README.md",*members]
            for name in members:
                data=(HERE/"model-guide222.md").read_bytes() if name=="README.md" and not research else get(name)
                lines.append(sha256(data).hexdigest()+"  "+name)
                put(z,prefix+"/"+name,data)
            manifest="SHA256SUMS222" if research else "SNAPSHOT.sha256"
            put(z,prefix+"/"+manifest,("\n".join(lines)+"\n").encode())
        with ZipFile(p) as z:
            if len(z.namelist())!=len(set(z.namelist())) or z.testzip() is not None:
                raise ValueError("duplicate name or CRC failure")
            z.extractall(temp)
        for line in (root/manifest).read_text().splitlines():
            value,name=line.split("  ",1)
            if digest(root/name)!=value:
                raise RuntimeError("changed file "+name)
        before=example(invoke(temp,root/"example222.py","--json","--export",str(Path(temp)/"learned.json")))
        if research:
            invoke(temp,root/"verify222.py","--quick")
            invoke(temp,root/"theory222.py","--check")
        else:
            subprocess.run([sys.executable,"-BES","-m","unittest",*(n[:-3] for n in UNIT)],
                           cwd=root,timeout=1800,check=True)
            # Make the demo and controller prove that a new recipient is operational
            # even in a fresh process with the donor module physically absent.
            (root/"rival222.py").rename(root/"rival222.source")
            result=json.loads(invoke(temp,root/"example222.py","--json","--import",str(Path(temp)/"learned.json")))
            if result["teaching"] or result["network"]["imported"]!=before["export_at_cut"]:
                raise RuntimeError("unexpected supervision on transplant")
        p.replace(out)
    return out


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("kind",choices=("app","model","research","all"))
    parser.add_argument("--out",type=Path,default=HERE.parent)
    options=parser.parse_args()
    options.out.mkdir(parents=True,exist_ok=True)
    for kind in ("app","model","research"):
        if options.kind in (kind,"all"):
            p=app(options.out) if kind=="app" else release(options.out,kind=="research")
            print(p,digest(p),p.stat().st_size,flush=True)
