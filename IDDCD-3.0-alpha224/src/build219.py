"""Local reproducible release builder. Excludes all user sessions and environments."""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

HERE=Path(__file__).resolve().parent
NAME="IDDCD-3.0-Alpha-219"
APP_FILES=(
    "routing219.py","offer219.py","predict219.py","prior219.json","mind219.py","kernel219.py",
    "foresight218.py","mind218.py","kernel218.py",
    "scope217.py","benefit217.py","mind217.py","kernel217.py","scenes217.py",
    "run215.py","kernel216.py","regulator216.py","mind216.py",
    "external215.py","graph215.py","journal215.py","kernel215.py","letta215.py",
    "memory215.py","mind215.py","models214.py","monitor214.py","plugins215.py",
    "prev212.py","scenes214.py","state215.py","trust214.py","world213.py","world214.py",
    "vendor/mem0/scoring.py","vendor/mem0/LICENSE","vendor/mem0/ORIGIN.md",
    "IDDCD-core-designs.md","IDDCD-six-way-interaction.md","model176.md",
    "reference176/proof176.md","reference176/warning-plan.md","reference176/audit-plan.md",
    "reference176/proof176.py","reference176/proof-results.json",
)


def put(z,name,data):
    info=zipfile.ZipInfo(name,date_time=(2026,12,29,0,0,0))
    info.external_attr=0o100644 << 16
    z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=8)


def build_app(path):
    with zipfile.ZipFile(path,"w") as z:
        for name in APP_FILES:
            put(z,name,(HERE/name).read_bytes())
        for name in ("vendor/__init__.py","vendor/mem0/__init__.py"):
            put(z,name,b"")
        put(z,"__main__.py",(HERE/"run219.py").read_bytes())
    for mode in ("shadow","adaptive218","adaptive219"):
        subprocess.run([sys.executable,"-BIS",str(path),"demo","--until","132","--mode",mode],
                       cwd=HERE,stdout=subprocess.DEVNULL,check=True)

def release(path):
    if (HERE/".git").is_dir():
        tracked=subprocess.check_output(["git","ls-files","-z"],cwd=HERE).decode().strip("\0").split("\0")
    else:
        tracked=[line.split("  ",1)[1] for line in (HERE/"SHA256SUMS").read_text().splitlines()]
    if any(Path(name).is_absolute() or ".." in Path(name).parts or not (HERE/name).resolve().is_relative_to(HERE)
           for name in tracked):
        raise ValueError("source path outside workspace")
    if any(i.split("/")[0] in (".venv",".runtime",".git") for i in tracked):
        raise ValueError("private state in manifest")
    if any(i.endswith((".sqlite",".db",".env",".pyc")) for i in tracked):
        raise ValueError("unwanted file")
    listing=[]
    with zipfile.ZipFile(path,"w") as z:
        for name in sorted(tracked):
            f=HERE/name
            if f.is_symlink(): raise ValueError("unexpected symlink "+name)
            raw=f.read_bytes()
            put(z,NAME+"/"+name,raw)
            listing.append(f"{hashlib.sha256(raw).hexdigest()}  {name}\n")
        put(z,NAME+"/SHA256SUMS","".join(listing).encode())
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("archive integrity error")


if __name__=="__main__":
    build_app(HERE.parent/(NAME+".pyz"))
    if "--bundle" in sys.argv:
        release(HERE.parent/(NAME+".zip"))
