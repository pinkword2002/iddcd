"""Descriptive non-overlap analysis. No new test of the main hypotheses."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from itertools import zip_longest
import json
from math import fsum, sqrt
from statistics import fmean

from check218 import require
from data219 import HERE, digest, load_rows, save_json
import horizon224 as h
from horizon224_check import EPS, probabilities

PLAN = HERE/"horizon224_tail_lock.json"
REPORT = HERE/"horizon224_tail.json"
KEYS = ("zero","direct12","direct48","credit12","credit48","noise12","noise48")


def lock(freeze=False):
    contract = dict(parent=h.check(224),
                    files={s:digest(HERE/s) for s in ("horizon224_tail.py","horizon224_tail_plan.md")})
    if freeze and not PLAN.exists():
        save_json(PLAN, contract)
    require(contract == json.loads(PLAN.read_bytes()), "changed supplemental analysis")
    return digest(PLAN)


def residual(x):
    values = {12:x[0], 48:x[1], 192:x[2], "tail":(4*x[2]-x[1])/3}
    require(all(-EPS<=v<=1+EPS for v in values.values()), "tail loss outside scale")
    return values


def reverse(z, j):
    return z[:j] + str(1-int(z[j])) + z[j+1:]


def effect(means, probability, j, p, span):
    return fsum(probability[z]*(means[z][span] - means[reverse(z,j)][span])/(1-p)
                for z in means if z[j] == "0")


def decompose(values, weights, direct, tail):
    noise = fsum(weights[z]*(v-direct)**2 for z,v in values.items())
    future = fsum(weights[z]*(v-tail)**2 for z,v in values.items())
    drift = (direct-tail)**2
    require(abs(fsum(weights[z]*v for z,v in values.items())-direct) < EPS,
            "own-horizon conditional error")
    require(abs(noise+drift-future) < EPS, "invalid MSE decomposition")
    return noise, drift, future


def trace(pool, actual, j):
    peer = reverse(actual,j)
    path = h.unpack(pool[actual]["log"],h.FOLLOW)
    changed = h.unpack(pool[peer]["log"],h.FOLLOW)
    flags = [x[0]&7 != y[0]&7 for x,y in zip(path,changed,strict=True)]
    label = pool[actual]["credit"]["12"]["action"][j]
    if label is not None:
        require(any(flags[:12]) == label, "unsupported witness")
    return ("unknown" if label is None else "changed" if label else "same"),any(flags[:12]),any(flags)


def classify(a, b, threshold):
    x = (a>threshold)-(a< -threshold)
    y = (b>threshold)-(b< -threshold)
    return ("kept" if x*y>0 else "reversed" if x*y<0 else "emerged" if y else
            "disappeared" if x else "both_null")


def window(candidate, opening, flags, signs):
    _, ids, ps, actual, _ = opening
    pool = candidate["paths"]
    probability = probabilities(ps)
    require(set(pool) == set(probability), "incomplete interventions")
    values = {z:residual(record["means"]) for z,record in pool.items()}
    members = []
    for j,p in enumerate(ps):
        eff = {span:effect(values,probability,j,p,span) for span in (12,48,"tail")}
        label, short, long = trace(pool, actual, j)
        target = eff["tail"]
        status = flags[label]
        status["n"] += 1
        status["changed_by_12"] += int(short)
        status["changed_by_192"] += int(long)
        status["nonzero_marginal_12"] += int(abs(eff[12])>EPS)
        row = dict(zero=target*target)
        for span in (12,48):
            learned = {z:v["credit"][str(span)]["credit"][j] for z,v in pool.items()}
            noise, drift, forecast = decompose(learned,probability,eff[span],target)
            row["noise"+str(span)] = noise
            row["direct"+str(span)] = drift
            row["credit"+str(span)] = forecast
            for threshold in (EPS,.005):
                signs[f"{span}@{threshold}"][classify(eff[span],target,threshold)] += 1
        members.append(row)
    require(len(members)==len(ids), "wrong slate")
    return {name:fmean(x[name] for x in members) for name in KEYS}


def compute():
    tag = lock()
    path = h.archive(224)
    protocol = h.check(224)
    flags = defaultdict(Counter)
    signs = defaultdict(Counter)
    groups = defaultdict(list)
    for spec,row in zip_longest(h.specs(),load_rows(path)):
        require(spec and row and row["lock"]==protocol and
                (row["seed"],row["scene"],row["stream"])==spec, "wrong source")
        events = {x[0]:x for x in row["path"]["events"]}
        data = {q["at"]:q for q in row["forks"] if "first" in q["tags"]}
        require(set(data)=={at for at,t in h.sample(events.values()) if "first" in t},
                "changed opportunity sample")
        for at,record in data.items():
            groups[spec[0]].append(window(record,events[at],flags,signs))
    worlds = [{k:fmean(w[k] for w in group) for k in KEYS} for group in groups.values()]
    require(worlds, "no eligible world")
    mse = {k:fmean(v[k] for v in worlds) for k in KEYS}
    comparisons = {}
    for a,b in (("direct48","direct12"),("credit48","credit12"),("credit48","zero"),
                ("direct48","zero"),("credit12","zero"),("direct12","zero")):
        delta = [v[a]-v[b] for v in worlds]
        comparisons[a+"-"+b] = dict(lower=sum(x< -EPS for x in delta),
                                  higher=sum(x>EPS for x in delta),
                                  ties=sum(abs(x)<=EPS for x in delta))
    return dict(lock=tag,archive=digest(path),worlds=len(worlds),openings=sum(map(len,groups.values())),
                flags=flags, contrasts=comparisons, signs=signs,mse=mse,rmse={k:sqrt(v) for k,v in mse.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--freeze",action="store_true")
    group.add_argument("--write",action="store_true")
    args = cli.parse_args()
    if args.freeze:
        print(lock(True))
    else:
        result = compute()
        if args.write:
            save_json(REPORT,result)
        else:
            require(result==json.loads(REPORT.read_bytes()),"tail report mismatch")
        print(digest(REPORT),result["rmse"])
