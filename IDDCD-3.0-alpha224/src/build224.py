"""Build and reopen three deterministic, local Alpha 224 distributions."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import subprocess
import sys

from build221 import INIT,put,invoke
import build223 as base
from data219 import HERE,digest
from kernel224 import FILES,study_id


BASE="IDDCD-3.0-Alpha-224"
MANIFEST="SHA256SUMS224"
CODE=(*base.CODE,*FILES,"iddcd224.py","example224.py","example_world224.json")
TESTS=("test_public224","test_theory224","test_value224","test_rival224")
EXTRA=("model-guide224.md","model224.md","runtime224.mmd","policy224.md","rival224.py",
       "theory224.py","theory224.md","theory224.json","horizon224_plan.md",
       *(name+".py" for name in TESTS))
EXPECTED="99f096053c13aaccd75a38f9cf08807f83cfc92c32b2b953c137d342d79be414"
ENTRY=b'''import sqlite3
import sys
from iddcd224 import main
try:
    main()
except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
    print(f"Alpha 224: {exc}",file=sys.stderr)
    sys.exit(2)
'''


def selection(research):
    if (HERE/".git").is_dir():
        tracked=base.files()
        chosen=set(base.selection(research))|set(CODE+EXTRA+INIT)
        if research:
            chosen.update(x for x in tracked if "224" in Path(x).name)
            chosen.update(("results224.json","runs224.jsonl.gz","physics224.json",
                "ledger224.json","integer224.json","comparison224.md","README224.md",
                "Alpha-224-notes.md","verify224.py","prospect224.json","prospect224.jsonl.gz"))
        if chosen-tracked-set(INIT):
            raise ValueError(("uncommitted release input",sorted(chosen-tracked-set(INIT))))
    else:
        tracked={line.split("  ",1)[1] for line in (HERE/MANIFEST).read_text().splitlines()}
        chosen=(tracked if research else
                set(base.CODE+base.EXTRA+CODE+EXTRA+INIT)|
                {n for n in tracked if n.startswith(("definitions/","vendor/","sdk/"))})
    if MANIFEST in chosen or (not research and "README.md" in chosen):
        raise ValueError("unexpected generated member")
    for name in chosen:
        path=HERE/name
        if (Path(name).is_absolute() or ".." in Path(name).parts or
            not path.resolve().is_relative_to(HERE) or path.is_symlink() or
            (not path.is_file() and name not in INIT) or
            any(part in (".git",".venv",".runtime",".codex","__pycache__") for part in Path(name).parts) or
            name.endswith((".zip",".pyz",".sqlite",".env",".db",".pyc"))):
            raise ValueError(("invalid member",name))
    return sorted(chosen)


def example(output):
    data=json.loads(output)
    q=data["summary"]
    if (data["steps"]!=2240 or data["cut"]!=1024 or data["action_digest"]!=EXPECTED or
            data["examples"]!=4060 or data["first_difference"]["start"]!=1206 or
            data["retained"]!=2 or q["complete"]!=54 or q["delayed"]!=54 or
            (q["verified_diff"],q["certified_same"],q["unknown"])!=(15,29,24)):
        raise RuntimeError("development episode diverged")
    return data


def smoke(folder,script):
    q=json.loads(invoke(folder,script,"demo","--mode","adaptive224","--seed","32400012",
               "--scene","wide48","--until","16").splitlines()[-1])
    if not (q["mode"]=="adaptive224" and q["base_mode"]=="adaptive222" and
            q["study"]==study_id() and q["version"]=="224" and q["settled"]==16):
        raise RuntimeError("wrong portable policy or build")
    learned=Path(folder)/"export.json"
    example(invoke(folder,script,"example","--json","--export",str(learned)))
    return learned


def inspect(path):
    with ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())) or z.testzip() is not None:
            raise RuntimeError("duplicate or damaged member")


def application(dest):
    output=dest/(BASE+".pyz")
    with TemporaryDirectory(dir=dest) as folder:
        path=Path(folder)/output.name
        with ZipFile(path,"w") as z:
            for name in sorted(set(CODE+INIT)):
                put(z,name,base.get(name))
            put(z,"__main__.py",ENTRY)
        inspect(path)
        smoke(folder,path)
        path.replace(output)
    return output


def bundle(dest,research):
    label=BASE+("-research" if research else "-model")
    base_dir=label+("/experiment" if research else "")
    output=dest/(label+".zip")
    members=selection(research)
    manifest=MANIFEST if research else "SNAPSHOT.sha256"
    with TemporaryDirectory(dir=dest) as folder:
        root=Path(folder)/base_dir
        path=Path(folder)/output.name
        with ZipFile(path,"w",allowZip64=True) as z:
            if research:
                intro=("# IDDCD 3.0 Alpha 224\n\n[简短研究记录](experiment/Alpha-224-notes.md)"
                    " · [对照结果](experiment/comparison224.md) · [模型结构](experiment/model224.md)"
                    " · [复现说明](experiment/README224.md)\n\n"
                    "请在 `experiment` 下运行脚本。`experiment/README.md` 为旧版封存资料。\n")
                put(z,label+"/README.md",intro.encode())
            else:
                members=["README.md",*members]
            checks=[]
            for member in members:
                data=base.get("model-guide224.md" if member=="README.md" and not research else member)
                put(z,base_dir+"/"+member,data)
                checks.append(sha256(data).hexdigest()+"  "+member)
            put(z,base_dir+"/"+manifest,("\n".join(checks)+"\n").encode())
        inspect(path)
        with ZipFile(path) as z:
            z.extractall(folder)
        for line in (root/manifest).read_text().splitlines():
            checksum,name=line.split("  ",1)
            if digest(root/name)!=checksum:
                raise RuntimeError("damaged member "+name)
        script=root/"iddcd224.py"
        rules=smoke(folder,script)
        if research:
            invoke(folder,root/"verify224.py","--quick")
            invoke(folder,root/"theory224.py","--check")
        else:
            subprocess.run([sys.executable,"-BES","-m","unittest",*TESTS],
                           cwd=root,timeout=1800,check=True)
            (root/"rival222.py").rename(root/"rival222.source")
            v=json.loads(invoke(folder,script,"example","--import",str(rules),"--json"))
            if (v["imported"],v["authorized_at_import"],v["examples"],v["cut"])!=(2,0,0,0):
                raise RuntimeError("imported credit, authority or new teaching")
        path.replace(output)
    return output


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("target",choices=("app","model","research","all"))
    cli.add_argument("--out",type=Path,default=HERE.parent)
    opt=cli.parse_args()
    opt.out.mkdir(parents=True,exist_ok=True)
    for kind in ("app","model","research"):
        if opt.target in ("all",kind):
            path=application(opt.out) if kind=="app" else bundle(opt.out,kind=="research")
            print(path.name,digest(path),path.stat().st_size,flush=True)
