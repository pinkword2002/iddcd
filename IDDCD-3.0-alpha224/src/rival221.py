"""Independent equal-budget competitor. Selected on development only."""
from rival_rules221 import PairRule221

SELECTED = "hide24"


class Rival221(PairRule221):
    """Compare under the label rival221; preserve the base scheduler's own mode."""
    def __init__(self,seed=714,*,stream=None,**kwargs):
        super().__init__(SELECTED,seed,stream=stream,**kwargs)

    def explain(self):
        description=super().explain()
        active=(self.pair is not None and self.t<self.pair[2]+self.span and not self.locked)
        description.update(version="IDDCD 3.0 Alpha 221 independent competitor",
                           rival221=dict(rule=SELECTED,active=self.pair if active else None,
                                         remaining=self.pair[2]+self.span-self.t if active else 0))
        return description
