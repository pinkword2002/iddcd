"""Evaluator only. A controller never receives this object or the fault calendar."""
from random import Random
from prev212 import SITES212
from scenes214 import Habitat214

SCENES=("clean","switch","burst","outage","patch")


class World217(Habitat214):
    """Original scenes unchanged. Two additional exogenous unavailability tests."""
    def __init__(self,seed,scene):
        if scene not in SCENES:
            raise ValueError("unknown 217 scenario")
        super().__init__(seed,scene if scene in SCENES[:3] else "clean")
        self.schedule=scene
        self.regime=scene
        self.stop=0
        self._phase_rng=Random(("independent216/" if scene=="outage" else "patch217/")+str(seed))
        self._phases=[]
        self.affected=()
        self._refresh217()

    def _refresh217(self):
        if self.schedule not in ("outage","patch") or self.t<self.stop:
            return
        r=self._phase_rng
        if not self._phases:
            if self.schedule=="outage":
                local=tuple(r.sample(SITES212,10))
                stages=(("open",95,134,()),("local",46,95,local),
                        ("all",12,31,SITES212),("recovery",96,132,()))
            else:
                # No fixed relation between the new affected subset and attributes.
                one=tuple(r.sample(SITES212,r.randint(4,14)))
                two=tuple(r.sample(SITES212,r.randint(3,12)))
                stages=[("local",21,111,one),("all",5,42,SITES212),
                        ("local",12,68,two),("open",23,94,())]
                r.shuffle(stages)
            self._phases=[(name,r.randint(lo,hi),group) for name,lo,hi,group in stages]
        name,duration,sites=self._phases.pop(0)
        self.regime=name
        self.stop=self.t+duration
        self.affected=sites

    def _observe(self,meter=None):
        if self.schedule in SCENES[:3]:
            return super()._observe(meter)
        # Use the original clean emission process, without a synthetic fault cue.
        saved=self.schedule
        self.schedule="clean"
        try:
            return super()._observe(meter)
        finally:
            self.schedule=saved

    def step(self,action,tokens=0):
        if self.schedule in ("patch","outage"):
            self._fault=self.site in self.affected
        receipt=super().step(action,tokens)
        self._refresh217()
        return receipt
