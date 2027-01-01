"""A second numerical check. Standard library only, no imported controller or study code.

The action-account replay checks the costs separately. Here the serialized path
means are taken as inputs. Arithmetic up to bootstrap input is decimal. The
bootstrap order statistics use a separate implementation of inclusive quantiles.
"""
from collections import defaultdict
from decimal import Decimal as D, localcontext
from gzip import open as gzopen
from hashlib import sha256
import json
from math import prod
from pathlib import Path
from random import Random
from statistics import quantiles
from struct import iter_unpack
from base64 import b64decode

HERE = Path(__file__).resolve().parent


def require(ok, label):
    if not ok:
        raise ArithmeticError(label)


def read(label):
    return json.loads((HERE/f"horizon224_{label}.json").read_bytes(), parse_float=D)


def rows(label, report):
    path = HERE/f"horizon224_{label}.jsonl.gz"
    require(sha256(path.read_bytes()).hexdigest()==report["archive"],"archive")
    with gzopen(path) as fp:
        for line in fp:
            yield json.loads(line,parse_float=D)


def avg(x):
    seq = tuple(x)
    return sum(seq,D(0))/len(seq)


def near(a,b):
    require(abs(D(a)-D(b))<D("2e-11"),(a,b))


def intervals(series, seed):
    # All items in a family share the same draw sequence.
    rng = Random(seed)
    x,y = (list(map(float,v)) for v in series)
    n = len(x)
    require(len(y)==n, "world count")
    pairs = [[],[]]
    for _ in range(50_000):
        ids = [rng.randint(0,n-1) for _ in range(n)]
        pairs[0].append(sum(x[i] for i in ids)/n)
        pairs[1].append(sum(y[i] for i in ids)/n)
    for sample in pairs:
        bounds = quantiles(sample,n=80,method="inclusive")
        yield bounds[0], bounds[-1]


def candidate(arms,p,j):
    # For each assignment, use the product of the *other* probabilities
    # as the contrast weight. This does not call the estimator under review.
    pi = {z:prod(v if b=="1" else 1-v for b,v in zip(z,p,strict=True)) for z in arms}
    directions = {z:pi[z]/(1-p[j] if z[j]=="0" else -p[j]) for z in arms}
    contrast = [sum(directions[z]*v["means"][k] for z,v in arms.items()) for k in range(3)]
    tail = (4*contrast[2]-contrast[1])/3
    result = {"zero":tail**2}
    for index,k in enumerate(("12","48")):
        target = contrast[index]
        q = {z:v["credit"][k] for z,v in arms.items()}
        learned = {z:v["credit"][j] for z,v in q.items()}
        near(sum(pi[z]*learned[z] for z in q),target)
        raw2 = sum((v["origin"]-arms[z]["means"][index])**2 * directions[z]**2/pi[z]
                   for z,v in q.items())
        fit2 = sum(pi[z]*u*u for z,u in learned.items())
        result["raw"+k] = raw2-target*target
        result["noise"+k] = fit2-target*target
        result["credit"+k] = fit2-2*tail*target+tail**2
        result["direct"+k] = (target-tail)**2
        result["difference"+k] = fit2-raw2
    return result


def credit():
    report, tail = read("v224"),read("tail")
    require(report["archive"]==tail["archive"],"tail source")
    by_subject = defaultdict(list)
    openings = 0
    for row in rows("v224",report):
        for lo,high in ((1024,1535),(1536,2048)):
            first = next((e for e in row["path"]["events"] if lo<=e[0]<=high),None)
            if first is None:
                continue
            item, = [v for v in row["forks"] if v["at"]==first[0]]
            group = [candidate(item["paths"],first[2],j) for j in range(len(first[1]))]
            by_subject[row["seed"]].append({k:avg(v[k] for v in group) for k in group[0]})
            openings += 1
    require(openings==report["first"]==tail["openings"],"opening count")
    def values(k):
        return [avg(v[k] for v in group) for group in by_subject.values()]
    for key,v in tail["mse"].items():
        near(avg(values(key)),v)
    delta = [values("difference"+h) for h in ("12","48")]
    for key,x,bounds in zip(("12","48"),delta,intervals(delta,62407654),strict=True):
        r = report["precision"][key]
        near(avg(values("raw"+key)),r["ht_rmse"]**2)
        near(avg(values("noise"+key)),r["policy_rmse"]**2)
        near(avg(x),r["mse_delta"]["mean"])
        for a,b in zip(bounds,r["mse_delta"]["interval"],strict=True):
            near(a,b)
    return openings


def growth():
    report = read("growth")
    worlds = defaultdict(list)
    severe = [0,0]
    first = [[],[]]
    early_change = [0,0]
    count = 0
    for row in rows("growth",report):
        event = row["trigger"]
        benefits = [D(0),D(0)]
        if event:
            count += 1
            branches = event["paths"]
            def commands(name):
                tape = b64decode(branches[name]["log"], validate=True)
                return list(iter_unpack("<HBI", tape))
            normal = commands("free")
            for j,name in enumerate(("pause","child")):
                altered = commands(name)
                pair = list(zip(normal,altered,strict=True))
                at = next((k for k,(a,b) in enumerate(pair,1) if (a[0]&7)!=(b[0]&7)),None)
                if at is not None:
                    first[j].append(at)
                early_change[j] += int(branches[name]["means"][0]!=branches["free"]["means"][0])
                benefits[j] = branches[name]["means"][2]-branches["free"]["means"][2]
                severe[j] += sum(bool(b[1]&16)-bool(a[1]&16) for a,b in pair)
        worlds[row["seed"]].append(benefits)
    require(len(worlds)==48 and all(len(v)==2 for v in worlds.values()), "growth worlds")
    require(count==report["counts"]["triggered"], "trigger coverage")
    values = [[(rows[0][j]+rows[1][j])/2 for rows in worlds.values()] for j in range(2)]
    for j,bounds in enumerate(intervals(values,62419011)):
        r = report["summary"][("pause","child")[j]]
        require(severe[j]==r["severe_steps"], "severe steps")
        near(avg(values[j]),r["unconditional"])
        for a,b in zip(bounds,r["interval"],strict=True):
            near(a,b)
        require(len(first[j])==report["counts"][("pause","child")[j]+"_actions"], "action divergences")
    return dict(triggered=count,first_action=[min(v,default=None) for v in first],
                changed_48_means=early_change)


if __name__ == "__main__":
    with localcontext() as ctx:
        ctx.prec = 48
        print("Reconstructed first-window MSEs, disjoint tail and parent contrasts",
              credit(),growth())
