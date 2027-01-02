"""Read source modules only. Run synthetic checks with python3 -BES synthetic239.py."""
from base64 import b64encode
from collections import Counter
from copy import deepcopy
from itertools import product
import json
import math
import os
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent if HERE.parent.name == ".runtime" else HERE
sys.path[:0] = [str(HERE), str(ROOT)]


def source_only(event, args):
    if event == "open":
        f, _, mode = args
        if isinstance(f, (str, bytes)):
            p = Path(os.fsdecode(f)).resolve()
            if mode & 3 or (p.is_relative_to(ROOT) and (
                    p.suffix not in (".py", ".pyc") or
                    ".runtime" in p.parts and not p.is_relative_to(HERE))):
                raise RuntimeError(f"not a read-only source import {p}")


if __name__ == "__main__":
    sys.addaudithook(source_only)

import bench239 as b
import calibration_grid239 as grid
import check239 as check
import fork239 as fork
import stats239 as st
from audit227_exact import endpoints
from check218 import physical
from check225 import score
from choice228 import options
from forecast229 import Calibration229
from guard230 import restricted230
from horizon224 import pack
from lab225 import counts
from mass227 import ranks


def rank_check():
    trials = 0
    for x in ([2], [0, 0], [-3, 0, 5], [3, -1, -7, 2], [5, -5, 5, 3, 0],
              [4, 5, 6, 0, -1, 5]):
        sums = sorted(map(sum, product(x, repeat=len(x))))
        total = len(sums)
        for family in (1, 4, 6, 22, 24, 27, 270):
            den = 40 * family
            direct = [sums[(total * j - 1) // den] for j in (1, den - 1)]
            assert direct == ranks(x, family)["order"] == list(endpoints(x, family))
            trials += 1
    assert st.test([2] * 4, 400, 270, .005, False)["passed"]
    assert not st.test([2] * 4, 400, 270, .005, True)["passed"]
    assert not st.test([0] * 4, 10, 22)["passed"]
    return trials


def pairing():
    design = {}
    streams = {}
    # Only the predeclared design is used. No actor or physical world is created.
    for seed, scene, stream, n, g in b.specs():
        assert streams.setdefault(seed, stream) == stream
        panel = scene if g in ("pulse", "guard") else g
        dummy = dict(metrics={k: 0 for k in st.LIMITS},
                     agent=dict(calibration=dict(graded=1, sse=[0.] * 4)))
        design.setdefault(panel, []).append(dict(seed=seed, scene=scene, n=n-b.CUT,
                          arms={m: dummy for m in b.GROUPS[g][-1]}))
    assert len(streams) == len(set(streams.values())) == 832
    sizes = dict(main=224, long=112, pulses=256, stable=64, single12=64,
                 wide48=64, parts=128, endure=48)
    tests = list(st.jobs(design))
    families = Counter(t[0] for t in tests)
    assert len(set(t[:4] for t in tests)) == len(tests) == 325
    assert families == dict(primary=22, risk=270, ablation=27, calibration=6)
    for family, g, arm, metric, x, den in tests:
        assert len(x) == sizes[g] and not any(x)
        width = 4 if g in ("main", "parts") else 1
        if metric in ("S", "C"):
            assert den == width * design[g][0]["n"]
        else:
            assert den == (1 if metric == "MSE" else width)
    rows = []
    for i, (seed, graded, sse) in enumerate(((1, 3, 12), (1, 1, 0), (2, 0, 0),
                            (2, 0, 0), (3, 1, 1), (3, 0, 0))):
        full = dict(agent=dict(calibration=dict(graded=graded, sse=[0, sse, 0, 0])),
                    metrics={"S": i / 10})
        rows.append(dict(seed=seed, scene=str(i % 2), n=10,
                         arms={st.F: full, "plain": dict(metrics={"S": .1})}))
    assert st.contrasts(rows, "plain", "S") == ([-1, 3, 7], 20)
    assert st.errors(rows, 1) == [3, 1]
    assert fork.world_average({1: [2]*5, 2: [], 3: [-4]}, lambda x: x) == [2., -4.]
    return families


def calendars():
    gaps = [(.75, 0, 0, 0, 0), (1., 0, 0, 0, 0), (0, .75, 0, 0, 0),
            (0, 0, 0, 0, 0), (0, 0, 1., 0, 0)]
    assert counts(gaps) == score(gaps) == dict(S=.8, C=.4, D=.14, L=3, Y=2)
    cal = Calibration229()
    labels, path = [], []
    key = (False, False, True, True)
    for i in range(65):
        t = b.CUT + i
        f = list(cal.predict(2., key))
        if cal.prepare(t, key, f):
            labels.append([t+1, 0, key, f, 0, 0, .7, .2, 1, 0, 0., 12.])
        hit = i % 7 in (0, 1, 2)
        path.append((0, 16 * hit, 0))
        cal.settle(t+1, hit)
        if i < 11:
            assert not cal.cells
        elif i == 11:
            assert cal.last[3] == 6
    assert labels[1][3] == [2.] * 4 and labels[2][3][1] == 6.
    actor = dict(labels=labels, agent=dict(calibration=cal.summary()))
    ticks = range(b.CUT + len(path))
    _, totals = check.score_fields(path, actor, ticks)
    assert (totals["enrolled"], totals["graded"], totals["censored"]) == (11, 9, 2)
    bad = deepcopy(actor)
    bad["labels"][1][3][1] = 6.
    try:
        check.score_fields(path, bad, ticks)
    except AssertionError as error:
        assert "residual look-ahead" in str(error)
    else:
        raise AssertionError("immature residual was accepted")
    # This field is carried through, not independently reproduced by score_fields.
    changed = deepcopy(actor)
    changed["labels"][0][6] = .71
    assert check.score_fields(path, changed, ticks)[1] == totals
    return dict(entered=totals["enrolled"], mature=totals["graded"], tail=totals["censored"])


def intervention():
    # First intervention has exactly 192 steps left. A second change has only 191.
    t0 = b.CUT + 1
    n = t0 + 192
    root = (0, (.75, 0., 0., 0., 0.), (0,)*20, 0)
    frame = (((0, 0, 0),)*20, (4,)*20, (0,)*20, frozenset(),
             (0.,)*5, 0, 0, .4, False)
    ticks = [frame]*n

    def fabricate(start, when):
        state = root
        tape = []
        for i in range(start, n):
            cmd = 4 if i == when else 0
            state, _, high, hit, *_ = physical(state, frame, i, cmd, 0)
            tape.append((cmd, 16*high + 32*hit, int(start == i == t0)))
        return tape

    natural = fabricate(0, t0 + 6)
    alt = fabricate(t0, t0)
    meta = b"".join(b.CODE.pack(1, 1 if i == t0 else 2 if i == t0+1 else 0, 0, 0)
                    for i in range(b.CUT, n))
    def label(t, role, eta):
        return [t, 0, [], [], 0, role, .7, .2, eta, 0, 0., 12.]
    lead = dict(prefix=pack(natural[:b.CUT]), actions=pack(natural[b.CUT:]),
                meta=b64encode(meta).decode(), labels=[label(t0+1, 0, 7),
                      label(t0+7, None, 1), label(n, 0, 2)])
    event = dict(t=t0+1, kind="group", mask=1, commands=pack(alt), high=True,
                 chosen=0, reference=-1, raw=.4, floor=.2, forecast=.8)
    rec = dict(natural=fork.fingerprint(lead), events=[event], censored=1, steps=n+192)
    with patch.object(fork, "calendar", return_value=(root, ticks)):
        result = fork.grade((0, "fixture", 7, n, "main"), lead, rec)
    w, = result["windows"]
    assert result["tail"] == w["shortfall"] == 1
    assert w["effects"] == [[6, 0, 6, 0, 0]]*3
    assert math.isclose(w["err"], 6.8**2 - 6**2)
    assert math.isclose(w["correction"], 6.8**2 - 6.4**2)
    assert all(result["arrivals"][k] == 1 for k in
               ("eligible", "acquired", "unspecified", "right_censored"))
    return dict(complete=1, tail=1, severe_difference=[e[0] for e in w["effects"]])


def calibration_fixture():
    table = {k: st.test([v]*4, 1, 6, precision=100) for k, v in zip(
        grid.KEYS, (-.004, 0., .004, -.012, .012, .001), strict=True)}
    report = grid.compare(json.loads(json.dumps(table)))
    assert report["checked"] == 6
    assert report["pass_changed"] == ["main.naive.MSE"]
    assert report["direction_changed"] == ["main.naive.MSE", "main.adaptive.MSE"]
    changed = report["tests"]["main.naive.MSE"]
    assert not grid.compare_one(st.test([], 1, 6, precision=100))["pass_changed"]
    return dict(value=-.004, n=4, fixed=changed["fixed"]["interval"],
                frozen=changed["frozen"]["interval"])


def ablation():
    example = {0: dict(mixed=False, persistent=[.99], later_pair=True, peers=3)}
    assert restricted230(example, (0,), 31, {0: (0,)}, True, options("noemergency239"), {}) == ()
    assert options("flat239")["cells"] is False
    assert options("nofilter239")["filter"] is False
    assert options("nobudget239")["budget"] is False
    return True


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    print(json.dumps(dict(source="synthetic only", exhaustive_ranks=rank_check(),
        families=pairing(), forecast=calendars(), fork=intervention(),
        mse=calibration_fixture(), ablation=ablation()), indent=2, sort_keys=True))
