"""Ground truth is private to the evaluator. None of its parameters reach a controller."""
from dataclasses import replace
from random import Random
from prev212 import Habitat212, message212


class Habitat214(Habitat212):
    def __init__(self,seed,scene):
        if scene not in ("clean","switch","burst"):
            raise ValueError("unknown evaluation")
        self.schedule=scene
        self._noise=Random("alpha214/exogenous/"+str(seed))
        self._fault=False
        self._axis=self._noise.randrange(2)
        self._value=self._noise.randrange(2)
        self._state=0
        super().__init__(seed,"stress")

    def _observe(self,meter=None):
        o=super()._observe(meter)
        if self.schedule=="clean":
            return o
        # Fixed consumption per tick, independent of what the agent reads/does.
        z,u,v,b=[self._noise.random() for _ in range(4)]
        if self.schedule=="switch":
            # Predictive feature changes. It is not by itself evidence of a causal effect.
            period=self.t//281
            axis=(self._axis+period)%2
            vulnerable=o.site[axis]==(self._value^(period>0))
            hazard=.76 if vulnerable else .035
        else:
            # Unobserved common degradation, with a finite persistence time.
            if z<(.053 if self._state else .025):
                self._state=1-self._state
            hazard=.76 if self._state else .035
        self._fault=u<hazard
        if o.present or (o.trace and v<.50):
            rate=.91 if bool(o.present) != bool((self.t//197)%2) else .16
            key=self.law[o.site][1] ^ int(b>=rate)
            o=replace(o,text=message212(key,1),roots=o.roots[:2]+("B",))
        self.public=o
        return o

    def step(self,a,tokens=0):
        # Failure prevents delivery even when the displayed ready light was on.
        # Preserve the original fees, external clock, observation stream and next state.
        if self._fault and a in (4,5):
            self.public=replace(self.public,ready=False)
        return super().step(a,tokens)
