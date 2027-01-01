"""Continuation-only Alpha 226 child for the local removal test.

Only the paired harness should invoke this module. The input is a locally
created, trusted post-withdrawal data snapshot, followed by printed receipts.
Do not use a snapshot received from an untrusted party.
"""
from base64 import b64decode
from hashlib import sha256
import json
import sys
from importlib.util import find_spec

# Register only the non-teacher data types required by the post-cut codec.
import kernel221
from mind226 import Individual226
from induce226 import Clause226, Induction226
from recovery226 import Duration226
from rights226 import Rights226
from network222 import ChangeMemory, Structure222, Network222
from expiry225 import Quarantine225
from value224 import Prospective224
from value225 import Return225
from state215 import _ALLOWED, encode_state, decode_state, dump
from prev212 import receipt212


def continuation():
    names = ("rival222", "rival225", "rival226", "calendar226", "school226", "bench226",
             "example226", "fixture226", "kernel222", "kernel226")
    if (not sys.flags.isolated or not sys.flags.no_site or any(find_spec(n) for n in names)
            or "Teacher222" in _ALLOWED):
        raise RuntimeError("the demonstration module or study script is accessible")
    for cls in (Individual226, Clause226, Induction226, Duration226, Rights226,
                ChangeMemory, Structure222, Network222, Quarantine225, Prospective224, Return225):
        _ALLOWED[cls.__name__] = cls
    n, raw = json.loads(input())
    payload = b64decode(raw, validate=True)
    a = decode_state(payload)
    g = a.network222
    if (type(a) != Individual226 or a.teacher222 is not None or a.t != 1024 or a.pending
            or not g.program.sealed or not g.program.chosen or g.sources or g.imitation
            or g.examples or g.program.book or g.program.search or encode_state(a) != payload):
        raise ValueError("unsealed snapshot")
    print(dump(dict(absent=names, start=sha256(payload).hexdigest())), flush=True)
    for t in range(n):
        cmd = a.decide(a.live, a.gaps)
        print(dump([cmd, a.last["tokens"], a._report226]), flush=True)
        receipt = receipt212(json.loads(input()))
        if cmd != receipt.action or receipt.serial != a.t+1:
            raise RuntimeError("action or time drift")
        a.receive(receipt)
    if any(x in sys.modules for x in names) or a.teacher222 is not None:
        raise ValueError("demonstrator reappeared")
    print(dump(dict(end=sha256(encode_state(a)).hexdigest(), summary=a.report226())), flush=True)


if __name__ == "__main__":
    continuation()
