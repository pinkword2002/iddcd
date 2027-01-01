"""Persist the full graph, demonstration cutoff and the currently pending prediction."""
from functools import lru_cache
from pathlib import Path

from external215 import Live215
from kernel215 import _json
from kernel222 import Kernel222, study_id as previous
from mind223 import Individual223, MODES
from rights223 import Rights223
from state215 import _ALLOWED, digest, dump

EDITION = "223.1"
FILES = ("mind223.py","rights223.py","kernel223.py")

for cls in (Rights223,Individual223):
    if _ALLOWED.setdefault(cls.__name__, cls) is not cls:
        raise RuntimeError("snapshot version collision")


@lru_cache(maxsize=1)
def study_id():
    def read(name):
        if hasattr(__loader__, "archive"):
            return __loader__.get_data(name)
        return Path(__file__).with_name(name).read_bytes()
    return digest(dump([EDITION,previous(),[(name,digest(read(name))) for name in FILES]]))


def stamp(pair):
    world, source = pair
    return world,dict(source,edition=EDITION,predecessor=previous(),study=study_id())


class Kernel223(Kernel222):
    def __init__(self, path, *, mode="adaptive223", **kw):
        super().__init__(path, mode=mode, **kw)

    def _source(self, seed, scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual223(**kw)
        return Kernel222._make_agent(**kw)

    def _plan(self, n, context=None, lookup=None):
        event = super()._plan(n,context,lookup)
        if isinstance(self.agent, Individual223):
            event["trace223"] = _json(self.agent.trace223)
        return event

    def status(self):
        result = super().status()
        result.update(version="223",edition=EDITION,study=study_id())
        if isinstance(self.agent, Individual223):
            result.update(progress223=_json(self.agent.report223()))
        return result


class Live223(Live215, Kernel223):
    """The public-receipt endpoint remains opt-in. Its default mode is shadow."""
    def _source(self, seed, scene):
        return stamp(Live215._source(self,seed,scene))
