"""Run from the project root with Python 3.11+, standard library only."""
from argparse import ArgumentParser
from platform import python_version
from time import monotonic
import ast
import gzip
import json

from check218 import require
from .plan import (ARCHIVE, ARMS, CUT, DATA, DEV, FIRST, HERE, LIMITS, LOCK, N, ROOT,
                   SLICES, SOURCE_SHA, TASKS, WORK, digest, encode, save, verify_lock)

PREFLIGHT = HERE/"preflight.json"


def paths():
    yield DATA
    yield HERE/"PLAN.md"
    yield HERE/"SOURCE.md"
    yield from sorted(HERE.glob("*.py"))
    yield ROOT/"definitions"/"IDDCD-core-designs.md"
    yield ROOT/"definitions"/"IDDCD-six-way-interaction.md"


def dependencies():
    """Freeze Python files in the local absolute-import closure, including lazy imports."""
    pending = list(HERE.glob("*.py"))
    found = set(pending)
    while pending:
        p = pending.pop()
        for node in ast.walk(ast.parse(p.read_bytes())):
            mods = ([b.name for b in node.names] if isinstance(node,ast.Import)
                    else [node.module] if isinstance(node,ast.ImportFrom) and not node.level else [])
            for m in mods:
                q = ROOT/(m.replace(".","/")+".py")
                if q.is_file() and q not in found:
                    found.add(q)
                    pending.append(q)
    require(ROOT/"mind239.py" in found,"candidate unavailable")
    return sorted(found)


def seal(full):
    require(digest(DATA)==SOURCE_SHA,"source changed")
    core = dict(first=FIRST,n=N,arms=ARMS,tasks=TASKS,cut=CUT,slices=SLICES,limits=LIMITS,
                dev=DEV,files={str(p.relative_to(ROOT)):digest(p) for p in paths()})
    core = json.loads(encode(core))
    if PREFLIGHT.exists():
        require(json.loads(PREFLIGHT.read_bytes())==core,"preflight drift")
    if full:
        require(PREFLIGHT.exists(),"lock the external protocol before the core")
        core["files"].update({str(p.relative_to(ROOT)):digest(p) for p in dependencies()})
        core["files"][str(PREFLIGHT.relative_to(ROOT))] = digest(PREFLIGHT)
        core.update(candidate="Individual239",python=python_version())
    f = LOCK if full else PREFLIGHT
    if f.exists():
        frozen = json.loads(f.read_bytes())
        require(frozen==core,"different existing lock")
    else:
        require(not ARCHIVE.exists(),"cannot create a lock on existing results")
        save(f,core)
    print(f.name,digest(f),len(core["files"]),"files")


def load(blob,seal,seed):
    x = json.loads(blob)
    require(x["seal"]==seal and x["seed"]==seed and encode(x)==blob.rstrip(b"\n"),"stale row")
    return x


def batch(recompute):
    from .feed import table
    from .simulate import cohort
    from .verify import records, audit
    code = verify_lock()
    data,raw = table(),records()
    cache = WORK/code
    cache.mkdir(parents=True,exist_ok=True)
    start = monotonic()
    path = cache/"replayed.gz"
    with path.open("wb") as f, gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as out:
        for i,seed in enumerate(range(FIRST,FIRST+N)):
            p = cache/(str(seed)+".gz")
            if recompute or not p.exists():
                x = cohort(seed,data)
                # Transactional shard creation after local independent replay.
                audit(x,raw)
                blob = encode(dict(seal=code,**x))+b"\n"
                if p.exists():
                    require(gzip.decompress(p.read_bytes())==blob,"non-reproducible shard")
                else:
                    tmp = p.with_suffix(".part")
                    tmp.write_bytes(gzip.compress(blob,mtime=0))
                    tmp.replace(p)
            blob = gzip.decompress(p.read_bytes())
            load(blob,code,seed)
            out.write(blob)
            print("world",i+1,"of",N,"seconds",round(monotonic()-start,1),flush=True)
    require(code==verify_lock(),"changed during execution")
    if ARCHIVE.exists():
        with gzip.open(path) as a, gzip.open(ARCHIVE) as b:
            for l,r in zip(a,b,strict=True):
                require(l==r,"regenerated trajectory differs")
    else:
        # Keep an incomplete archive out of the public path on interruption.
        path.replace(ARCHIVE)
    print(ARCHIVE.name,digest(ARCHIVE),flush=True)
    from .verify import verify
    from .stats import study
    verify()
    study()


def sample():
    from .feed import table
    from .simulate import cohort
    from .verify import rows
    data = table()
    for row in rows():
        seed = row["seed"]
        if seed in {FIRST,FIRST+N-1}:
            require(encode(cohort(seed,data))==encode(row),"sample replay drift")
            print("reproduced all arms",seed,flush=True)


def main():
    p = ArgumentParser()
    p.add_argument("command",choices=("dev","candidate","prepare","freeze","study","rebuild","sample"))
    arg = p.parse_args().command
    if arg in ("dev","candidate"):
        from .smoke import run
        run(placeholder=arg=="dev")
    elif arg in ("prepare","freeze"):
        seal(arg=="freeze")
    elif arg=="sample":
        sample()
    else:
        batch(arg=="rebuild")


if __name__=="__main__":
    main()
