"""Optional fourth process, solely for queued long cases of the sealed trial.

The ordinary bench226 command is sufficient. This helper never assembles or
changes the evidence archive. The original collector still checks and orders
every case. To keep the two ends apart it stops before the last 24 pending jobs.
"""
from argparse import ArgumentParser
from os import link
from pathlib import Path
from tempfile import TemporaryDirectory

import bench226 as study
from lab225 import shard
from data219 import HERE, digest, load_rows


def filename(spec):
    return "_".join(map(str, spec[:2])) + ".jsonl.gz"


def work(todo, folder):
    for i in range(len(todo)-1, -1, -1):
        spec = todo[i]
        if spec[-1] != "long":
            break
        if (folder / filename(spec)).exists():
            continue
        if i < 24 or any((folder / filename(s)).exists() for s in todo[i-24:i]):
            break
        yield spec


def add(todo, folder, seal, dry=False):
    if not folder.is_dir() or not (folder/filename(todo[0])).is_file():
        raise RuntimeError("start bench226.py run first")
    if dry:
        print("remaining eligible long runs", len(list(work(todo, folder))))
        return
    n = 0
    with TemporaryDirectory(dir=folder.parent) as tmp:
        for spec in work(todo, folder):
            provisional = Path(shard((study.NAME, Path(tmp), seal, spec, study.run)))
            dest = folder / filename(spec)
            if provisional.name != dest.name:
                raise RuntimeError("path contract changed")
            try:
                link(provisional, dest)
            except FileExistsError:
                if digest(provisional) != digest(dest):
                    raise RuntimeError("overlapping computations disagree")
                break
            record, = load_rows(dest)
            if record["seal"] != seal or record["spec"] != list(spec):
                raise RuntimeError("wrong job at destination")
            n += 1
            print("long", spec[0], digest(dest), flush=True)
    print("completed long jobs", n)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--dry-run", action="store_true")
    args = cli.parse_args()
    seal = study.check()
    add(list(study.specs()), HERE/".runtime"/study.NAME/seal, seal, args.dry_run)
