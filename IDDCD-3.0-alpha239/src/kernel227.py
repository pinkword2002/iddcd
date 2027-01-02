"""Replay and crash-safe journal support for the receipt-only 227 model."""
from functools import lru_cache
from pathlib import Path

from external215 import Live215
from kernel215 import _json
from kernel226 import Kernel226,study_id as previous
from mind227 import Individual227, MODES
from lease227 import AnchorMemory, Induction227
from evidence227 import Evidence227
from gain227 import Value227
from hazard226 import Empirical, Spell
from rival226 import Anchor226
from state215 import _ALLOWED, digest, dump

EDITION = "227.1"
FILES = ("mind227.py","lease227.py","evidence227.py","gain227.py","kernel227.py",
         "hazard226.py","rival226.py","rival225.py")

for cls in (Individual227, AnchorMemory, Induction227, Evidence227, Value227,
            Empirical, Spell, Anchor226):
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


class Kernel227(Kernel226):
    def __init__(self,path,*,mode="adaptive227",**kw):
        super().__init__(path,mode=mode,**kw)

    def _source(self,seed,scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual227(**kw)
        return Kernel226._make_agent(**kw)

    def _plan(self,n,context=None,lookup=None):
        event = super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual227):
            event["permission227"] = _json(self.agent._report227)
        return event

    def status(self):
        r = super().status()
        r.update(version="227",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual227):
            r.update(mode=self.agent.mode227,progress227=_json(self.agent.report227()))
        return r


class Live227(Live215,Kernel227):
    """A real adapter accepts only public inputs. Default remains shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))
