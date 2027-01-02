"""A versioned native controller. Same public transaction log as the 227 predecessor."""
from functools import lru_cache
from pathlib import Path
from external215 import Live215
from kernel215 import _json
from kernel227 import Kernel227,study_id as previous
from mind239 import Individual239, MODES
from forecast229 import Calibration229
from inherit231 import Returns231
from nodes232 import Cells232
from budget233 import Budget233
from social236 import Hearing236
from state215 import _ALLOWED,digest,dump

EDITION="239.1"
FILES=("choice228.py","forecast229.py","guard230.py","inherit231.py","prior231.py",
       "nodes232.py","budget233.py","words234.py","world235.py","social236.py",
       "mind239.py","kernel239.py")

for cls in (Individual239,Calibration229,Returns231,Cells232,Budget233,Hearing236):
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


class Kernel239(Kernel227):
    def __init__(self,path,*,mode="adaptive239",**kw):
        super().__init__(path,mode=mode,**kw)

    def _source(self,seed,scene):
        return stamp(super()._source(seed,scene))

    @staticmethod
    def _make_agent(**kw):
        if kw["mode"] in MODES:
            return Individual239(**kw)
        return Kernel227._make_agent(**kw)

    def issue_with_testimony(self,question,sequence,commitment,claim):
        """Journal a typed B message with this action; no callback on recovery."""
        self._guard()
        if not isinstance(self.agent,Individual239):
            raise ValueError("testimony requires a 239 controller")
        if self.log.done!=self.log.count:
            raise RuntimeError("settle or recover the pending intent first")
        self.agent.accept239(question,sequence,commitment,claim)
        try:
            return self.issue()
        except BaseException:
            self.failed=True
            raise

    def _plan(self,n,context=None,lookup=None):
        a=self.agent
        message=None
        if isinstance(a,Individual239):
            if n<=self.log.count:  # replay of a durable intent
                content=self.log.row(n)[0].get("public239")
                if content is not None:
                    at,source,seq,site,k,stamp,sig,label=content
                    if source!="B" or at!=a.t:
                        raise ValueError("inconsistent public message")
                    a.accept239((tuple(site),stamp,k),seq,sig,label)
            inbox=a.dialogue236.history
            if inbox and inbox[-1][0]==a.t:
                message=inbox[-1]
        event = super()._plan(n,context,lookup)
        if message is not None:
            event["public239"]=_json(message)
        if isinstance(self.agent,Individual239):
            event["permission239"] = _json(self.agent._report239)
        return event

    def status(self):
        r = super().status()
        r.update(version="239",edition=EDITION,study=study_id())
        if isinstance(self.agent,Individual239):
            r.update(mode=self.agent.mode239,progress239=_json(self.agent.report239()))
        return r


class Live239(Live215,Kernel239):
    """A real adapter accepts only public inputs. Default remains shadow."""
    def _source(self,seed,scene):
        return stamp(Live215._source(self,seed,scene))
