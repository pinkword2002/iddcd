"""Durable single-subject kernel for versioned records and long feedback."""
from functools import lru_cache
from pathlib import Path

from external215 import Live215
from kernel215 import _json
from kernel224 import Kernel224,study_id as previous
from mind225 import Individual225,MODES
from rights225 import Rights225
from value225 import Return225
from expiry225 import Quarantine225
from state215 import _ALLOWED,digest,dump

EDITION = "225.1"
FILES = ("mind225.py","gate225.py","expiry225.py","rights225.py","joint225.py",
         "value225.py","kernel225.py")

for cls in (Individual225,Rights225,Return225,Quarantine225):
    if _ALLOWED.setdefault(cls.__name__,cls) is not cls:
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


class Kernel225(Kernel224):
    def __init__(self,path,*,mode="adaptive225",**kw):
        super().__init__(path,mode=mode,**kw)

    def _source(self,seed,scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual225(**kw)
        return Kernel224._make_agent(**kw)

    def _plan(self,n,context=None,lookup=None):
        event = super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual225):
            a = self.agent
            event["credit225"] = _json(dict(plan=a._report225,
                pending=[q["start"] for q in a.network222.trail.wait],
                watch=tuple(a.versions.watch.items())))
        return event

    def status(self):
        r = super().status()
        r.update(version="225",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual225):
            r.update(mode=self.agent.mode225,progress225=_json(self.agent.report225()))
        return r


class Live225(Live215,Kernel225):
    """Public packets only. The external default is still shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))
