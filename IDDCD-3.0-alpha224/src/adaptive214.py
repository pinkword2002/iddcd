"""Exploratory controller after the primary and fixed-delay experiments.

Can only see the support of active models. No world or scene import.
"""
from monitor214 import Observed214


class Adaptive214(Observed214):
    def _new214(self):
        super()._new214()
        self.state_mass=self.split_mass=0.
        self.released=0

    def receive(self,r):
        n=self.backoffs
        old=self.models.n
        super().receive(r)
        if self.models.n>old:
            state=max((x.weight for x in self.models.experts if x.code=="state"),default=0.)
            split=max((x.weight for x in self.models.experts if x.code=="split"),default=0.)
            self.state_mass=.96*self.state_mass+state/(1+state+split)
            self.split_mass=.96*self.split_mass+split/(1+state+split)
        if self.backoffs>n and self.state_mass>self.split_mass+1.:
            # If shared temporal variation dominates location, stop excluding this site.
            self.hold.pop(r.site,None)
            self.released+=1

    def explain(self):
        info=super().explain()
        info["exploratory_wait"]=dict(temporal=self.state_mass,spatial=self.split_mass,
                                      released=self.released)
        return info
