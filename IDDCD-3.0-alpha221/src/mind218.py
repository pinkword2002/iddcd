"""Alpha 218. Decide whether earlier evidence justifies a real detour."""
from copy import deepcopy

from benefit217 import LIMIT
from foresight218 import Timing218, horizon
from mind216 import Individual216
from mind217 import Individual217

MODES = ("adaptive218","passive218","no_forecast218","no_cost218","no_learning218",
         "fixed218","mute218","eager218","rare218")


class Individual218(Individual217):
    """Reuses the bounded public planner, one action and one receipt per tick."""
    def __init__(self, seed=714, mode="adaptive218", *, stream=None, **kwargs):
        if mode not in MODES:
            raise ValueError("unknown Alpha 218 mode")
        super().__init__(seed,"adaptive217",stream=stream,**kwargs)
        self.arm = mode
        self._reset218()

    def _reset218(self):
        self.timing218 = Timing218()
        self._choice218 = None

    def enter(self):
        # A context switch is not a reset of time or rolling expenditure.
        until = self.timing218.until
        super().enter()
        self._reset218()
        self.timing218.until = until

    def freeze(self):
        super().freeze()
        self.timing218.cancel()
        self._choice218 = None

    @property
    def trace218(self):
        return deepcopy(dict(timing=self._choice218,last=self.timing218.last,
                             arrival=self.timing218.arrival))

    def progress218(self):
        return self.timing218.report()

    def _navigate(self,o,d):
        self._choice218 = None
        return super()._navigate(o,d)

    def _memory(self,*args):
        if self.arm!="mute218":
            return super()._memory(*args)
        self._intervention="skip"
        try:
            result=Individual216._memory(self,*args)
        finally:
            self._intervention=None
        self._trace["gate"]="disabled"
        return result

    def _redirect217(self,o,d,paths,ranked,local):
        if self.locked or self.arm=="passive218":
            return None
        if self._commit217:
            # A commitment is followed only on the same currently compiled map.
            # Completion, abandonment, expiry and cost accounting remain in 217.
            if self._recent217==(self.t,o.site):
                raise RuntimeError("a settled double miss should have closed the commitment")
            return super()._redirect217(o,d,paths,ranked,local)
        start = self.t+1
        if (start<=self.timing218.until or self._recent217!=(self.t,o.site) or
            not o.ready or len(self.benefit.cross_ticks)>=LIMIT):
            return None
        bids = []
        for i,(value,site,_,_) in enumerate(ranked):
            if site is None or site==o.site or len(paths[site])>2:
                continue
            fresh = not any(s==site and self.t-t<10 for t,s,_ in self.scope217.events)
            bids.append((value*(1. if len(paths[site])==1 else .88)+.04*fresh,i))
        if not bids:
            return None
        _,index = max(bids)
        bid,target,_,_ = ranked[index]
        best,ordinary,_,_ = max(ranked,key=lambda x:x[0])
        planned = 1 if ordinary is None else len(paths[ordinary])
        route = ("frontier" if ordinary is None else "stay" if planned==0
                 else "near" if planned==1 else "far")
        v = self._view
        p_global = v["scope"]["p_global"]
        label = v["used"]
        deadline = horizon(d,self.goals.forecast())
        proposal = self.timing218.proposal(start=start,origin=o.site,target=target,
            deadline=deadline,ordinary=ordinary,route=route,distance=len(paths[target]),
            planned=planned,bid=bid,best=best,label=label,strategy=self._trace["strategy"],
            uncertainty=4.*p_global*(1.-p_global),used=len(self.benefit.cross_ticks),
            mode=self.arm)
        # Use the *declared* probability with no extra 217 logit adjustment.
        # p0 in trace218 is the counterfactual probability with residual disabled.
        offer = self.benefit.assign(start,("cross",label,deadline<=3),sum(d)/5.,
                                    proposal["p"],mode="prior217",intervention=self._forced217)
        self._choice218 = self.timing218.open(proposal,offer)
        launch = offer["chosen"]
        v.update(offer=offer,reason="cross" if launch else "passive",origin=o.site,
                 target=target,started=launch)
        if not launch:
            return None
        repeats = self._run217.get(o.site,(1,0))[0]
        self.hold[o.site]=max(self.hold.get(o.site,0),self.t+self._pause(label,repeats))
        self._commit217=dict(start=start,origin=o.site,target=target,moves=len(paths[target]))
        v["active"]=start
        return index

    def receive(self,r):
        pending = self.pending
        super().receive(r)
        if self.locked:
            return
        # Conservative shadow price: credit only intake usable against an already
        # existing gap. No access to the world's true drift or a skipped reward.
        relief = sum(min(x,y) for x,y in zip(pending[1],r.intake,strict=True))/5.
        self.timing218.receive(self.t,r.site,self._judgment217 is not None,
                               any(r.intake),relief,self.benefit.last)

    def explain(self):
        report=super().explain()
        report.update(version="IDDCD 3.0 Alpha 218",decision218=self.trace218,
                      progress218=self.progress218())
        return report
