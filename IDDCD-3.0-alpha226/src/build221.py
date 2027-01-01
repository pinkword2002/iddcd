"""Build isolated, deterministic local Alpha 221 packages; never publish a release."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZIP_DEFLATED,ZipInfo
import hashlib
import json
import subprocess
import sys

from build220 import APP,INIT
from data219 import HERE,digest,save_json

NAME="IDDCD-3.0-Alpha-221"
CODE=(*APP,"run220.py","kernel221.py","mind221.py","belief221.py","params221.py","world221.py",
      "definitions/IDDCD-core-designs.md","definitions/IDDCD-six-way-interaction.md")
LARGE=("matrix221.jsonl.gz","retention221.jsonl.gz","sustained221.jsonl.gz")
RESERVED=("SHA256SUMS221","PORTABLE221")


def put(z,member,content):
    info=ZipInfo(member,date_time=(2026,12,30,0,0,0))
    info.external_attr=0o100644<<16
    z.writestr(info,content,compress_type=ZIP_DEFLATED,compresslevel=6)


def invoke(cwd,script,*arguments):
    path=Path(script).resolve()
    # Zip application works with isolated search paths. The project's sources
    # need the script directory enabled, not site packages.
    switches="-BIS" if path.suffix==".pyz" else "-BES"
    p=subprocess.run([sys.executable,switches,str(path),*arguments],cwd=cwd,capture_output=True,
                     text=True,timeout=1800)
    if p.returncode:
        raise RuntimeError((script,arguments,p.stderr[-1500:]))
    return p.stdout


def app(target):
    with ZipFile(target,"w") as z:
        for name in CODE:
            put(z,name,(HERE/name).read_bytes())
        for name in INIT:
            put(z,name,b"")
        put(z,"__main__.py",(HERE/"run221.py").read_bytes())
    with TemporaryDirectory() as directory:
        for mode in ("shadow","adaptive220","adaptive221"):
            flags=["demo","--scene","wide48","--seed","32100055","--until","376","--mode",mode]
            zipped=json.loads(invoke(directory,target,*flags).splitlines()[-1])
            source=json.loads(invoke(directory,HERE/"run221.py",*flags).splitlines()[-1])
            if zipped!=source or zipped["settled"]!=376 or zipped["mode"]!=mode:
                raise ValueError(("different portable runtime",mode))
            if mode=="adaptive221" and not zipped["progress221"]["changes"]:
                raise ValueError("no contradictory observation in smoke test")
    print(target,digest(target),flush=True)


def names():
    if (HERE/".git").is_dir():
        result=subprocess.check_output(["git","ls-files","-z"],cwd=HERE)
        files=result.decode("utf8").rstrip("\0").split("\0")
    else:
        files=[t.split("  ",1)[1] for t in (HERE/"SHA256SUMS221").read_text().splitlines()]
    paths=[]
    for f in files:
        p=HERE/f
        if f in RESERVED:
            continue
        if (p.is_symlink() or not p.resolve().is_relative_to(HERE) or not p.is_file() or
            Path(f).parts[0].startswith((".venv",".runtime",".git/")) or
            p.suffix in (".db",".sqlite",".secrets",".env",".pyc",".zip",".pyz")):
            raise ValueError(("non-releasable artifact",f))
        paths.append(f)
    return sorted(paths)


def release(destination,portable):
    files=names()
    required={"README221.md","Alpha-221-notes.md","model221.md","results221.json",
              "verify221.py","frozen221.json","replay221.py","replay221.json",
              *json.loads((HERE/"frozen221.json").read_bytes())["files"]}
    if not portable:
        required.update(LARGE)
    if required-set(files):
        raise ValueError(sorted(required-set(files)))
    prefix=NAME+("-replay" if portable else "")
    target=destination/(prefix+".zip")
    lines=[]
    if portable:
        files=[p for p in files if p not in LARGE]
    with ZipFile(target,"w",allowZip64=True) as z:
        for p in files:
            data=(HERE/p).read_bytes()
            lines.append(hashlib.sha256(data).hexdigest()+"  "+p)
            put(z,prefix+"/"+p,data)
        if portable:
            info=("Alpha 221 replay pack. Only the three full main action archives below "
                  "are omitted. Their hashes are recorded in results221.json.\n"+
                  "\n".join(LARGE)+"\n").encode()
            put(z,prefix+"/PORTABLE221",info)
            lines.append(hashlib.sha256(info).hexdigest()+"  PORTABLE221")
        log=("\n".join(lines)+"\n").encode()
        put(z,prefix+"/SHA256SUMS221",log)
        if not portable and (HERE/".git").is_dir():
            (HERE/"SHA256SUMS221").write_bytes(log)
    with TemporaryDirectory() as root:
        with ZipFile(target) as z:
            if z.testzip() is not None:
                raise ValueError("broken CRC")
            z.extractall(root)
        extracted=Path(root)/prefix
        invoke(root,extracted/"verify221.py","--quick")
        invoke(root,extracted/"run221.py","demo","--until","356","--scene","pulses",
               "--mode","adaptive221","--seed","32100055")
        invoke(root,extracted/"replay221.py","--case","probe","--rows","1")
    print(target,digest(target),flush=True)
    return target


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("target",choices=("app","portable","full","all"))
    p.add_argument("--out",type=Path,default=HERE.parent)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    made=[]
    if args.target in ("app","all"):
        out=args.out/(NAME+".pyz")
        app(out)
        made.append(out)
    if args.target in ("portable","all"):
        made.append(release(args.out,True))
    if args.target in ("full","all"):
        made.append(release(args.out,False))
    if args.target=="all":
        (args.out/(NAME+".sha256")).write_text("".join(digest(f)+"  "+f.name+"\n" for f in made))

