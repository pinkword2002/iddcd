"""Read/construct an immutable manifesto of the primary inputs before execution."""
from argparse import ArgumentParser
from pathlib import Path
from subprocess import check_output
import json

from data219 import HERE,digest,save_json
from check218 import require
from kernel221 import study_id
from params221 import PARAMS
from bench221 import STUDY,frozen

HERE_FILES="""
freeze221.py bench221.py plan221.md
tune_plan221.md tune221.sha256 pilot221.py develop221.py develop221.json develop221.jsonl.gz
params221.py belief221.py mind221.py kernel221.py world221.py run221.py scenarios221.py
rival221.py rival_rules221.py rival_lock221.json rival_plan221.md
audit_plan221.md audit_protocol221.json
definitions/IDDCD-core-designs.md definitions/IDDCD-six-way-interaction.md
definitions/IDDCD-3.0-Handoff-Alpha-221.md
""".split()

def create():
    p=HERE/"frozen221.json"
    require(not p.exists(),"this trial is already locked")
    old="da170fa"
    def git(*args):
        return check_output(["git",*args],cwd=HERE).decode().strip()
    names=git("ls-tree","-r","--name-only",old).splitlines()
    require(len(names)==376 and not git("diff","--name-only",old,"--",*names),
            "altered baseline")
    for line in (HERE/"tune221.sha256").read_text().splitlines():
        value,name=line.split()
        require(digest(HERE/name)==value,"modified development input",name)
    rivals=json.loads((HERE/"rival_lock221.json").read_bytes())["before_validation"]
    for f in ("rival221.py","rival_rules221.py","rival_plan221.md"):
        require(digest(HERE/f)==rivals[f],"altered rival",f)
    require(digest(HERE/"audit_plan221.md")=="099751a57d3093c492c9dc1d12666a2b3d5b8557273f7b1bee04def18a50d663"
            and digest(HERE/"audit_protocol221.json")=="fbd1b6ab560f64519868ace3260ddf6606027f40018c3419e8ed0c38e387e2c2",
            "audit not locked")
    picked=json.loads((HERE/"develop221.json").read_bytes())
    require(tuple(picked["params"])==PARAMS and picked["archive"]==digest(HERE/"develop221.jsonl.gz"),
            "wrong development choice")
    files={name:digest(HERE/name) for name in names+HERE_FILES}
    save_json(p,dict(study=study_id(),baseline=git("rev-parse",old),files=files,
                 protocol=STUDY,development=picked["winner"],params=PARAMS))

if __name__=="__main__":
    ap=ArgumentParser()
    ap.add_argument("--create",action="store_true",help="one time, before execution")
    if ap.parse_args().create:
        create()
    print("Alpha 221 trial",frozen())

