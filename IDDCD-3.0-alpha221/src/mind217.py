"""IDDCD 217. Extent inference, real cross-checks and learning from need relief."""
from copy import deepcopy

from benefit217 import Benefit217, LIMIT as CROSS_LIMIT
from mind216 import Individual216, C, LIMIT
from regulator216 import clip
from scope217 import Scope217

MODES = ("adaptive217","prior217","passive217","mute217","blind217","defer217","coin217",
         "stubborn217","local217","global217","both_off217")


class Individual217(Individual216):
    """World labels and alternative outcomes have no place in this interface."""

    def __init__(self,seed=714,mode="adaptive217",*,stream=None,**kwargs):
        if mode not in MODES:
            raise ValueError("unknown 217 controller")
        super().__init__(seed,"adaptive",**kwargs)
        self.arm=mode
        self._start217(seed if stream is None else stream)

    def _start217(self,seed):
        self.scope217=Scope217()
        self.benefit=Benefit217(seed)
        self._view={}
        self._forced217=None
        self._commit217=None
        self._recent217=None
        self._run217={}
        self._sticky=None
        self.checked217=self.cancelled217=self.relieved217=0
        self._history217=(0.,0.,0)
        self.walk217=self.deferred217=0
        self._judgment217=None

    def enter(self):
        old=self.benefit
        super().enter()
        self._start217(0)
        self.benefit.cross_ticks=old.cross_ticks
        self.benefit.coins=old.coins

    def freeze(self):
        super().freeze()
        self.benefit.cancel()
        self._cancel()
        self._recent217=None

    @property
    def trace217(self):
        return deepcopy(self._view)

    def decide(self,o,d,*,context=None,lookup=None,intervention=None,force217=None):
        if intervention is not None:
            raise ValueError("use the matched pre-action choice intervention for 217")
        if force217 is not None:
            if type(force217) is not bool or self.pending is not None or self.locked:
                raise ValueError("intervention must be at a fresh assignment")
        # An explicitly forced fork is for evaluation only. Roll back the
        # isolated copy even if the requested assignment proves ineligible.
        backup=deepcopy(vars(self),{id(self.port.bank):self.port.bank}) if force217 is not None else None
        self._forced217=force217
        try:
            return super().decide(o,d,context=context,lookup=lookup)
        except Exception:
            if backup is not None:
                self.__dict__=backup
            raise
        finally:
            self._forced217=None

    def _label(self,report):
        if self.arm=="blind217":
            return "unknown"
        if self.arm=="local217":
            return "local"
        if self.arm=="global217":
            return "global"
        if self.arm=="stubborn217" and self._sticky is not None:
            return self._sticky
        return report["label"]

    def _cancel(self):
        if self._commit217 is not None:
            self.cancelled217+=1
            self._commit217=None

    def _navigate(self,o,d):
        self.benefit.prune(self.t+1)
        report=self.scope217.report(self.t,o.site)
        label=self._label(report)
        self._view=dict(scope=report,used=label,offer=None,reason="ordinary",started=False,
                        active=None,origin=None,target=None,depart=False,
                        reservice=self.retry_estimate())
        c=self._commit217
        if c is not None:
            if self.t-c["start"]>=6 or self.locked:
                self._cancel()
            else:
                self._view.update(active=c["start"],origin=c["origin"],target=c["target"],
                                  reason="following")
        act,reason=super()._navigate(o,d)
        if self._forced217 is not None and self._view["offer"] is None:
            raise ValueError("no eligible 217 assignment at this tick")
        if self._commit217 and act in (1,2,3):
            self._view["depart"]=True
            self.walk217+=1
        return act,reason

    def _assign(self,d,ctx,p0):
        if self._view["offer"] is not None:
            raise RuntimeError("wrongly overlapping decisions")
        v=self.benefit.assign(self.t+1,ctx,sum(d)/5.,p0,mode=self.arm,
                              intervention=self._forced217)
        self._view["offer"]=v
        return v["chosen"]

    def _redirect217(self,o,d,paths,ranked,local):
        if self.locked:
            return None
        c=self._commit217
        if c is not None:
            # Recheck reachability against today's single compiled graph.
            remaining=c["moves"]-1
            j=next((j for j,r in enumerate(ranked) if r[1]==c["target"]),None)
            if j is not None and len(paths[c["target"]])<=remaining:
                c["moves"]=len(paths[c["target"]])
                return j
            self._cancel()
            self._view["reason"]="lost-route"
        if (self._recent217!=(self.t,o.site) or not o.ready or
            self.arm in ("passive217","both_off217") or
            len(self.benefit.cross_ticks)>=CROSS_LIMIT):
            return None
        bids=[]
        for i,(value,site,projection,risk) in enumerate(ranked):
            if site is None or site==o.site or len(paths[site])>2:
                continue
            # Seek a useful, nearby service. Avoid repeating the same witness.
            fresh=not any(station==site and self.t-t<10 for t,station,_ in self.scope217.events)
            bids.append((value*(1. if len(paths[site])==1 else .88)+.04*fresh,i))
        if not bids:
            return None
        _,index=max(bids)
        target=ranked[index][1]
        label=self._view["used"]
        repeats=self._run217.get(o.site,(1,0))[0]
        urgency=max(d)>=.72
        p0=self._cross_prior(label,repeats)
        flag=self._assign(d,("cross",label,urgency),p0)
        self._view.update(reason="cross" if flag else "passive",origin=o.site,
                          target=target,started=flag)
        if not flag:
            return None
        # This is a commitment to leave, not a receipt at the target.
        self.hold[o.site]=max(self.hold.get(o.site,0),self.t+self._pause(label,repeats))
        if self.arm=="defer217":
            self.deferred217+=1
            # Same pause and coin, but no new target commitment. Ordinary best
            # alternative including the frontier. No extra observation.
            return max((i for i,r in enumerate(ranked) if r[1]!=o.site),
                       key=lambda i:ranked[i][0])
        self._commit217=dict(start=self.t+1,origin=o.site,target=target,moves=len(paths[target]))
        self._view["active"]=self.t+1
        return index

    def _cross_prior(self,label,repeats):
        if label=="global":
            return .15
        return .48 if self.retry_estimate()<.17 else .24

    @staticmethod
    def _pause(label,streak):
        if label=="global":
            return 3
        return min(30,(14 if label=="local" else 9)+5*(streak-1))

    def _memory(self,site,role,prior,base,best_other,sensitivity,d,urgent):
        # The 216 provenance, revocation, prediction and rolling budget checks
        # remain authoritative. Only the authorization of a lookup changes.
        eligible=(self.arm not in ("mute217","both_off217") and
                  self._view["offer"] is None and self._commit217 is None and
                  not self.locked and bool(self.episodes) and role is not None and
                  (role in self.focal or base>=best_other) and len(self.reg.costs)<LIMIT)
        room=sensitivity*C.recall_scale-abs(base-best_other)
        take=False
        if eligible and room>0.:
            lead=base>=best_other
            strategy=self._trace["strategy"]
            advantage,mass=self.reg.reliability((strategy,lead))
            merit=room*clip(.40+8.*advantage+.23/(1.+mass),.04,.90)*(.8+.6*d[role])
            price=C.min_read*(1.+1.5*len(self.reg.costs)/LIMIT)
            p0=.60 if merit>price else .20
            take=self._assign(d,("recall",strategy,lead),p0)
            self._view["reason"]="recall" if take else "skip"
        self._intervention="read" if take else "skip"
        try:
            result=super()._memory(site,role,prior,base,best_other,sensitivity,d,urgent)
        finally:
            self._intervention=None
        if self._trace["read"]!=int(take):
            raise RuntimeError("memory assignment and actual request disagree")
        if self._trace["eligible"]:
            self._trace["gate"]="assigned" if take else ("bounded" if room<=0 else "no-call")
        return result

    def _close217(self,r,failed):
        self._recent217=None
        if r.site in self._run217 and self.t-self._run217[r.site][1]<=16:
            succ,n,at=self._history217
            decay=.93*2**(-(self.t-at)/196.)
            self._history217=(succ*decay+int(not failed),n*decay+1.,self.t)
        if not failed:
            self._run217.pop(r.site,None)
        else:
            self._recent217=(self.t,r.site)
            prior,when=self._run217.get(r.site,(0,self.t))
            count=1 if self.t-when>56 else min(4,prior+1)
            self._run217[r.site]=(count,self.t)
        report=self.scope217.observe(self.t,r.site,failed)
        if report["label"]=="clear":
            self._sticky=None
        elif self._sticky is None and report["label"] in ("local","global"):
            self._sticky=report["label"]
        label=self._label(report)
        self._judgment217=self.scope217.latest.copy()
        if failed:
            self._cooldown(r.site,count,label)
        c=self._commit217
        if c is not None:
            if r.site==c["target"] and r.site!=c["origin"] and self.t-c["start"]<=6:
                self.checked217+=1
                self.relieved217+=int(not failed)
                self._commit217=None
            else:
                self._cancel()

    def retry_estimate(self):
        succ,n,at=self._history217
        fade=2**(-(self.t-at)/196.)
        return (succ*fade+1.2)/(n*fade+6.)

    def _cooldown(self,site,count,label):
        # Only suspend the location actually tested. In a widespread incident
        # an alternate site may offer little advantage. Do not loop forever.
        wait=0 if label=="global" and self.retry_estimate()>=.12 and count<=2 else 12
        if label=="local" and count>1:
            wait=21
        self.hold[site]=self.t+wait

    def receive(self,r):
        closed=self.reg.closed
        super().receive(r)
        # The parent fully accepts a real receipt before any new score changes.
        if self.locked:
            return
        self._judgment217=None
        if self.reg.closed>closed:
            self._close217(r,not any(r.intake))
        self.benefit.receive(self.t,r.gaps)
        if self.benefit.offered!=self.benefit.complete+len(self.benefit.active)+self.benefit.cancelled:
            raise RuntimeError("lost delayed outcome")
        if self._commit217 and self.t>=self._commit217["start"]+6:
            self._cancel()

    def progress217(self):
        b=self.benefit
        return dict(offered=b.offers.copy(),chosen=b.starts.copy(),credited=b.complete,
                    unfinished=len(b.active),cancelled=b.cancelled,verified=self.checked217,
                    successful_checks=self.relieved217,abandoned=self.cancelled217,
                    deferred=self.deferred217,pending_check=self._commit217 is not None,
                    verification_moves=self.walk217,judgments=self.scope217.n,
                    flips=self.scope217.reversals,withdrawals=self.scope217.cleared)

    def explain(self):
        v=super().explain()
        v.update(version="IDDCD 3.0 Alpha 217",decision217=self.trace217,
                 progress217=self.progress217(),revision=deepcopy(self._judgment217),
                 last_effect=deepcopy(self.benefit.last))
        return v
