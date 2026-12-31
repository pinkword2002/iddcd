"""Use the same transactional boundaries for memory, switching and live replies."""
from external215 import Live215
from kernel215 import Kernel215, _json
from mind215 import Individual215
from mind216 import Individual216, MODES


class Kernel216(Kernel215):
    """Simulation defaults to the research candidate. CLI default is independent."""
    def __init__(self,path,*,mode="adaptive",**kwargs):
        super().__init__(path,mode=mode,**kwargs)

    @staticmethod
    def _make_agent(**options):
        cls=Individual216 if options["mode"] in MODES else Individual215
        return cls(**options)

    def _plan(self,n,context=None,lookup=None):
        plan=super()._plan(n,context,lookup)
        if isinstance(self.agent,Individual216):
            plan["trace216"]=_json(self.agent.trace216)
        return plan

    def status(self):
        result=super().status()
        result["version"]="216"
        result["searches"]=self.agent.queries215
        if isinstance(self.agent,Individual216):
            a=self.agent
            x=a.reg
            result.update(policy=a._policy(),switches=x.switches,by_strategy=x.by_strategy.copy(),
                          blocks=x.blocks,reversals=x.crossings,graded=x.score_count,
                          closed_opportunities=x.closed,detailed_forecasts=x.evaluations,port_calls=a.calls)
        return result


class Live216(Live215,Kernel216):
    """Same receipt protocol. Live215 explicitly supplies its shadow default."""
