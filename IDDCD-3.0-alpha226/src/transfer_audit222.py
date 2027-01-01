"""Exploratory integer audit of frozen 222 transfer paths. No policy imports or reruns."""
from argparse import ArgumentParser
from base64 import b64decode
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from struct import iter_unpack
from zlib import decompress

from audit_check221 import Calendar, step

ROOT = Path(__file__).resolve().parent
WORLD = range(32230000, 32230032)
ARMS = ("graft", "placebo", "blank")
SCENES = ("cycle", "relay")
COUNT, RNG, HALF = 50000, 32219607, 1120
ARCHIVE = "51cde89e8c436c49779e9fe38fb1464bf8bfbf3512e514fb3f4e59a90ee394d7"


def check(ok):
    if not ok:
        raise ValueError("transfer ledger mismatch")


def replay(cal, scene, run):
    state = cal.root
    stream = decompress(b64decode(run["actions"], validate=True))
    check(len(stream) == 6*HALF)
    blocks = [0]*10
    for i, (mark, _) in enumerate(iter_unpack("<HB", stream)):
        state, _, _, _ = step(cal, scene, i, state, mark & 7, (mark >> 3) & 511)
        blocks[i//224] += max(state[1]) >= .75
    check([x/224 for x in blocks] == [r[1] for r in run["blocks"]])
    check(sum(blocks) == run["high"] and run["post"]["S"] == sum(blocks)/(2*HALF)
          and run["post"]["late"] == sum(blocks[5:])/HALF)
    return [sum(blocks[:5]), sum(blocks[5:])]


def archive(path):
    donors, rows = {}, {}
    with gzip.open(path, "rt", encoding="utf8") as source:
        for line in source:
            r = json.loads(line)
            if r["group"] == "relation" and r["case"] == "pair":
                donors[r["seed"]+20000] = {a: r["arms"][a]["export"]
                                          for a in ("adaptive222", "sham222")}
            if r["group"] == "transfer":
                tag = (r["seed"], r["case"])
                check(tag not in rows and r["steps"] == 2*HALF)
                rows[tag] = r
    check(len(rows) == 64 and set(donors) == set(WORLD))
    out = []
    for seed in WORLD:
        cal = Calendar(seed)
        sizes = [len(donors[seed][a]["rules"]) for a in ("adaptive222", "sham222")]
        record = dict(seed=seed, sizes=sizes)
        for scene in SCENES:
            row = rows[seed, scene]
            check(row["source"] == donors[seed] and row["calendar"] == cal.signature[scene])
            check([row["arms"][a]["network"]["imported"] for a in ARMS] == sizes+[0])
            record[scene] = {a: replay(cal, scene, row["arms"][a]) for a in ARMS}
        out.append(record)
    return out


def exact(samples, family):
    """All n**n ordered bootstrap samples by polynomial exponentiation.

    A base larger than n**n ensures coefficients never carry into each other.
    The k-th digit counts resamples with the k-th integer sum after translation.
    """
    denominator = 40*family
    n, low = len(samples), min(samples)
    total = n**n
    width = 1 + total.bit_length()//8
    polynomial = sum(1 << (8*width*(x-low)) for x in samples)
    degree = n*(max(samples)-low)
    raw = (polynomial**n).to_bytes((degree+1)*width, "little")
    cumulative = nonnegative = 0
    ends = []
    for i in range(degree+1):
        count = int.from_bytes(raw[width*i:width*(i+1)], "little")
        cumulative += count
        value = n*low+i
        if value >= 0:
            nonnegative += count
        for quantile in (1, denominator-1):
            if denominator*(cumulative-count) < quantile*total <= denominator*cumulative:
                ends.append(value)
    check(len(ends) == 2 and cumulative == total)
    return ends, nonnegative/total


def draws(n):
    rng = Random(RNG+n)
    return [bytes(rng.randrange(n) for _ in range(n)) for _ in range(COUNT)]


def measure(x, indices, length=4480, family=2):
    size = length*len(x)
    empirical = sorted(sum(map(x.__getitem__, ix)) for ix in indices)
    monte = []
    factor = 40*family
    for q in (1, factor-1):
        i, f = divmod(q*(COUNT-1), factor)
        monte.append(((factor-f)*empirical[i]+f*empirical[i+1])/factor)
    ends, mass = exact(x, family)
    return dict(family=family, delta=sum(x), denominator=size, pp=sum(x)*100/size,
                sampled_pp=[z*100/size for z in monte], exact_pp=[z*100/size for z in ends],
                sampled_pass=monte[1] < 0, exact_pass=ends[1] < 0,
                exact_nonnegative_mass=mass, direction=[sum(k < 0 for k in x),
                                                       x.count(0), sum(k > 0 for k in x)])


def compare(data, arm, all32, all31):
    delta = lambda row, s, j: row[s]["graft"][j]-row[s][arm][j]
    early, late = [[sum(delta(r, s, j) for s in SCENES) for r in data] for j in (0, 1)]
    net = [x+y for x, y in zip(early, late)]
    result = measure(net, all32)
    result["halves"] = [measure(x, all32, 2240, family=6) for x in (early, late)]
    result["late_minus_early"] = measure([y-x for x, y in zip(early, late)], all32, 2240, family=6)
    result["length_groups"] = {}
    for sign, label in ((0, "equal"), (1, "more"), (-1, "less")):
        group = [d for r, d in zip(data, net)
                 if (r["sizes"][0] > r["sizes"][1])-(r["sizes"][0] < r["sizes"][1]) == sign]
        result["length_groups"][label] = dict(n=len(group), delta=sum(group),
                                               pp=100*sum(group)/(len(group)*4480))
        if sign == 0:
            ends, _ = exact(group, family=2)
            result["length_groups"][label]["exact_pp"] = [
                100*z/(len(group)*4480) for z in ends]
    omitted = []
    for i, row in enumerate(data):
        d = measure(net[:i]+net[i+1:], all31)
        omitted.append(dict(exclude=row["seed"], **d))
    result["delete_one"] = omitted
    result["sensitivity"] = dict(
        point_range_pp=[min(p["pp"] for p in omitted), max(p["pp"] for p in omitted)],
        point_negative=sum(p["delta"] < 0 for p in omitted),
        sampled_pass=sum(p["sampled_pass"] for p in omitted),
        exact_pass=sum(p["exact_pass"] for p in omitted),
        zero_boundary=[p["exclude"] for p in omitted if p["sampled_pp"][1] == 0])
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="read-only verification (default)")
    mode.add_argument("--write", action="store_true", help="regenerate the exploratory summary")
    args = parser.parse_args()
    path = ROOT/"runs222.jsonl.gz"
    baseline = sha256(path.read_bytes()).hexdigest()
    check(baseline == ARCHIVE)
    data = archive(path)
    full, reduced = draws(32), draws(31)
    report = dict(archive=baseline, script=sha256(Path(__file__).read_bytes()).hexdigest(),
                  rule_counts=[sum(r["sizes"][j] for r in data) for j in (0, 1)],
                  worlds=data, results={}, replicates=COUNT, rng=RNG,
                  exploratory=True, unit="percentage points",
                  severe_by_half={a:[sum(r[s][a][j] for r in data for s in SCENES)
                                     for j in (0, 1)] for a in ARMS})
    for arm in ARMS[1:]:
        result = compare(data, arm, full, reduced)
        report["results"][arm] = result
        print(arm, result["delta"], "severe steps, leave-one-out passes",
              result["sensitivity"]["sampled_pass"], result["sensitivity"]["exact_pass"])
    check(sha256(path.read_bytes()).hexdigest() == baseline)
    target = ROOT/"transfer_audit222.json"
    if args.write:
        target.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+"\n",
                          encoding="utf8")
    else:
        check(json.loads(target.read_bytes()) == report)
        print("Verified 32 paired worlds, 430080 archived steps, exact and sampled intervals.")


if __name__ == "__main__":
    main()
