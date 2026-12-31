"""Read-only second pass using the live habitat, without the conflict study,
controller, independent calendar implementation or benchmark statistics.

Replay actual archived actions, never choose or change an action. Match the
body hash, recompute all sixteen intervals and check the coupling experiment.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean, quantiles
from struct import pack

from data219 import HERE, digest, load_rows
from prev212 import SITES212
from scenes217 import World217

START = 2210000
WORLDS = ("clean","switch","burst","outage","patch")
KEYS = "FODS"
CLASS = ("all","severe")
WINDOWS = (12,32)
PAIRS = dict(paired=((0,1),(2,3)), crossed=((0,3),(2,1)), placebo=((0,2),(1,3)))


def require(ok,*message):
    if not ok:
        raise AssertionError(message)


def close(a,b):
    require(isclose(a,b,rel_tol=0.,abs_tol=2.e-13),a,b)


def apply(world, word, body):
    """Action and token lanes alone drive the replay. The simulator supplies all else."""
    require(0 <= word < 2**32 and SITES212[(word//32768)%32] == world.site,
            "wrong site", world.t)
    action = word%8
    tokens = word//8%512
    receipt = world.step(action,tokens)
    body.update(pack("!ddddd",*receipt.gaps))
    return receipt.gaps


def extend(world, trace, replica=None):
    body = sha256()
    gaps = []
    duplicate = None
    for i,word in enumerate(trace["words"]):
        gaps.append(apply(world,word,body))
        if i==0 and replica is not None:
            duplicate = gaps + extend(deepcopy(world),replica)[0]
    require(body.hexdigest()==trace["gaps"],"branch receipts")
    return gaps, duplicate


def replay(row, scheduled):
    """Generate the reference independently and fork the habitat on the same tick."""
    world = World217(row["seed"],row["scene"])
    main = row["history"]
    require([r["t"] for r in row["pairs"]]==scheduled and
            len(main["words"])==1024,"unexpected sample")
    branches, originals = {}, []
    checksum = sha256()
    agenda = {r["t"]:r for r in row["pairs"]}
    for t,word in enumerate(main["words"],1):
        if t in agenda:
            pair = agenda[t]
            before = world.gaps
            off, copy = extend(deepcopy(world),pair["off"],pair.get("minus2"))
        result = apply(world,word,checksum)
        originals.append(result)
        if t in agenda:
            other = None
            if "plus2" in pair:
                other = [result] + extend(deepcopy(world),pair["plus2"])[0]
            branches[t] = before, off, other, copy
    require(checksum.hexdigest()==main["gaps"],"reference receipts")
    for n,(t,(before,off,other,copy)) in enumerate(branches.items()):
        paths = (originals[t-1:t+31],off)
        if n%8 == 0:
            paths += (other,copy)
        else:
            require(copy is None and other is None,"replica outside schedule")
        require(all(len(x)==32 for x in paths),"complete follow up")
        yield t,before,paths


def effect(a,b,focus,h):
    """Compute differences before averaging, including when several needs tie."""
    rest = set(range(5))-focus
    g = [fsum(y[j]-x[j] for x,y in zip(a[:h],b[:h],strict=True))/h for j in range(5)]
    s = sum((max(y)>=.75)-(max(x)>=.75) for x,y in zip(a[:h],b[:h],strict=True))/h
    return (fmean(g[j] for j in focus),fmean(g[j] for j in rest) if rest else None,
            fsum(g)/5.,s)


def band(x):
    """Supplementary descriptive cross-tabulation, outside the locked 16 tests."""
    return "gain" if x>.01 else "loss" if x<-.01 else "small"


def validate(report,rows):
    draws,slots = Random(2210890),Random(2210891)
    ledger = defaultdict(lambda:[[] for _ in range(64)])
    paired = defaultdict(Counter)
    sample = Counter()
    transitions = {k:Counter() for k in ("F","D")}
    clocks = product(range(64),WORLDS)
    for row,(i,scene) in zip(rows,clocks,strict=True):
        require(row["seed"]==START+i and row["scene"]==scene and
                row["stream"]==draws.getrandbits(64),"wrong source")
        times = [slots.randint(t+1,t+8) for t in range(0,992,8)]
        for _,before,paths in replay(row,times):
            high = max(before)
            focus = {j for j,v in enumerate(before) if v==high}
            sample["n"] += 1
            sample["severe"] += high>=.75
            sample["ties"] += len(focus)>1
            sample["all_tied"] += len(focus)==5
            sample["replicated"] += len(paths)==4
            bands = {}
            for h in WINDOWS:
                delta = effect(paths[0],paths[1],focus,h)
                for k,x in zip(KEYS,delta,strict=True):
                    if k in transitions:
                        bands[h,k] = band(x)
                    if x is not None:
                        ledger[h,"all",k][i].append(x)
                        if high>=.75:
                            ledger[h,"severe",k][i].append(x)
                if len(paths)==4:
                    for kind,order in PAIRS.items():
                        count = paired[h,kind]
                        for u,v in order:
                            f,_,d,_ = effect(paths[u],paths[v],focus,h)
                            count["overall_up_focus_down"] += d>.01 and f<-.01
                            count["focus_up_overall_down"] += f>.01 and d<-.01
            for k,counts in transitions.items():
                counts[bands[12,k]+"_to_"+bands[32,k]] += 1
    require(sample["n"]==39680 and sample["replicated"]==5120 and
            all(report["counts"][k]==x for k,x in sample.items()),"population")
    for (h,kind),events in paired.items():
        table = report["tables"][str(h)]["pairing"][kind]
        require(table["n"]==10240 and all(table["events"][k]==x for k,x in events.items()),
                "changed coupling",h,kind)
    rng = Random(2210892)
    samples = [bytes(rng.randint(0,63) for _ in range(64)) for _ in range(50000)]
    for h,group,k in product(WINDOWS,CLASS,KEYS):
        groups = ledger[h,group,k]
        sizes = [len(x) for x in groups]
        values = [fsum(x) for x in groups]
        stats = report["tables"][str(h)]["tests"][group][k]
        require(stats["n"]==sum(sizes) and stats["nonempty_seeds"]==sum(bool(a) for a in groups),
                "denominator")
        close(fsum(values)/sum(sizes),stats["mean"])
        simulations = (fsum(map(values.__getitem__,ix))/sum(map(sizes.__getitem__,ix))
                       for ix in samples)
        # The two inclusive quantiles are 0.025 / 16 and its reflection.
        cuts = quantiles(simulations,n=640,method="inclusive")
        close(cuts[0],stats["interval"][0])
        close(cuts[-1],stats["interval"][1])
        direction = "lower_gap" if cuts[0]>0 else "higher_gap" if cuts[-1]<0 else "uncertain"
        require(stats["direction"]==direction,"claim",h,group,k)
    require(all(sum(x.values())==sample["n"] for x in transitions.values()),
            "time cross-tabulation")
    return dict(sample=sample, intervals=16, coupling_cells=len(paired),
                exploratory_12_to_32=transitions)


def verify(base=HERE):
    archive = base/"conflict220.jsonl.gz"
    report = json.loads((base/"conflict220.json").read_bytes())
    require(digest(archive)==report["archive"] and
            digest(HERE/"conflict_plan220.md")==report["plan"],"changed archive")
    return validate(report,load_rows(archive))


if __name__=="__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=HERE)
    print(json.dumps(verify(p.parse_args().data),indent=2,sort_keys=True))
