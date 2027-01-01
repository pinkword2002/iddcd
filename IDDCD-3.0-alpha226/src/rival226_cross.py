"""Read only the compressed evidence and summary. No project imports.

Use independent decoding for severe counts, longest runs, budgets, action
changes and masks. C, D and Y come from the physical replay. Cross-check both
families of intervals with frequency weights and inclusive quantiles.
"""
from base64 import b64decode
from hashlib import sha256
from itertools import groupby
from math import isclose, sumprod
from pathlib import Path
from random import Random
from statistics import fmean, quantiles
import gzip
import json

HERE = Path(__file__).resolve().parent
CASES = ("return", "remap")
NEW = "adaptive226"
TARGETS = ("adaptive225", "timer", "anchor")
ARMS = (*TARGETS, NEW, "mute226", "noopen226", "adaptive224", "local", "plain")


def expect(ok, *why):
    if not ok:
        raise ValueError(why)


def equal(a, b):
    expect(isclose(a,b,rel_tol=0.,abs_tol=2.e-12), "different estimate",a,b)


def recover(data, stats):
    raw = b64decode(data,validate=True)
    expect(len(raw)==11*1216, "truncated trajectory")
    commands = [v % 8 for v in raw[::11]]
    masks = [int.from_bytes(raw[i:i+4],"little") for i in range(3,len(raw),11)]
    fees = [(x//8) % 512 for x in
            (int.from_bytes(raw[i:i+2],"little") for i in range(0,len(raw),11))]
    flags = raw[2::11]
    severe = [bool(k & 16) for k in flags]
    longest = max((len(list(g)) for high,g in groupby(severe) if high),default=0)
    expect((sum(severe),longest,sum(fees))==(stats["S"],stats["L"],stats["tokens"]),
           "trajectory summary changed")
    expect(sum(bool(m) for m in masks)==stats["mask_steps"] and
           sum(m.bit_count() for m in masks)==stats["hidden"], "view summary changed")
    expect(0 <= stats["C"] <= stats["S"] and 0 <= stats["Y"] <= longest and
           0 <= stats["D"] <= 1, "metric range")
    for which, limit, values in (("meter",2,[x==6 for x in commands]),
                                 ("reads",10,[x%8==3 for x in flags]),
                                 ("cross",4,[x%8==4 for x in flags])):
        idx = [j for j,on in enumerate(values) if on]
        expect(stats[which]==len(idx) and
               all(y-x >= 32 for x,y in zip(idx,idx[limit:])), "budget",which)
    return commands


def weighted(n=112, count=50_000, seed=32679002):
    rng = Random(seed)
    for _ in range(count):
        w = bytearray(n)
        for _ in range(n):
            w[rng.randint(0,n-1)] += 1
        yield bytes(w)


def compare(rows, result, draws, a,b,scope,k="S",margin=None):
    values = []
    for row in rows:
        first, second = [row["branches"][c]["metrics"] for c in CASES]
        u = first[a][k]-first[b][k]
        v = second[a][k]-second[b][k]
        values.append({"both":u+v,"shift":v-u,"return":u,"remap":v}[scope])
    unit = (1216 if k in ("S","C") else 1) * (2 if scope=="both" else 1)
    equal(fmean(values)/unit,result["mean"])
    estimate = (sumprod(values,w)/(unit*len(rows)) for w in draws)
    q = quantiles(estimate,n=40*(23 if margin is None else 18),method="inclusive")
    equal(q[0],result["interval"][0])
    equal(q[-1],result["interval"][1])
    ok = q[-1] < 0 if margin is None else q[-1] <= margin
    expect(result["strict"] == (margin is None) and result["margin"] == (margin or 0)
           and result["passed"] == ok,"wrong criterion")
    expect([sum(d<0 for d in values),values.count(0),sum(d>0 for d in values)] ==
           [result[k] for k in ("lower","equal","higher")],"sign disagreement")
    return ok


def check():
    report = json.loads((HERE/"rival226.json").read_bytes())
    archive = HERE/"rival226.jsonl.gz"
    expect(sha256(archive.read_bytes()).hexdigest() == report["archive"] and
           sha256((HERE/"rival226_lock.json").read_bytes()).hexdigest() == report["stamp"],
           "evidence changed")
    rows, rng = report["details"], Random(32679001)
    expect(len(rows)==report["worlds"]==112 and report["steps"]==2795520,"world count")
    with gzip.open(archive,"rt",encoding="utf8") as stream:
        for i,row in enumerate(rows):
            raw = json.loads(next(stream))
            expect(raw["seed"]==row["seed"]==32671000+i and raw["stream"]==rng.getrandbits(64)
                   and raw["seal"]==report["stamp"], "wrong pairing")
            expect(len(b64decode(raw["prefix"],validate=True))==11*1024,"wrong prefix")
            for case in CASES:
                info, paths = row["branches"][case], raw["branches"][case]["logs"]
                expect(set(info["metrics"])==set(paths)==set(ARMS), "missing strategy")
                actions = {m:recover(paths[m],info["metrics"][m]) for m in ARMS}
                for m,move in info["moves"].items():
                    diffs = [j for j,(a,b) in enumerate(zip(actions[NEW],actions[m]),1025) if a!=b]
                    expect(move["commands"]==len(diffs) and
                           move["first"]==(diffs[0] if diffs else None),"action change")
        expect(next(stream,None) is None, "unexpected extra world")
    for scene,table in report["outcomes"].items():
        for m,scores in table.items():
            for k,x in scores.items():
                sample = [r["branches"][c]["metrics"][m][k] for r in rows
                          for c in (CASES if scene=="both" else (scene,))]
                mean = fmean(sample)/(1216 if k in ("S","C") else 1)
                equal(x, mean if k in ("S","C","D","L","Y") else sum(sample))

    tests, guard = report["contrasts"], report["protection"]
    expect(len(tests)==23 and len(guard)==18, "family sizes")
    draws, wins, protection = list(weighted()), {}, []
    for a,b in ([(NEW,m) for m in ARMS if m != NEW] + [("anchor","timer")]):
        labels = ["both"]
        if b in TARGETS or b in ("mute226","noopen226"):
            labels.extend(CASES)
        if b == "timer":
            labels.append("shift")
        for c in labels:
            good = compare(rows,tests[f"{a}-{b}/{c}"],draws,a,b,c)
            if a==NEW and c=="both":
                wins[b] = good
    for m in TARGETS:
        for key,limit in {"S":.01,"C":.005,"D":.005,"L":25,"Y":12}.items():
            for c in (CASES if key=="S" else ("both",)):
                item = guard[f"{m}/{c}/{key}"]
                protection.append(compare(rows,item,draws,NEW,m,c,key,limit))
    good = all(wins[m] for m in TARGETS)
    expect(report["verdict"]==dict(benefit=good,safety=all(protection),
           supported=good and all(protection),authorization=wins["mute226"],
           opening=wins["noopen226"]), "headline differs")
    print("Cross-check passed for 2,016 paths, 23 benefit and 18 safety contrasts.")


if __name__ == "__main__":
    check()
