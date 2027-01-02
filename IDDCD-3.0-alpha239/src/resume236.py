"""Post-restart reproducibility check. This is not an additional efficacy test.

The persisted sharded simulation was missing seeds 33960090 through 33960110.
Use the immediate neighbours and both new endpoints. Never write to the cache.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import dialogue236 as study

BOUNDARIES = (33960089, 33960090, 33960110, 33960111)
TARGET = Path(__file__).with_name("resume236.json")


def rerun(spec):
    return study.jsonline(study.run(spec))


def audit(workers):
    seal = study.contract()
    selection = []
    for spec, row in zip(study.specs(),study.load_rows(study.ARCHIVE),strict=True):
        if row["seal"] != seal or row["spec"] != list(spec):
            raise ValueError("archive identity",spec[0])
        if spec[0] in BOUNDARIES:
            selection.append((spec,row["result"]))
    if tuple(s[0] for s,_ in selection)!=BOUNDARIES:
        raise ValueError("missing boundary sample")
    checks = {}
    with ProcessPoolExecutor(workers) as pool:
        for (spec,ref), output in zip(selection,pool.map(rerun,[s for s,_ in selection]),strict=True):
            if output != study.jsonline(ref):
                raise ValueError("restart disagreement",spec[0])
            checks[str(spec[0])] = dict(scene=spec[1], steps=ref["steps"],
                                         result=sha256(output.encode()).hexdigest())
            print(spec[0],spec[1],"all decisions and records matched",flush=True)
    return dict(seal=seal, archive=study.digest(study.ARCHIVE), checks=checks)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--workers",type=int,default=1,choices=range(1,5))
    p.add_argument("--record",action="store_true",help="create the first audit on a new path")
    opts=p.parse_args()
    result=audit(opts.workers)
    if opts.record:
        with TARGET.open("x",encoding="utf8") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    if result != json.loads(TARGET.read_bytes()):
        raise ValueError("boundary checks disagree with stored audit")
