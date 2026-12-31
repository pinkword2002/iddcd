"""Order-averaged contribution of two policy replacements using only recorded outcomes."""
from argparse import ArgumentParser
from math import fsum, isclose
from pathlib import Path
from statistics import fmean
import json

from bench219 import plans, bounds, draws
from data219 import HERE, load_rows, save_json, digest

CELLS = ("adaptive218", "legacy219", "routeoff219", "adaptive219")
NAMES = ("route", "verification", "interaction")
KEYS = ("gap", "severe", "longest", "per1000")
FAMILY = len(KEYS)*len(NAMES)*2


def require(ok, *message):
    if not ok:
        raise AssertionError(message)


def effects(cells):
    before, route, verify, both = cells
    r = ((route-before)+(both-verify))/2
    v = ((verify-before)+(both-route))/2
    i = (both-route)-(verify-before)
    require(isclose(r+v, both-before, rel_tol=1e-13, abs_tol=1e-12), "partition")
    return dict(route=r, verification=v, interaction=i, total=both-before,
                route_first=route-before, route_last=both-verify,
                verification_first=verify-before, verification_last=both-route)


def block(arms, steps):
    values = [arms[m] for m in CELLS]
    x = {k:[r[k] for r in values] for k in KEYS[:3]}
    x["per1000"] = [1000*r["cross"]/steps for r in values]
    x.update({f"need{i}":[r["need"][i] for r in values] for i in range(5)})
    out = {k:effects(v) for k,v in x.items()}
    for key in out["gap"]:
        require(abs(out["gap"][key]-fmean(out[f"need{i}"][key] for i in range(5))) < 1e-12,
                "five-need identity", key)
    return out


def average(group):
    return {k:{z:fmean(r[k][z] for r in group) for z in group[0][k]} for k in group[0]}


def cohort(base, long):
    path = base/("longrun219.jsonl.gz" if long else "main219.jsonl.gz")
    seeds, scenes = {}, {}
    for r,(k,s,m,n) in zip(load_rows(path),plans(long),strict=True):
        require((r["seed"],r["scene"],r["stream"])==(k,s,m),"different sample")
        b = block(r["arms"],n)
        seeds.setdefault(k,[]).append(b)
        scenes.setdefault(s,[]).append(b)
    require(len(seeds)==64 and len(scenes)==5 and all(len(x)==5 for x in seeds.values()),"strata")
    by = [average(values) for values in seeds.values()]
    overall = average(by)
    stats = {}
    boot = draws(len(by),2198971+int(long))
    for key in KEYS:
        tests = stats[key] = {}
        for name in NAMES:
            v = [r[key][name] for r in by]
            ci = bounds(v, boot, FAMILY)
            tests[name] = dict(mean=overall[key][name], interval=ci,
                               direction="lower" if ci[1]<0 else "higher" if ci[0]>0 else "unresolved")
    return dict(digest=digest(path), seeds=len(seeds), means=overall, tests=stats,
                scenes={s:average(group) for s,group in scenes.items()})


def main():
    p = ArgumentParser()
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    result = dict(cells=list(CELLS), family=FAMILY, bootstrap=50000)
    for long in (False,True):
        tag = "10000" if long else "1024"
        result[tag] = cohort(args.data,long)
        print(tag,result[tag]["tests"]["gap"], flush=True)
    path = args.out/"factors219.json"
    if args.check:
        require(result==json.loads(path.read_bytes()),"effect decomposition")
    else:
        save_json(path,result)


if __name__=="__main__":
    main()
