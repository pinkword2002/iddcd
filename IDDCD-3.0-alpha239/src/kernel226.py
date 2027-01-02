"""Durable single-subject kernel for interval evidence and licensed temporal programs."""
from functools import lru_cache
from pathlib import Path

from external215 import Live215
from kernel215 import _json
from kernel225 import Kernel225,study_id as previous
from mind226 import Individual226,MODES
from rights226 import Rights226
from recovery226 import Duration226
from induce226 import Clause226, Induction226
from state215 import _ALLOWED, digest, dump

EDITION = "226.1"
FILES = ("mind226.py", "induce226.py", "recovery226.py", "rights226.py", "kernel226.py")

for cls in (Individual226, Rights226, Induction226, Clause226, Duration226):
    if _ALLOWED.setdefault(cls.__name__, cls) is not cls:
        raise RuntimeError("snapshot version collision")


@lru_cache(maxsize=1)
def study_id():
    def read(name):
        if hasattr(__loader__,"archive"):
            return __loader__.get_data(name)
        return Path(__file__).with_name(name).read_bytes()
    return digest(dump([EDITION,previous(),[(name,digest(read(name))) for name in FILES]]))


def stamp(pair):
    world,source = pair
    return world,dict(source,edition=EDITION,predecessor=previous(),study=study_id())


class Kernel226(Kernel225):
    def __init__(self,path,*,mode="adaptive226",**kw):
        super().__init__(path,mode=mode,**kw)

    def _source(self,seed,scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual226(**kw)
        return Kernel225._make_agent(**kw)

    def _plan(self,n,context=None,lookup=None):
        event = super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual226):
            a = self.agent
            event["isolation226"] = _json(dict(plan=a._report226,
                hypotheses=a.network222.program.report()["expr"],
                active=tuple(a.network222.duration.open.items())))
        return event

    def status(self):
        r = super().status()
        r.update(version="226",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual226):
            r.update(mode=self.agent.mode226,progress226=_json(self.agent.report226()))
        return r


class Live226(Live215,Kernel226):
    """Public packets only. The external default is still shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))
