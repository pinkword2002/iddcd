"""Regenerate in a temporary folder and compare all data files byte for byte."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
from run import execute,ROOT
from frontier import run
with TemporaryDirectory() as td:
    out=Path(td)
    execute(out)
    run(out)
    actual=sorted(p.name for p in out.iterdir())
    assert actual==sorted(p.name for p in (ROOT/'results').iterdir())
    for f in actual:
        a=(out/f).read_bytes()
        if a!=(ROOT/'results'/f).read_bytes(): raise ValueError(f+" changed")
        print("OK",f,hashlib.sha256(a).hexdigest())
