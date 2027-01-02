"""Read-only audit of the six factual MSE contrasts specified in plan239.md.

Run with CPython from the source bundle:
    python3 -BES calibration_grid239.py results239.json

The input may also contain only the tests.calibration object. No trajectories,
simulators, subject or other result files are loaded. Output goes to stdout.
"""
import argparse
from fractions import Fraction
import json
from math import fsum, isfinite
from pathlib import Path
import sys

_DIR = Path(__file__).resolve().parent
_ROOT = _DIR.parent.parent if _DIR.parent.name == ".runtime" else _DIR
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from audit227_exact import endpoints
from mass227 import ranks

FAMILY = 6
GRID = 100
EPS = Fraction(1, 10**12)
NMAX = {"main": 224, "long": 112}
KEYS = tuple(f"{g}.{k}.MSE" for g in NMAX for k in ("naive", "shrink", "adaptive"))


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def interval(order, n, grid, pad):
    left, right = (Fraction(i, n * grid) for i in order)
    lo, hi = left - pad, right + pad
    return dict(resolution=grid, order=list(order), pad=float(pad),
                interval=[float(lo), float(hi)], passed=hi < 0,
                improved=hi < 0, worse=lo > 0,
                direction="lower" if hi < 0 else "higher" if lo > 0 else "unresolved")


def compare_one(entry):
    """Verify the archived decision and compute the fixed-grid decision independently."""
    n = entry["n"]
    require(type(n) is int and 0 <= n <= max(NMAX.values()), "invalid world count")
    if n == 0:
        require(entry["passed"] is False and not entry.get("world_sums"), "invalid empty cell")
        return dict(n=0, reason="no scored worlds", fixed=None, frozen=None,
                    pass_changed=False, direction_changed=False)
    xs = entry["world_sums"]
    require(len(xs) == n and all(type(x) in (int, float) and isfinite(x) and
                                abs(x) <= 144 + 1e-9 for x in xs), "invalid MSE vector")
    require(entry["family"] == FAMILY and entry["denominator"] == 1 and
            entry["strict"] is True and entry["margin"] == 0, "unexpected calibration metadata")
    mean = fsum(xs) / n
    require(mean == entry["mean"], "invalid world mean")
    terms = [round(x * GRID) for x in xs]
    proof = ranks(terms, FAMILY)
    integer = list(endpoints(tuple(sorted(terms)), FAMILY))
    require(proof["order"] == integer, "fixed-grid ranks disagree")
    # Apply the written outward allowance even if the exact differences all vanish.
    pad = Fraction(1, 2 * GRID) + EPS
    fixed = interval(integer, n, GRID, pad)
    near = any(xs) and min(abs(i) for i in integer) <= n * GRID * pad
    q = entry["resolution"]
    require(q == (4 * GRID if near else GRID), "unexpected frozen grid selection")
    archived = entry["proof"]["order"]
    if q == GRID:
        require(archived == integer, "frozen ranks disagree with fixed grid")
    original_pad = Fraction(1, 2 * q) + EPS if any(xs) else Fraction(0)
    frozen = interval(archived, n, q, original_pad)
    for key in ("pad", "interval", "passed", "improved", "worse"):
        require(frozen[key] == entry[key], f"invalid frozen metadata {key}")
    return dict(n=n, mean=mean, all_zero=not any(xs), fixed=fixed, frozen=frozen,
                fixed_mass_proof=proof, fixed_integer_order=integer, ranks_agree=True,
                pass_changed=fixed["passed"] != frozen["passed"],
                direction_changed=fixed["direction"] != frozen["direction"])


def compare(tests_calibration):
    """Input is the six-item tests.calibration mapping from the paired analysis."""
    require(set(tests_calibration) == set(KEYS), "expected all six calibration contrasts")
    out = {}
    for name in KEYS:
        entry = tests_calibration[name]
        require(entry["n"] <= NMAX[name.split(".")[0]], f"too many worlds in {name}")
        out[name] = compare_one(entry)
    for group in NMAX:
        require(len({v["n"] for k, v in out.items() if k.startswith(group + ".")}) == 1,
                "channels have different coverage")
    return dict(family=FAMILY, resolution=GRID, tail="1/240", tests=out,
                checked=sum(row["n"] > 0 for row in out.values()),
                pass_changed=[k for k, v in out.items() if v["pass_changed"]],
                direction_changed=[k for k, v in out.items() if v["direction_changed"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    data = json.loads(parser.parse_args().input.read_text(encoding="utf-8"))
    table = data["tests"]["calibration"] if "tests" in data else data
    print(json.dumps(compare(table), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
