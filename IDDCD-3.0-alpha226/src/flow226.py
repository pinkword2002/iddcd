"""Observe the existing portable demo. No intervention, new world or new outcome test."""
from argparse import ArgumentParser
from collections import Counter
from unittest.mock import patch

from analysis225 import finalize
from audit217 import ARCS, check_six
from audit218 import record_calls
from check218 import require
from data219 import HERE, digest
from example226 import CUT, Individual226, simulate
from kernel226 import study_id

EXPECTED = "1991c265005097883b6b89fe993cdae011031267ec02acdc2f7ff18dccd60a58"
LABELS = ("normal", "familiar", "direct", "residual", "attributed", "disagreement")


def observe():
    original = Individual226.decide
    panels = {"teach": Counter(), "withdrawn": Counter()}
    examples = {}
    totals = Counter()
    previous = None

    def record(a, o, d, **kw):
        nonlocal previous
        n = a.t + 1
        cmd = original(a, o, d, **kw)
        row = Counter()
        check_six(a, o, cmd, n, calls, row)
        calls.clear()
        route = a.last["route"]
        require(route in ARCS and sum(row[k] for k in ARCS) == 1, "missing route", n)
        six = a.perspectives()["six"]
        situation = "present" if six[2] else "external" if six[3] else "residual"
        require(row["residual"] == int(situation == "residual"), "erased residual", n)
        row["present"] = int(situation == "present")
        row["external"] = int(situation == "external")
        crossing = None
        if previous and situation != previous:
            crossing = previous + ">" + situation
            row[crossing] += 1
        previous = situation
        totals.update(row)
        panels["teach" if n <= CUT else "withdrawn"].update(row)
        if n > CUT:
            for label in (route, situation, crossing, "attributed", "disagreement"):
                if not label or not row[label] or label in examples:
                    continue
                examples[label] = dict(step=n, site=o.site, route=route,
                                       slots=list(six), command=cmd)
        return cmd

    with record_calls() as calls, patch.object(Individual226, "decide", record):
        demo, _ = simulate()
        require(not calls and demo["mode"] == "adaptive226" and demo["action_digest"] == EXPECTED,
                "passive instrumentation changed the demo")
    for group, n in (("teach", CUT), ("withdrawn", demo["steps"] - CUT)):
        tally = panels[group]
        require(sum(tally[x] for x in ARCS) == n and
                sum(tally[x] for x in ("present", "external", "residual")) == n
                and tally["disagreement"] <= tally["attributed"] <= n,
                "mismatched route tally", group)
    require(all(totals[k] > 0 for k in LABELS) and demo["steps"] == 3904, "missing demo coverage")
    return dict(source=digest(HERE / "flow226.py"), study=study_id(), action_digest=EXPECTED,
                seed=demo["world"], cut=CUT, steps=demo["steps"], routes=ARCS,
                counts=panels, total=totals, first_after=examples)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = observe()
    finalize("flow226.json", result, args.write)
    print("demo, teaching and withdrawn", result["counts"])
