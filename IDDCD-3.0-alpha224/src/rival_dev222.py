"""Four candidate settings, selected only on development worlds."""
from argparse import ArgumentParser
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

import bench221 as bench
from audit_check221 import SCENES
from calibrate221 import world
from data219 import HERE, save_json
from rival222 import Rival222

SETTINGS = ((12, 0), (12, 6), (24, 0), (24, 6))
SEEDS = (32281000, 32281001)


def develop():
    rng = Random("222/external/develop")
    rows = []
    for seed in SEEDS:
        stream = rng.getrandbits(64)
        for scene in SCENES + ("single12", "wide48"):
            n = 2240 if scene in SCENES else 3600
            row = dict(seed=seed, stream=stream, scene=scene, n=n, arms=[])
            for span, tail in SETTINGS:
                actor = Rival222(714, stream=stream)
                actor.teacher.span, actor.teacher.tail = span, tail
                with patch.object(bench, "setup", world), patch.object(bench, "agent", return_value=actor):
                    trial = bench.trajectory(seed, scene, stream, n, "local")
                row["arms"].append({k: trial[k] for k in ("D", "S", "physical")})
            rows.append(row)
            print(seed, scene, flush=True)
    scores = [fmean(r["arms"][i]["S"] + r["arms"][i]["D"] for r in rows)
              for i in range(len(SETTINGS))]
    winner = SETTINGS[scores.index(min(scores))]
    return dict(rows=rows, settings=SETTINGS, score=scores, selected=winner)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--out", type=Path, default=HERE / ".runtime" / "rival222")
    args = parser.parse_args()
    data = develop()
    save_json(args.out / "rival_dev222.json", data)
    print(data["score"], "selected", data["selected"])
