"""Deterministic data files. Relative paths always resolve from this directory."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import os
import tempfile

HERE=Path(__file__).resolve().parent

def jsonline(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":"))

def atomic(path,emit):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as temp:
        emit(temp)
    os.replace(temp.name,path)

def save_rows(path,rows):
    def write(stream):
        with gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0,compresslevel=6) as z:
            for row in rows:
                z.write((jsonline(row)+"\n").encode())
    atomic(path,write)

def load_rows(path):
    with gzip.open(path,"rt",encoding="utf8") as f:
        for line in f:
            yield json.loads(line)

def save_json(path,value):
    data=json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n"
    atomic(path,lambda f:f.write(data.encode()))

def digest(path):
    h=sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()
