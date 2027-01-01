"""Alpha 224 journal. Store unsettled, short and delayed authority separately."""
from functools import lru_cache
from pathlib import Path
from external215 import Live215
from kernel215 import _json
from kernel223 import Kernel223, study_id as previous
from mind223 import Individual223
from mind224 import Individual224, MODES
from rights224 import Rights224
from value224 import Prospective224
from state215 import _ALLOWED, digest, dump

EDITION = "224.1"
FILES = ("mind224.py","rights224.py","value224.py","routes224.py","kernel224.py")

for cls in (Individual224,Rights224,Prospective224):
    if _ALLOWED.setdefault(cls.__name__,cls) is not cls:
        raise RuntimeError("snapshot version collision")


@lru_cache(maxsize=1)
def study_id():
    def read(name):
        if hasattr(__loader__, "archive"):
            return __loader__.get_data(name)
        return Path(__file__).with_name(name).read_bytes()
    return digest(dump([EDITION,previous(),[(name,digest(read(name))) for name in FILES]]))


def stamp(pair):
    w,s = pair
    return w,dict(s,edition=EDITION,predecessor=previous(),study=study_id())


class Kernel224(Kernel223):
    def __init__(self,path,*,mode="adaptive224",**kw):
        super().__init__(path,mode=mode,**kw)

    def _source(self,seed,scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual224(**kw)
        return Kernel223._make_agent(**kw)

    def _plan(self,n,context=None,lookup=None):
        event = super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual224):
            g = self.agent.network222
            event["credit224"] = dict(
                possible=list(g.block["match"]) if g.block else [],
                waiting=[d["start"] for d in g.delayed])
        return event

    def status(self):
        r = super().status()
        r.update(version="224",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual223):
            r.update(base_mode=r["mode"],mode=self.agent.mode223)
        if isinstance(self.agent,Individual224):
            r.update(mode=self.agent.mode224,progress224=_json(self.agent.report224()))
        return r


class Live224(Live215,Kernel224):
    """External observation and receipt interface. Default policy remains shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))
