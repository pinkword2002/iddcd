"""Export and test a compact, readable source distribution for offline use."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build221 import CODE,INIT,NAME,invoke,names,put
from check218 import require
from data219 import HERE,digest
from kernel221 import study_id

ROOT=NAME+"-model"
EXTRAS=("example221.py","run221.py","interfaces221.py","interfaces221.json","test_runtime221.py",
        "letta_check215.mjs","model220.md","model221.md","runtime221.png","runtime221.mmd",
        "runtime221.svg","usage221.json","tables221.md","Alpha-221-notes.md","audit221.md",
        "results221.json","theory221.md","rival_bound221.md","plan221.md","mechanism_plan221.md",
        "source_plan221.md","audit_plan221.md","alerts_plan221.md","alerts221.json")


def create(dest):
    dest.mkdir(parents=True,exist_ok=True)
    files=set(CODE+INIT+EXTRAS)
    files.update(f for f in names() if f.startswith(("vendor/","definitions/","sdk/")))
    guide=(HERE/"model-guide221.md").read_text(encoding="utf8")
    guide+="\n核心摘要 `"+study_id()+"`\n"
    target=dest/(ROOT+".zip")
    with TemporaryDirectory(dir=dest) as tmp:
        out=Path(tmp)/target.name
        lines=[]
        with ZipFile(out,"w") as z:
            for name in ("README.md",*sorted(files)):
                if name=="README.md":
                    data=guide.encode()
                else:
                    data=b"" if name in INIT else (HERE/name).read_bytes()
                lines.append(sha256(data).hexdigest()+"  "+name)
                put(z,ROOT+"/"+name,data)
            put(z,ROOT+"/SNAPSHOT.sha256",("\n".join(lines)+"\n").encode())
        with ZipFile(out) as z:
            require(z.testzip() is None,"CRC error")
            z.extractall(tmp)
        root=Path(tmp)/ROOT
        for line in (root/"SNAPSHOT.sha256").read_text(encoding="utf8").splitlines():
            value,name=line.split("  ",1)
            require(digest(root/name)==value,"source archive",name)
        demo=invoke(tmp,root/"example221.py")
        require("已结算 376 步" in demo and study_id() in demo,"wrong candidate")
        require(json.loads(invoke(tmp,root/"interfaces221.py"))==
                json.loads((root/"interfaces221.json").read_bytes()),"provider fixture")
        for end in ("256","512"):
            lines=invoke(tmp,root/"run221.py","run","--dir",str(Path(tmp)/"test"),
                         "--mode","adaptive221","--scene","renewal","--seed","32100055","--until",end)
            status=json.loads(lines.splitlines()[-1])
            require(status["settled"]==int(end) and status["study"]==study_id(),"resume")
        subprocess.run([sys.executable,"-BES","-m","unittest","test_runtime221"],
                       cwd=root,check=True,timeout=1800)
        out.replace(target)
    print(target,digest(target),flush=True)


if __name__=="__main__":
    parser=ArgumentParser()
    parser.add_argument("--out",type=Path,default=HERE.parent)
    create(parser.parse_args().out)
