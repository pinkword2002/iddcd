"""Persist the full graph, demonstration cutoff and the currently pending prediction."""
from functools import lru_cache
from pathlib import Path

from external215 import Live215
from kernel215 import _json
from kernel221 import Kernel221, study_id as previous
from mind222 import Individual222, MODES
from network222 import ChangeMemory, Structure222, Network222
from rival222 import Teacher222
from state215 import _ALLOWED, digest, dump

EDITION = "222.1"
FILES = ("mind222.py","network222.py","rival222.py","kernel222.py")

for cls in (ChangeMemory, Structure222, Network222, Teacher222, Individual222):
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


class Kernel222(Kernel221):
    def __init__(self, path, *, mode="adaptive222", **kw):
        super().__init__(path, mode=mode, **kw)

    def _source(self, seed, scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual222(**kw)
        return Kernel221._make_agent(**kw)

    def _plan(self, n, context=None, lookup=None):
        event = super()._plan(n,context,lookup)
        if isinstance(self.agent, Individual222):
            event["trace222"] = _json(self.agent.trace222)
        return event

    def status(self):
        result = super().status()
        result.update(version="222",edition=EDITION,study=study_id())
        if isinstance(self.agent, Individual222):
            result.update(progress222=_json(self.agent.report222()))
        return result


class Live222(Live215, Kernel222):
    """The public-receipt endpoint remains opt-in. Its default mode is shadow."""
    def _source(self, seed, scene):
        return stamp(Live215._source(self,seed,scene))
