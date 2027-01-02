"""Build a deterministic, offline IDDCD 239 Python zip application or a source bundle."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path,PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import json,os,subprocess,sys

ROOT=Path(__file__).resolve().parent
TITLE="IDDCD-3.0-Alpha-239"
INIT={"vendor/__init__.py","vendor/mem0/__init__.py"}
MAIN=b"""import sqlite3,sys
from iddcd239 import main
try:
    main()
except (ValueError,RuntimeError,TypeError,ImportError,sqlite3.Error,OSError) as exc:
    print(f"Alpha 239 {exc}",file=sys.stderr)
    sys.exit(2)
"""

def sha(content):
    return sha256(content).hexdigest()

def lines(name):
    return (ROOT/name).read_text().splitlines()

def inputs():
    names=lines("app239.in")
    if names!=sorted(set(names)) or not INIT.issubset(names):
        raise ValueError("damaged application list")
    return names

def read(name):
    path=PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or name!=str(path) or "\\" in name:
        raise ValueError("not a portable name")
    if name in INIT:return b""
    real=ROOT/path
    if not real.resolve().is_relative_to(ROOT) or real.is_symlink():
        raise ValueError("unexpected redirection")
    return real.read_bytes()

def put(z,path,content):
    info=ZipInfo(path,date_time=(2027,1,1,0,0,0))
    info.external_attr=0o100644<<16
    z.writestr(info,content,compress_type=ZIP_DEFLATED,compresslevel=6)

def run(folder,target,*args):
    flags="-BIS" if target.suffix==".pyz" else "-BES"
    p=subprocess.run([sys.executable,flags,str(target),*args],cwd=folder,
                     capture_output=True,text=True,timeout=1200)
    if p.returncode:
        raise RuntimeError(str((args,p.stderr[-1500:])))
    return p.stdout.strip().splitlines()[-1]

def check(target):
    core=json.loads(read("core239.json"))
    meta=json.loads(read("demo239.json"))
    for path,expected in core["files"].items():
        if sha(read(path))!=expected:raise ValueError("changed frozen program "+path)
    with TemporaryDirectory() as d:
        for mode in ("shadow","adaptive239"):
            extra=["--mode",mode] if mode!="shadow" else []
            resp=json.loads(run(d,target,"demo",*extra,"--scene","pulses",
                                "--seed","33890294","--until","18"))
            if (resp["mode"],resp["version"],resp["settled"],resp["study"])!=(
                                    mode,"239",18,core["identity"]):
                raise ValueError("wrong runtime identity")
        x=json.loads(run(d,target,"example","--json"))
        if x!=meta:raise ValueError("worked example changed")
        print("runtime and cold demonstration verified",x["action_digest"])

def make_app(path):
    with ZipFile(path,"w") as z:
        for name in inputs():put(z,name,read(name))
        put(z,"__main__.py",MAIN)

def bundle(path,mode):
    if mode=="model":
        names=sorted(set(inputs())|{"pack239.py","app239.in","core239.json","demo239.json",
                                    "MODEL239.md"})
    elif mode in ("research","data"):
        names=lines(mode+"239.in")
        if mode=="research":
            names=sorted(set(names)|set(inputs())|{"research239.in","data239.in"})
    else:raise ValueError(mode)
    if len(names)!=len(set(names)):raise ValueError("duplicate paths")
    prefix=TITLE+"-"+mode+"/"
    manifest=[]
    with ZipFile(path,"w") as z:
        for name in names:
            blob=read(name)
            put(z,prefix+name,blob)
            manifest.append(sha(blob)+"  "+name+"\n")
        put(z,prefix+"SHA256SUMS",("".join(manifest)).encode())

def validate_bundle(path):
    with ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("duplicate members")
        manifest=z.namelist()[-1]
        root=manifest.removesuffix("SHA256SUMS")
        expected={manifest}
        for line in z.read(manifest).decode().splitlines():
            sig,name=line.split("  ",1)
            if sha(z.read(root+name))!=sig:raise ValueError("member drift "+name)
            expected.add(root+name)
        if expected!=set(z.namelist()):raise ValueError("incomplete checksums")
        return len(expected)

def filehash(path):
    with path.open("rb") as h:
        v=sha256()
        for chunk in iter(lambda:h.read(1048576),b""):v.update(chunk)
    return v.hexdigest()

def main():
    p=ArgumentParser()
    p.add_argument("kind",choices=("app","model","research","data","verify"))
    p.add_argument("--out",type=Path,default=Path.cwd())
    args=p.parse_args()
    if args.kind=="verify":
        check(ROOT/"iddcd239.py")
        return
    root=args.out.resolve()
    root.mkdir(parents=True,exist_ok=True)
    title=TITLE+(".pyz" if args.kind=="app" else "-"+args.kind+".zip")
    dest=root/title
    with TemporaryDirectory(dir=root) as tmp:
        target=Path(tmp)/title
        if args.kind=="app":
            make_app(target)
            check(target)
        else:
            bundle(target,args.kind)
            print(validate_bundle(target),"members verified")
        if dest.exists():
            if filehash(dest)!=filehash(target):raise FileExistsError("different release in "+str(dest))
        else:
            os.replace(target,dest)
    print(filehash(dest),dest)
if __name__=="__main__":main()
