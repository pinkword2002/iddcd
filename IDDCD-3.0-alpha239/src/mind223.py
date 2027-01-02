"""Individual223. One actual sequence of decisions and validated outcomes."""
from copy import deepcopy
from mind222 import Individual222
from network222 import HORIZON
from rights223 import A,P,VARIANTS,Rights223,score

MODES=VARIANTS


class Individual223(Individual222):
    def __init__(self,seed=714,mode="adaptive223",*,stream=None,teacher_steps=1024,**kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 223 policy")
        self.mode223=mode
        self.seed223=seed if stream is None else stream
        parent={"sham223":"sham222","reverse223":"reverse222","native223":"native222"}
        super().__init__(seed,parent.get(mode,"adaptive222"),stream=stream,
                         teacher_steps=teacher_steps,**kw)

    def _reset222(self):
        super()._reset222()
        self.network222=Rights223(self.mode223,self.seed223)

    def enter(self):
        old=self.network222
        super().enter()
        self.network222.rng=old.rng
        self.network222.stop_growth=old.stop_growth
        self.network222.now=self.t

    def _available(self):
        if self.pending is not None or self.locked:
            raise RuntimeError("authority changes require a fresh boundary")

    def disable_external_development(self):
        self._available()
        self.network222.stop_growth=True

    def disable_external_votes(self):
        self._available()
        net=self.network222
        super().disable_external_votes()
        if net.block is not None:
            net.block=None
            net.meter["canceled"]+=1

    def ceiling223(self,uid,rights):
        self._available()
        self.network222.restrict(uid,rights)

    def freeze(self):
        super().freeze()
        net=self.network222
        if net.block is not None:
            net.block=None
            net.meter["canceled"]+=1
        net.trace={}
        net.rights={}
        net.opened=None
        net.last_settlement=None

    def _navigate(self,o,d):
        if not self.locked:
            network=self.network222
            lens={}
            if (self.t>=self.teacher_steps and network.block is None and network.memory.recent
                    and self.t-network.memory.recent[-1][0]<HORIZON):
                lens=self.planning_view()
            network.prepare(self.t,self.wm.service,lens,d,self.teacher_steps)
        return super()._navigate(o,d)

    def receive(self,r):
        super().receive(r)
        if not self.locked:
            self.network222.settle(self.t,r.gaps)

    @property
    def trace223(self):
        """Permission bits on the last decision, before the receipt."""
        return deepcopy(self.network222.trace)

    def report223(self):
        return self.network222.summary()

    def selective223(self):
        """A second, narrower data-only export. Authorization is never exported."""
        self._available()
        if self.teacher222 is not None:
            raise RuntimeError("detach before selective export")
        net=self.network222
        packet=net.packet()
        keep=[]
        candidates=[p for p in net.nodes.values() if p.source and p.live]
        for entry,p in zip(packet["rules"],candidates,strict=True):
            q=net.profile[p.uid]
            if (q["cap"]&(A|P)!=(A|P) or q["sleep"]>self.t or q["examples"]<2 or
                    q["net"]<=0 or score(net.scores,("id",p.uid),6.)<-.025
                    or (p.regions and not all(r.live for r in p.regions))):
                continue
            keep.append(entry)
        packet["rules"]=keep
        return packet

    def explain(self):
        x=super().explain()
        x.update(version="IDDCD 3.0 Alpha 223",policy223=self.mode223,
                 permissions223=self.trace223,progress223=self.report223(),
                 structures223=self.network222.rights_graph(),
                 settled223=deepcopy(self.network222.last_settlement))
        return x
