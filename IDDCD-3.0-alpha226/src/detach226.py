"""Rehouse one subject in an isolated Python process with no teacher module.

Control keeps the ordinary implementation. Only one real receipt is sent
after the student has committed to its own action and its planning mask.
"""
from argparse import ArgumentParser
from base64 import b64encode
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import subprocess
import sys

from build221 import put, INIT
from build225 import CODE
from kernel226 import FILES, study_id
from data219 import HERE, save_json, digest
from example226 import fixture, steps, Individual226, CUT
from lab225 import require
from state215 import encode_state, dump


PATH = HERE/"detach226.json"


def prepare(folder):
    file = Path(folder)/"student.pyz"
    files = sorted(set(CODE+FILES)-{z for z in CODE+FILES if
                   z.startswith(("rival", "example", "iddcd", "run")) or
                   z.startswith("kernel") and z[6:9] >= "222"})
    with ZipFile(file, "w") as out:
        for x in files:
            put(out, x, (HERE/x).read_bytes())
        for x in INIT:
            put(out, x, b"")
        put(out, "__main__.py", (HERE/"student226.py").read_bytes())
    return file, {x:digest(HERE/x) for x in files+["student226.py"]}


def test_child(proc, subject, history, length):
    def send(x):
        print(dump(x), flush=True, file=proc.stdin)

    def receive():
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("isolated actor failed")
        return json.loads(line)

    snapshot = encode_state(subject)
    send([length,b64encode(snapshot).decode("ascii")])
    report = receive()
    require(report["start"]==sha256(snapshot).hexdigest(), "changed initial snapshot")
    h = sha256()
    for t in range(length):
        cmd,fee,plan = receive()
        action,cost,receipt = next(history)
        require((cmd,fee)==(action,cost) and dump(plan)==dump(subject._report226),
                "student decision",t)
        h.update(bytes((cmd,))+fee.to_bytes(2,"little"))
        send(asdict(receipt))
    result = receive()
    proc.stdin.close()
    require(proc.wait(timeout=60)==0 and not proc.stdout.read(),"extra output")
    require(result["end"]==sha256(encode_state(subject)).hexdigest() and
            dump(result["summary"])==dump(subject.report226()),"student state")
    require(result["summary"]["release"]["right_count"]>0,"no learned control")
    return dict(**report,**result,paired_decisions=length,commands=h.hexdigest())


def experiment():
    scene = fixture()
    a = Individual226(stream=scene["stream"])
    it = steps(a,scene)
    for _ in range(CUT):
        next(it)
    n = sum(x[0] for x in scene["segments"])-CUT
    with TemporaryDirectory() as folder:
        path,arch = prepare(folder)
        with subprocess.Popen([sys.executable,"-BIS",str(path)],cwd=folder,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as child:
            try:
                result = test_child(child,a,it,n)
            finally:
                if child.poll() is None:
                    child.terminate()
    return dict(study=study_id(), code=digest(HERE/"detach226.py"),
                fixture=digest(HERE/"example_world226.json"), components=arch, **result)


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--write",action="store_true")
    opt = cli.parse_args()
    data = experiment()
    if opt.write:
        require(not PATH.exists(),"existing report")
        save_json(PATH,data)
    require(data==json.loads(PATH.read_bytes()),"withdrawal drift")
    print(data["paired_decisions"],data["end"])
