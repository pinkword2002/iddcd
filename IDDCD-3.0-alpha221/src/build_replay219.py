"""Package a small, standalone subset that genuinely regenerates a predeclared case."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import zipfile

from build219 import APP_FILES, put
from data219 import HERE, load_rows, save_json, digest
from replay219 import hash_row
from inspect219 import sample

NAME="IDDCD-3.0-Alpha-219-replay"
MORE=("run219.py","replay219.py","sample219.json","inspect219.py","bench219.py","bench218.py",
      "bench217.py","bench216.py","audit217.py","audit216.py","check218.py","census219.py",
      "data219.py","paired219.py","rival216.py","rival217.py","rival218.py","rival219.py",
      "stress216.py","retry216.py","lean210.py","shift216.py")


def material():
    examples=json.loads((HERE/"paired219.json").read_bytes())["examples"]
    selected={}
    for row in load_rows(HERE/"paired219.jsonl.gz"):
        for name,ref in examples.items():
            if (row["seed"],row["scene"])!=(ref["seed"],ref["scene"]):
                continue
            q=sample(row,ref["start"])
            if q["G"]!=ref["G"] or q["focus"]!=ref["focus"]:
                raise ValueError("summary does not reconstruct")
            selected[name]=dict(seed=q["seed"],scene=q["scene"],start=q["start"],gain=q["G"],
                                focal_gain=q["focus"],sha256=hash_row(row))
        if len(selected)==4:
            break
    if len(selected)!=4:
        raise ValueError("missing example")
    first=next(r for r in load_rows(HERE/"main219.jsonl.gz") if r["scene"]=="patch")
    return dict(examples=selected,comparison=dict(seed=first["seed"],scene=first["scene"],
                sha256=hash_row(first,1024)),archives={f:digest(HERE/f) for f in
                ("main219.jsonl.gz","paired219.jsonl.gz")})


def package(destination):
    paths=set(APP_FILES)|set(MORE)
    listing=[]
    with zipfile.ZipFile(destination,"w") as z:
        for name in sorted(paths|{"README.md","vendor/__init__.py","vendor/mem0/__init__.py"}):
            source=HERE/("quick219.md" if name=="README.md" else name)
            payload=b"" if name.endswith("/__init__.py") else source.read_bytes()
            put(z,NAME+"/"+name,payload)
            listing.append(sha256(payload).hexdigest()+"  "+name+chr(10))
        put(z,NAME+"/SHA256SUMS","".join(listing).encode())
    with zipfile.ZipFile(destination) as z:
        if z.testzip() is not None:
            raise ValueError("corrupt quick-start package")


def verify(path):
    with TemporaryDirectory() as tmp:
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        root=Path(tmp)/NAME
        for line in (root/"SHA256SUMS").read_text().splitlines():
            checksum,name=line.split("  ",1)
            if digest(root/name)!=checksum:
                raise ValueError(name)
        cmd=[["replay219.py","--example",ex] for ex in ("harm","help","tradeoff","unchanged")]
        cmd+=[["replay219.py","--compare"],
              ["run219.py","demo","--mode","adaptive219","--scene","patch","--seed","2194621","--until","512"]]
        for args in cmd:
            subprocess.run([sys.executable,"-BES",*args],cwd=root,stdout=subprocess.DEVNULL,check=True)
            print("checked",*args,flush=True)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--record",action="store_true",help="extract reference digests from primary archives")
    p.add_argument("--test",action="store_true",help="run all five example commands and demo in a fresh directory")
    opts=p.parse_args()
    result=material()
    if opts.record:
        save_json(HERE/"sample219.json",result)
    if result!=json.loads((HERE/"sample219.json").read_bytes()):
        raise ValueError("reference samples have changed")
    destination=HERE.parent/(NAME+".zip")
    package(destination)
    print(digest(destination),destination.name,flush=True)
    if opts.test:
        verify(destination)
