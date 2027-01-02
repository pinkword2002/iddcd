"""Exercise the independent audit using temporary in-memory errors only."""
from copy import deepcopy
from base64 import b64decode, b64encode
from collections import Counter
import cross236 as c


def expect(failure, func, *args):
    try:
        func(*args)
    except ValueError as err:
        if failure not in str(err):
            raise
        return
    raise RuntimeError("undetected: "+failure)


def main():
    raw = next(c.load_rows(c.ARCHIVE))
    short = next(c.load_rows(c.COMPACT))
    vocab = c.language()
    def audit(row):
        phases = {p:dict(before=Counter(),after=Counter()) for p in c.PANELS}
        c.audit_world(row,short,vocab,phases)
    audit(raw)
    for failure in ("effect precedes reversal","receiver","speaker","S/flags","role agreement or token bill"):
        row = deepcopy(raw)
        mode = row["result"]["arms"]["patrol.flip"]["small"]
        msg = mode["log"][-1]
        if failure == "receiver":
            msg[-1] = "N" if msg[-1]!="N" else "Y"
        elif failure == "speaker":
            msg[-2] = (msg[-2]+1)%108
        elif failure == "role agreement or token bill":
            mode["contact"]["tokens"] += 1
        else:
            wire = bytearray(b64decode(mode["actions"]))
            if failure == "S/flags":
                wire[2] ^= 16
            else:
                wire[0] ^= 1
            mode["actions"] = b64encode(wire).decode()
        expect(failure,audit,row)
    rows = list(c.load_rows(c.COMPACT))
    report = c.obj("dialogue236.json")
    first = "patrol.normal.guided"
    report["contact"][first]["proof"]["order"][0] += 1
    expect("rank",c.contrasts,rows,report)
    print("six in-memory changes rejected, original data unchanged")


if __name__=="__main__":
    main()
