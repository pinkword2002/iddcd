"""Resolve the single protection comparison whose bootstrap decision flipped.

Post-hoc arithmetic only. Neither the selected population nor the registered
50,000-draw decision changes. Two exact implementations share only the vector
of integer differences reconstructed from the actual actions.
"""
from argparse import ArgumentParser
from fractions import Fraction
from hashlib import sha256
import json

from analysis225 import finalize
from data219 import HERE, digest
from precision226 import distribution
import cross226 as x


ITEM = "adaptive225.pulses.C"
FAMILY = "protection"
ID = FAMILY + "/" + ITEM
POST = 2576
LEVELS = 40 * 58
MARGIN = Fraction(1, 200)


def packed(values):
    """Independent convolution via radix large enough to avoid all carries."""
    n = len(values)
    low = min(values)
    size = ((n**n).bit_length() + 7) // 8
    length = (max(values) - low) * n + 1
    a = sum(1 << (8 * size * (v - low)) for v in values)
    data = (a**n).to_bytes(size * length, "little")
    counts = [int.from_bytes(data[i:i+size], "little") for i in range(0, len(data), size)]
    x.require(sum(counts) == n**n, "coefficient carry")
    return n*low, counts


def evaluate(values):
    n = len(values)
    unit = n * POST
    first, freq = distribution(values)
    x.require(packed(values) == (first, freq), "two count algorithms disagree")
    total = sum(freq)

    def at(index):
        cumulative = 0
        for k, f in enumerate(freq, first):
            cumulative += f
            if cumulative > index:
                return k
        raise ValueError(index)

    def q(frac):
        # Same inclusive, linear rule as the registered simulation. Verify
        # that interpolation and the empirical left quantile coincide.
        k, r = divmod((total-1)*frac, LEVELS)
        left, right = at(k), at(k+1)
        exact = Fraction(left * (LEVELS-r) + r*right, LEVELS)
        x.require(exact == at((frac*total - 1)//LEVELS), "two quantile conventions")
        return exact

    lo = q(1)
    hi = q(LEVELS-1)
    count = sum(f for k, f in enumerate(freq, first) if k*MARGIN.denominator > unit*MARGIN.numerator)
    x.require((hi/unit <= MARGIN) == (count * LEVELS <= total), "margin reference")
    return dict(lower_count=str(lo), upper_count=str(hi), denominator=unit,
                mean=sum(values)/unit, interval=[float(lo/unit), float(hi/unit)],
                population=str(total), mass_above=str(count), tail=count/total,
                threshold=1/LEVELS, passed=hi/unit <= MARGIN, margin=float(MARGIN),
                distribution=sha256(json.dumps([first, freq]).encode()).hexdigest())


def compute():
    x.protocol(HERE)
    data = HERE / "trials226.jsonl.gz"
    paths = {name: HERE / (name + ".json") for name in ("stats226","cross226","sensitivity226")}
    stats, cross, sensitivity = [json.loads(p.read_bytes()) for p in paths.values()]
    raw = digest(data)
    x.require(cross["archive"] == stats["archive"] == raw
              and cross["statistics"] == digest(paths["stats226"])
              and sensitivity["data"] == digest(paths["cross226"])
              and sensitivity["review"] == sensitivity["flip"] == [ID], "selection changed")
    ids, differences = [], []
    for spec, record in x.archive(data):
        seed, case, _, horizon, group = spec
        if group != "guard" or case != "pulses":
            continue
        x.require(horizon-x.CUT == POST, "unexpected denominator")
        measured = x.measure(spec, record)
        ids.append(seed)
        differences.append(measured[x.FULL]["C"] - measured[x.OLD]["C"])
    original = stats["comparisons"][FAMILY][ITEM]
    more = sensitivity["comparisons"][ID]
    pair = cross["paired"][FAMILY][ITEM]
    x.require(ids == pair["seed"] == list(range(32621000, 32621048))
              and [v/POST for v in differences] == pair["delta"]
              and original["family"] * 40 == LEVELS
              and original["margin"] == float(MARGIN), "unmatched cases")
    result = evaluate(differences)
    x.require(original["mean"] == result["mean"], "mean changed")
    return dict(item=ID, lock=x.LOCK, archive=raw, worlds=ids, count_differences=differences,
                first=original["interval"], registered=original["passed"],
                second=more["interval"], replicated=more["replicated"], exact=result,
                source=digest(HERE/"pulse226.py"),
                inputs={k:digest(p) for k,p in paths.items()},
                scope="post-hoc finite resampling check, same observations and original decision")


if __name__ == "__main__":
    cli = ArgumentParser()
    cli.add_argument("--write",action="store_true")
    result = compute()
    finalize("pulse226.json",result,cli.parse_args().write)
    print(result["item"], result["exact"]["interval"], result["exact"]["passed"])
