"""Non-executable data codec for bounded snapshots of the 214 through 219 object graph.

No dynamic imports, executable deserializers, or external objects are permitted.
The original replay bank is immutable program data and referenced by name.
"""
from __future__ import annotations

from collections import deque, OrderedDict
from hashlib import sha256
import json
from random import Random
import zlib

from mind219 import Feedback219, Individual219
from foresight218 import Timing218
from mind218 import Individual218
from benefit217 import Benefit217
from scope217 import Scope217
from mind217 import Individual217
from scenes217 import World217
from mind215 import Individual215
from mind216 import Individual216
from regulator216 import Adapt216
from models214 import Competition214, _Expert214
from monitor214 import Residual214
from prev212 import (Percept212, REPLAY212, Scope186, SkillNet, Goals190, Growth187,
                     Drives179, Focus196, Means188, _Recipe191)
from scenes214 import Habitat214
from trust214 import Trust214, _Context214
from world213 import World213, EvidencePort213

_ALLOWED = {c.__name__:c for c in
            (Individual219, Feedback219, Individual218, Timing218, Individual217, Benefit217, Scope217, World217,
             Individual215, Individual216, Adapt216, Competition214, _Expert214, Residual214, Percept212,
             Scope186, SkillNet, Goals190, Growth187, Drives179, Focus196, Means188,
             _Recipe191, Habitat214, Trust214, _Context214, World213, EvidencePort213)}
_BASIC = type(None), bool, int, float, str


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      sort_keys=True, separators=(",",":"))


def digest(value):
    return sha256(value if isinstance(value,bytes) else value.encode()).hexdigest()


def encode_state(root):
    seen = {}
    def pack(obj):
        t = type(obj)
        if t in _BASIC:
            return obj
        if obj is REPLAY212:
            return ["bank"]
        if t is tuple:
            return ["tuple", [pack(i) for i in obj]]
        if id(obj) in seen:
            return ["ref",seen[id(obj)]]
        idx = len(seen)
        seen[id(obj)] = idx
        if t is Random:
            return ["rng", idx, pack(obj.getstate())]
        if t in (dict,OrderedDict):
            return [t.__name__,idx,[[pack(k),pack(v)] for k,v in obj.items()]]
        if t in (set, list, deque):
            items = sorted(obj) if t is set else obj
            return [t.__name__, idx, [pack(i) for i in items],getattr(obj,"maxlen",None)]
        if t is not _ALLOWED.get(t.__name__):
            raise TypeError("unsupported snapshot type: "+str(t))
        fields = t.__slots__ if hasattr(t,"__slots__") else vars(obj)
        return [t.__name__, idx, [[k,pack(getattr(obj,k))] for k in fields]]
    return zlib.compress(dump(pack(root)).encode(), level=2)


def decode_state(raw):
    memo = {}
    def unpack(x):
        if type(x) in _BASIC:
            return x
        kind = x[0]
        if kind == "bank":
            return REPLAY212
        if kind == "tuple":
            return tuple(map(unpack, x[1]))
        if kind == "ref":
            return memo[x[1]]
        idx, data = x[1:3]
        if idx != len(memo):
            raise ValueError("malformed snapshot reference")
        if kind == "rng":
            memo[idx] = value = Random(0)
            value.setstate(unpack(data))
        elif kind in ("dict","OrderedDict"):
            memo[idx] = value = {} if kind == "dict" else OrderedDict()
            for key, val in data:
                k = unpack(key)
                value[k] = unpack(val)
        elif kind in ("list","set","deque"):
            memo[idx] = value = deque(maxlen=x[3]) if kind=="deque" else set() if kind=="set" else []
            for item in data:
                (value.add if kind=="set" else value.append)(unpack(item))
        else:
            cls = _ALLOWED[kind]
            memo[idx] = value = object.__new__(cls)
            for k,v in data:
                if type(k) is not str or k.startswith("__") or not k.isidentifier():
                    raise ValueError("invalid snapshot field")
                object.__setattr__(value,k,unpack(v))
        return value
    decoder = zlib.decompressobj()
    payload = decoder.decompress(raw, 8*1024*1024)
    if not decoder.eof or decoder.unused_data:
        raise ValueError("invalid or oversized snapshot")
    return unpack(json.loads(payload))
