"""Post-run alignment erratum for the frozen duration verifier.

A ticket in Reconstruction.exits remains stamped for another 16 ticks after
resolution. Overwriting that key on a new conflict preserves its OLD dictionary
position. The agent removes then re-enters a site. A single receipt per tick
gives a unique independent episode start. Emit reconstructed rows in that order,
without changing or reordering the archive, probabilities, outcomes, or scores.
Original verifier and analysis are still required, and both retain their hashes.
"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from struct import Struct
from unittest.mock import patch

import check_duration226 as chk
import duration226 as lab
import duration226_stats as stats
from analysis225 import finalize
from data219 import HERE, digest
from lab225 import readback, require

ARCHIVE = "78e80b4d8b31146ce5bea4b4bec240de8207cb744297983f3d9892cf6c2c1352"
LOCK = "df714fed42278a8d76cb18b09dbde99aa9db436a23f327792d80447ef05a7145"
KEY = Struct("<IHHB")


def order(rows, t):
    require(all(r[0]==t and r[1]<=t and r[10]==t-r[1] for r in rows), "alarm clock")
    require(len({r[1] for r in rows})==len({r[3] for r in rows})==len(rows),
            "duplicate onset or station")
    return sorted(rows, key=lambda row:row[1])


def align(data, specs, analyze):
    counters, examples = Counter(), []
    changed = set()
    original, rebuilt = sha256(), sha256()
    world = None

    def ledger():
        nonlocal world
        for (seed,*_),row in zip(specs,data,strict=True):
            world = seed
            for rec in lab.records(row["alarms"],lab.ALARM):
                original.update(KEY.pack(seed,rec[0],rec[1],rec[3]))
                counters["archived"] += 1
            counters["worlds"] += 1
            yield row

    class Chronological(chk.Reconstruction):
        def alarms(self,t):
            batch = list(super().alarms(t))
            if not batch:
                return
            fixed = order(batch,t)
            counters["times"] += 1
            counters["multi"] += len(fixed)>1
            if fixed!=batch:
                changed.add(world)
                counters["reordered_times"] += 1
                counters["moved"] += sum(a!=b for a,b in zip(batch,fixed,strict=True))
                if len(examples)<5:
                    examples.append(dict(seed=world,t=t,
                        original_verifier=[[r[3],r[1]] for r in batch],
                        chronological=[[r[3],r[1]] for r in fixed]))
            for r in fixed:
                rebuilt.update(KEY.pack(world,t,r[1],r[3]))
                counters["replayed"] += 1
                yield r

    with patch.object(chk,"Reconstruction",Chronological):
        result = analyze(ledger(),specs)
    counts = result["counts"]
    require(counters["worlds"]==len(specs) and
            counters["archived"]==counters["replayed"]==counts["queries"]
            and original.digest()==rebuilt.digest(),"key coverage")
    return result,dict(counts=counters,examples=examples,worlds_reordered=len(changed),
                       checked_predictions=15*counters["replayed"],abs_tol=2e-12,
                       key_digest=original.hexdigest(),reconstructed_digest=rebuilt.hexdigest())


def main(write=False):
    lock = lab.check()
    archive = digest(HERE/(lab.NAME+".jsonl.gz"))
    require((lock,archive)==(LOCK,ARCHIVE),"Inputs changed")
    jobs = lab.specs()
    result,log = align(readback(lab.NAME,lock,jobs), jobs, stats.analyze)
    result.update(lock=lock,archive=archive)
    log.update(lock=lock,archive=archive,source=digest(HERE/"duration_order226.py"))
    finalize("order226.json",log,write)
    finalize("duration226.json",result,write)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--write",action="store_true")
    main(cli.parse_args().write)
