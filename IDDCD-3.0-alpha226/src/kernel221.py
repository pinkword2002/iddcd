"""Maintain the original journal identity chain while separating Alpha 221 accounts."""
from functools import lru_cache
from pathlib import Path

from belief221 import Episode221,Field221
from external215 import Live215
from kernel215 import _json
from kernel220 import Kernel220,study_id as previous
from mind221 import Individual221,MODES
from state215 import _ALLOWED, digest,dump
from world221 import EXPERIMENTS,World221

EDITION="221.1"
FILES=("belief221.py","params221.py","mind221.py","world221.py","kernel221.py")

for cls in (Episode221,Field221,Individual221,World221):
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
    world,source=pair
    return world,dict(source,edition=EDITION,predecessor=previous(),study=study_id())


class Kernel221(Kernel220):
    def __init__(self,path,*,mode="adaptive221",**kw):
        super().__init__(path,mode=mode,**kw)

    def _source(self,seed,scene):
        if scene in EXPERIMENTS:
            return stamp((World221(seed,scene),dict(seed=seed,scene=scene)))
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual221(**kw)
        return Kernel220._make_agent(**kw)

    def _plan(self,n,context=None,lookup=None):
        event=super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual221):
            event["trace221"]=_json(self.agent.trace221)
        return event

    def status(self):
        r=super().status()
        r.update(version="221",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual221):
            r.update(progress221=_json(self.agent.progress221()))
        return r


class Live221(Live215,Kernel221):
    """Only validated public receipts. The CLI and this endpoint default to shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))

