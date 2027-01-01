"""Durable identity, costs, assignments and delayed feedback for one running subject."""
from external215 import Live215
from kernel215 import _json
from kernel216 import Kernel216
from mind217 import Individual217, MODES
from scenes217 import World217


class Kernel217(Kernel216):
    def __init__(self, path, *, mode="adaptive217", **kwargs):
        super().__init__(path,mode=mode,**kwargs)

    def _source(self,seed,scene):
        return World217(seed,scene), dict(seed=seed,scene=scene)

    @staticmethod
    def _make_agent(**options):
        if options["mode"] in MODES:
            return Individual217(**options)
        return Kernel216._make_agent(**options)

    def _plan(self,n,context=None,lookup=None):
        event=super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual217):
            event["trace217"]=_json(self.agent.trace217)
        return event

    def status(self):
        report=super().status()
        report["version"]="217"
        if isinstance(self.agent,Individual217):
            report.update(progress217=self.agent.progress217(),
                          revision217=_json(self.agent._judgment217),
                          last_effect217=_json(self.agent.benefit.last))
        return report


class Live217(Live215,Kernel217):
    """No simulated outcome is allowed in the external receipt protocol."""
