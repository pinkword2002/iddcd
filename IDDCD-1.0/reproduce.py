"""Run each IDDCD experiment in its own process to isolate same-named modules."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENTRY = {
    "M1": "verify.py",
    **{f"P{i:02d}": "verify.py" for i in range(1, 5)},
    "P05": "run.py",
    "P06": "p6.py",
    "P07": "study.py",
    "P08": "continuity.py",
    "P09": "cognition.py",
    "P10": "test10.py",
    "P11": "transfer.py",
    "P12": "p12.py",
    "P13": "p13.py",
    "P14": "paths.py",
    "P15": "stage15.py",
    "P16": "stage16.py",
    "P17": "capabilities.py",
    "P18": "study18.py",
    "P19": "synthesis.py",
}
REFERENCES = {
    "synthesis.py": "summary.txt",
    "audit19.py": "audit.txt",
    "discriminator.py": "discriminator.txt",
}


def launch(stage: str, script: str, *, compare: bool = False) -> None:
    folder = ROOT / stage
    # P05 and later reuse the P01 state model, P04 learner and P05 runner.
    # P02/P03/M1 each have separate local modules of the same names.
    search = [folder]
    if stage not in {"M1", "P01", "P02", "P03", "P04"}:
        search.extend(ROOT / f"P{i:02d}" for i in [1, 4, *range(5, 20)])
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, dict.fromkeys(search))),
               PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PYTHONOPTIMIZE="0",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    print(f"[{stage}] {script}", flush=True)
    result = subprocess.run([sys.executable, script], cwd=folder, env=env,
                            stdout=subprocess.PIPE if compare else None,
                            text=True, encoding="utf-8", check=True)
    if compare:
        ref = folder / "results" / REFERENCES[script]
        if result.stdout != ref.read_text(encoding="utf-8"):
            raise SystemExit(f"Output differs from {ref.name}. Check Python and NumPy versions.")
        print(f"OK  {ref.name}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", nargs="?", type=str.upper, choices=list(ENTRY), default="P19")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Replay and compare all three P19 logs")
    group.add_argument("--script", help="Run another .py file in the named stage directory")
    args = parser.parse_args()
    if args.check:
        if args.stage != "P19":
            parser.error("--check applies only to P19")
        for script in REFERENCES:
            launch("P19", script, compare=True)
    else:
        script = args.script or ENTRY[args.stage]
        if script not in {p.name for p in (ROOT / args.stage).glob("*.py")}:
            parser.error(f"Unknown script for {args.stage}")
        launch(args.stage, script)


if __name__ == "__main__":
    main()
