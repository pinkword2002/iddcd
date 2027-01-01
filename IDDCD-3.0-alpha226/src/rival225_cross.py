"""Read-only cross-check of the 225 recovery study with no project imports.

Recover S, L, action divergence, timing, checks and fees from the actual
packed observations. Cross-check intervals via world multiplicities and
inclusive quantiles. C, D and Y inputs here are the numeric replay's
per-trajectory values, not separate measurements.
"""
from base64 import b64decode
from collections import Counter
import gzip
from hashlib import sha256
from itertools import groupby
import json
from math import isclose, sumprod
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

ROOT = Path(__file__).resolve().parent
ARMS = ("adaptive224","adaptive225","timer","local","plain","hold")
X, N, CASES = "adaptive225", 1216, ("full","partial")
CONTROLS = ("timer","local","adaptive224")
GUARD = {"C":.005,"D":.005,"Y":12.,"L":25.}


def demand(check, *why):
    if not check:
        raise ValueError(why)


def match(x, y, *why):
    demand(isclose(x,y,rel_tol=0,abs_tol=1.e-11), "numeric disagreement", x,y,*why)


def weight_table():
    rng = Random(32579002)
    weights = []
    for _ in range(50_000):
        picks = Counter(rng.randint(0,47) for _ in range(48))
        weights.append(tuple(picks[k] for k in range(48)))
    return weights


def stats(differences, divisor, weights, count, row, margin=0., strict=True):
    values = tuple(differences)
    demand(len(values) == 48, "missing world")
    q = quantiles((sumprod(values,w) for w in weights), n=40*count, method="inclusive")
    lo, hi = q[0]/(48*divisor), q[-1]/(48*divisor)
    match(lo,row["interval"][0])
    match(hi,row["interval"][1])
    match(fmean(values)/divisor,row["mean"])
    demand(row["strict"] == strict and row["margin"] == margin, "wrong test")
    passed = hi < margin if strict else hi <= margin
    demand(passed == row["passed"], "changed verdict")
    demand([sum(x<0 for x in values),values.count(0),sum(x>0 for x in values)] ==
           [row[name] for name in ("lower","equal","higher")], "world signs")
    return passed


def recover(raw, result):
    wire = b64decode(raw,validate=True)
    demand(len(wire)==11*N,"partial branch")
    # Variable names refer to bit positions in the independent wire reader.
    words = [int.from_bytes(wire[i:i+2],"little") for i in range(0,len(wire),11)]
    signal = wire[2::11]
    status = [(v >> 4)&1 for v in signal]
    cmd = [x%8 for x in words]
    longest = max((len(list(group)) for high,group in groupby(status) if high),default=0)
    masks = [int.from_bytes(wire[i:i+4],"little") for i in range(3,len(wire),11)]
    demand(result["S"]==sum(status) and result["L"]==longest, "flag mismatch")
    demand(result["fee"]==sum((w>>3)%512 for w in words), "token mismatch")
    demand(result["mask_steps"]==sum(bool(x) for x in masks) and
           result["hidden"]==sum(x.bit_count() for x in masks), "mask count")
    demand(0<=result["C"]<=result["S"] and 0<=result["Y"]<=longest and
           0<=result["D"]<=1, "bad descriptive measure")
    bills = ([x==6 for x in cmd],[(x&7)==3 for x in signal],[(x&7)==4 for x in signal])
    for v,limit in zip(bills,(2,10,4),strict=True):
        indices = [i for i,paid in enumerate(v) if paid]
        demand(all(y-x>=32 for x,y in zip(indices,indices[limit:])), "rolling budget")
    return cmd


def verify(root=ROOT):
    report = json.loads((root/"rival225.json").read_bytes())
    source = root/"rival225.jsonl.gz"
    demand(sha256(source.read_bytes()).hexdigest() == report["archive"] and
           sha256((root/"rival225_lock.json").read_bytes()).hexdigest() == report["lock"],
           "archive or protocol changed")
    rng = Random(32579001)
    rows = report["details"]
    demand(len(rows)==report["worlds"]==48 and report["steps"]==798720, "sample")
    with gzip.open(source,"rt",encoding="utf-8") as archive:
        for i, check in enumerate(rows):
            record = json.loads(next(archive))
            demand(record["seed"]==check["seed"]==32571000+i and
                   record["stream"]==rng.getrandbits(64) and record["stamp"] == report["lock"],
                   "seed or order")
            demand(len(b64decode(record["prefix"],validate=True))==11*1024, "prefix length")
            for scene in CASES:
                current = check["conditions"][scene]
                actions = record["conditions"][scene]["arms"]
                demand(actions.keys()==current["metrics"].keys()==set(ARMS), "missing arm")
                moves = {m:recover(actions[m],current["metrics"][m]) for m in ARMS}
                for key, numbers in current["commands"].items():
                    a,b = key.split("-")
                    diffs = [k for k,pair in enumerate(zip(moves[a],moves[b]),1025) if pair[0]!=pair[1]]
                    demand(numbers==[len(diffs),diffs[0] if diffs else None], "divergence time")
        demand(next(archive,None) is None,"trailing worlds")

    def value(i,scene,m,k):
        return rows[i]["conditions"][scene]["metrics"][m][k]

    for scene, labels in (("both",CASES),("full",CASES[:1]),("partial",CASES[1:])):
        for m in ARMS:
            summary = report["outcomes"][scene][m]
            for k, measured in summary.items():
                group = [value(i,s,m,k) for s in labels for i in range(48)]
                if k in ("C","S"):
                    expected = fmean(group)/N
                elif k in ("D","Y","L","fee"):
                    expected = fmean(group)
                else:
                    expected = sum(group)
                match(expected,measured,scene,m,k)

    weights = weight_table()
    tests = report["differences"]
    demand(len(tests) == 13 and len(report["safety"]) == 12,"comparison count")
    def pair(a,b,k,scope):
        for i in range(48):
            u,v = [value(i,s,a,k)-value(i,s,b,k) for s in CASES]
            yield {"full":u,"partial":v,"both":u+v,"sensitivity":v-u}[scope]
    success = []
    for a,b in [(X,m) for m in CONTROLS]+[("local",m) for m in ("hold","plain","timer")]:
        scopes = ("full","partial","both") if a==X else (
            ("sensitivity","both") if b=="hold" else ("both",))
        for c in scopes:
            result = stats(pair(a,b,"S",c),2*N if c=="both" else N,weights,13,tests[f"{a}-{b}/{c}"])
            if a==X and c=="both":
                success.append(result)
    protection = []
    for m in CONTROLS:
        for k, budget in GUARD.items():
            row = report["safety"][f"{X}-{m}/{k}"]
            protection.append(stats(pair(X,m,k,"both"),2*N if k=="C" else 2,weights,12,row,budget,False))
    demand(report["superiority"]==all(success) and report["protected"]==all(protection)
           and report["supported"]==all(success+protection),"inconsistent headline")
    print("Cross-check passed. 576 suffixes, 48 paired worlds, 13 S and 12 risk intervals.")


if __name__ == "__main__":
    verify()
