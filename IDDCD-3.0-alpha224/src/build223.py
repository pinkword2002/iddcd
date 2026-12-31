"""Deterministic research archive, source archive, and isolated standard-library application."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import subprocess
import sys

from build221 import INIT,put,invoke
from build222 import CODE as PREVIOUS
from data219 import HERE,digest
from kernel223 import FILES,study_id


BASE="IDDCD-3.0-Alpha-223"
CODE=(*PREVIOUS,"run223.py",*FILES,"example223.py","iddcd223.py")
UNIT=("test_network222.py","test_rival222.py","test_rights223.py","test_rival223.py",
      "test_theory223.py","test_theory223_bridge.py","test_safeguards223.py","test_interface223.py")
EXTRA=("safeguards223.py","data219.py","play223.py","player223.template.html","model222.md","runtime222.mmd",
       "model223.md","runtime223.mmd","policy223.md","model-guide223.md","forecast223.py",
       "rival223.py","letta_check215.mjs","theory223.md","theory223.py","theory223.json",*UNIT)
BOOT=b'''import sys
if sys.argv[1:2]==["example"]:
    del sys.argv[1]
    from example223 import main
else:
    from iddcd223 import main
main()
'''
EXAMPLE="c4c63f6573e4fdc42935bd9ca251b92209efae2ade95695a6d7b80a68222d9de"


def files():
    if (HERE/".git").is_dir():
        raw=subprocess.check_output(["git","ls-files","-z"],cwd=HERE)
        names=raw.decode().rstrip("\0").split("\0")
    else:
        names=[line.split("  ",1)[1] for line in (HERE/"SHA256SUMS223").read_text().splitlines()]
    for name in names:
        path=HERE/name
        if (not path.is_file() or path.is_symlink() or Path(name).is_absolute() or ".." in Path(name).parts
            or not path.resolve().is_relative_to(HERE) or any(q in (".git",".runtime",".venv","__pycache__")
               for q in Path(name).parts) or name.endswith((".sqlite",".db",".zip",".pyz",".env",".pyc"))):
            raise ValueError(("invalid source",name))
    return set(names)


def selection(research):
    tracked=files()
    shared={n for n in tracked if n.startswith(("definitions/","vendor/","sdk/"))}
    chosen=set(CODE+EXTRA)|shared
    if research:
        chosen.update(json.loads((HERE/"frozen221.json").read_bytes())["files"])
        chosen.update(n for n in tracked if (n.endswith(".py") or "222" in Path(n).name
                    or "223" in Path(n).name or n in ("frozen221.json","README221.md",
                         "Alpha-221-notes.md","model221.md","runtime221.mmd","alerts221.json","audit221.md")))
        chosen.update(("README223.md","Alpha-223-notes.md","verify223.py","runs223.jsonl.gz",
           "results223.json","replay223.json","audit_rights223.json","cost223.json","rival223.jsonl.gz","audit223.jsonl.gz",
           "fork223.jsonl.gz","forecast223.jsonl.gz","repeat223.jsonl.gz",
           "repeat223.json","repeat223.md","fork223.json","forecast223.json","forecast223.md",
           "growth223.jsonl.gz","growth223.json","growth223_check.json","growth223.md",
           "duration223.jsonl.gz","duration223.json","duration223.md",
           "integer223.json","risk223.json","comparison223.md","lineage223.json","limits223.md"))
        chosen.discard("SHA256SUMS223")
        chosen.discard("SHA256SUMS222")
    if chosen-tracked-set(INIT):
        raise ValueError(("untracked inputs",sorted(chosen-tracked-set(INIT))))
    return sorted(chosen|set(INIT))


def get(n):
    return b"" if n in INIT else (HERE/n).read_bytes()


def example(answer):
    r=json.loads(answer)
    if (r["steps"]!=2240 or r["cut"]!=1024 or r["action_digest"]!=EXAMPLE or r["network"]["teacher_live"]
            or r["first_change"]["step"]!=1165 or r["example"]["start"]!=1162 or
            r["example"]["end"]!=1173 or r["rules_retained"]!=1):
        raise RuntimeError("different example")
    return r


def app(dest):
    target=dest/(BASE+".pyz")
    with TemporaryDirectory(dir=dest) as root:
        path=Path(root)/target.name
        with ZipFile(path,"w") as z:
            for n in sorted(set(CODE+INIT)):
                put(z,n,get(n))
            put(z,"__main__.py",BOOT)
        status=json.loads(invoke(root,path,"demo","--until","12","--mode","adaptive223").splitlines()[-1])
        if (status["study"]!=study_id() or status["settled"]!=12 or status["version"]!="223" or
                status["mode"]!="adaptive223" or status["base_mode"]!="adaptive222"):
            raise RuntimeError("wrong portable build")
        example(invoke(root,path,"example","--json"))
        path.replace(target)
    return target


def release(dest,research):
    folder=BASE+("-research" if research else "-model")
    out=dest/(folder+".zip")
    base=folder+("/experiment" if research else "")
    with TemporaryDirectory(dir=dest) as temp:
        root=Path(temp)/base
        path=Path(temp)/out.name
        with ZipFile(path,"w",allowZip64=True) as z:
            members=selection(research)
            if research:
                intro=("# IDDCD 3.0 Alpha 223\n\n[简短研究记录](experiment/Alpha-223-notes.md)"
                       " · [模型与公式](experiment/model223.md) · [复现指南](experiment/README223.md)\n\n"
                       "请在 `experiment` 目录下执行脚本。其 `README.md` 为历史封存输入。\n")
                put(z,folder+"/README.md",intro.encode())
            else:
                members=["README.md",*members]
            lines=[]
            for name in members:
                data=get("model-guide223.md") if name=="README.md" and not research else get(name)
                lines.append(sha256(data).hexdigest()+"  "+name)
                put(z,base+"/"+name,data)
            manifest="SHA256SUMS223" if research else "SNAPSHOT.sha256"
            put(z,base+"/"+manifest,("\n".join(lines)+"\n").encode())
        with ZipFile(path) as z:
            if len(set(z.namelist()))!=len(z.namelist()) or z.testzip() is not None:
                raise RuntimeError("duplicate or damaged file")
            z.extractall(temp)
        for line in (root/manifest).read_text().splitlines():
            key,name=line.split("  ",1)
            if digest(root/name)!=key:
                raise RuntimeError("bad source "+name)
        learned=Path(temp)/"rules.json"
        demo=example(invoke(temp,root/"example223.py","--json","--export",str(learned)))
        if research:
            invoke(temp,root/"verify223.py","--quick")
            invoke(temp,root/"theory223.py","--check")
        else:
            subprocess.run([sys.executable,"-BES","-m","unittest",*(n[:-3] for n in UNIT)],
                           cwd=root,timeout=1800,check=True)
            # The cold recipient has no access to the original demonstration implementation.
            (root/"rival222.py").rename(root/"rival222.source")
            result=json.loads(invoke(temp,root/"example223.py","--json","--import",str(learned)))
            if (result["teaching"] or result["network"]["imported"]!=demo["rules_retained"]
                    or result["authorized_at_import"]!=0):
                raise RuntimeError("transfer unexpectedly required its teacher or imported credit")
        path.replace(out)
    return out


if __name__=="__main__":
    opt=ArgumentParser()
    opt.add_argument("kind",choices=("app","model","research","all"))
    opt.add_argument("--out",type=Path,default=HERE.parent)
    args=opt.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    for k in ("app","model","research"):
        if args.kind in ("all",k):
            out=app(args.out) if k=="app" else release(args.out,k=="research")
            print(out.name,digest(out),out.stat().st_size,flush=True)
