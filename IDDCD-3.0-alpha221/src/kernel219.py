"""Persist pre-action behavior forecasts and delayed chosen-branch feedback."""
from external215 import Live215
from kernel215 import _json
from kernel218 import Kernel218
from mind219 import Individual219,MODES


class Kernel219(Kernel218):
    def __init__(self,path,*,mode="adaptive219",**kwargs):
        super().__init__(path,mode=mode,**kwargs)

    @staticmethod
    def _make_agent(**options):
        if options["mode"] in MODES:
            return Individual219(**options)
        return Kernel218._make_agent(**options)

    def _plan(self,n,context=None,lookup=None):
        event=super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual219):
            event["trace219"]=_json(self.agent.trace219)
        return event

    def status(self):
        result=super().status()
        result["version"]="219"
        if isinstance(self.agent,Individual219):
            result["progress219"]=_json(self.agent.progress219())
        return result


class Live219(Live215,Kernel219):
    """The original live protocol keeps shadow as its default."""
