"""Exploratory development only. No held-out world."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from random import Random
from statistics import fmean
from scenarios221 import Segment
from audit225 import design
from lab225 import monitored, clone, tick, counts
from calibrate221 import world
from prev212 import Habitat212
from mind226 import Individual226
from bench225 import warm, CUT


def simulate(spec):
    seed, case, variants = spec
    if case in ("pair","cycle","split","relay"):
        w, parts = world(seed,case,2240)
    else:
        w = Habitat212(seed,"pristine")
        start, tail = design(seed,w.law.copy())
        parts = [Segment(*x) for x in start]
        for old, choices, _ in tail:
            parts.extend(Segment(*x) for x in [old, *choices[case]])
    path = [p for p in parts for _ in range(p.count)]
    a = Individual226(stream=Random(f"226/dev/{seed}").getrandbits(64))
    with monitored() as tools:
        warm(a,w,path,tools)
        p = a.network222.program
        stats = {}
        scores = Counter()
        for mode in variants:
            b,v = clone(a,w)
            b.mode226 = mode
            series = []
            for part in path[CUT:]:
                tick(b,v,part,tools)
                series.append(v.gaps)
                if mode != "adaptive226":
                    continue
                info = b._report226
                for s, estimate, tag, k, n in info["evidence"]:
                    if s in info["released"]:
                        when = b.wm.service[s][2]+1
                        if when == b.t:
                            # Receipt at this action already replaced the version.
                            continue
                        wrong = b.wm.service[s][0] != part.law[s][0]
                        scores[tag, "opened"] += 1
                        scores[tag, "bad"] += wrong
                        scores["all", "opened"] += 1
                        scores["all", "bad"] += wrong
                    scores["all", "offered"] += 1
            stats[mode] = counts(series)["S"]
        return case, p.chosen.expr if p.chosen else None, stats, scores


def main():
    cli = ArgumentParser()
    cli.add_argument("--workers",type=int,default=2)
    cli.add_argument("--n",type=int,default=8)
    cli.add_argument("--start",type=int,default=32600020)
    cli.add_argument("--cases",nargs="+",default=("relay","quick16","long16"))
    cli.add_argument("--modes",nargs="+",default=("adaptive226","noopen226"))
    a = cli.parse_args()
    if not 32600000 <= a.start < a.start+a.n <= 32610000:
        raise ValueError("development only")
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for scene in a.cases:
            jobs = [(k,scene,a.modes) for k in range(a.start,a.start+a.n)]
            runs = list(pool.map(simulate,jobs))
            print(scene,Counter(z[1] for z in runs),flush=True)
            print({m:round(fmean(x[2][m] for x in runs)*100,4) for m in a.modes},flush=True)
            print(sum((x[3] for x in runs), Counter()), flush=True)


if __name__ == "__main__":
    main()
