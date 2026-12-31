"""Local 220 journal extension. The shared storage format is unchanged.

Bind the study edition to the verified 219 build and to the new implementations.
Only the two additional concrete classes can occur in a 220 snapshot.
"""
from functools import lru_cache
from pathlib import Path

from external215 import Live215
from journal215 import build_id
from kernel215 import _json
from kernel219 import Kernel219
from mind220 import Individual220, MODES
from recovery220 import Returns220
from state215 import _ALLOWED, digest, dump

for cls in (Individual220,Returns220):
    if _ALLOWED.setdefault(cls.__name__,cls) is not cls:
        raise RuntimeError("conflicting snapshot type")

EDITION = "220.1"
FILES = ("recovery220.py","mind220.py","kernel220.py")

@lru_cache(maxsize=1)
def study_id():
    def read(name):
        if hasattr(__loader__,"archive"):
            return __loader__.get_data(name)
        return Path(__file__).with_name(name).read_bytes()
    return digest(dump([EDITION,build_id(),[(f,digest(read(f))) for f in FILES]]))


def stamp(pair):
    source,config=pair
    return source,dict(config,edition=EDITION,study=study_id())


class Kernel220(Kernel219):
    def __init__(self,path,*,mode="adaptive220",**kwargs):
        super().__init__(path,mode=mode,**kwargs)

    def _source(self,seed,scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**options):
        if options["mode"] in MODES:
            return Individual220(**options)
        return Kernel219._make_agent(**options)

    def _plan(self,n,context=None,lookup=None):
        event=super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual220):
            event["trace220"]=_json(self.agent.trace220)
        return event

    def status(self):
        report=super().status()
        report.update(version="220",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual220):
            report.update(progress220=_json(self.agent.progress220()))
        return report


class Live220(Live215, Kernel220):
    """Only local observations and confirmed receipts. Default policy is shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))
