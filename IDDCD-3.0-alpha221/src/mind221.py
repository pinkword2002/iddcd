"""IDDCD 3.0 Alpha 221. Revocable service predictions under urgency.

One factual book and one controller. A temporary view is visible only to the
bounded planner. In particular, a button hint can never certify a service role.
"""
from copy import deepcopy
from math import exp

from belief221 import Field221,prob,TTL
from benefit217 import LIMIT
from foresight218 import horizon
from mind220 import Individual220
from regulator216 import clip

MODES = ("adaptive221","independent221","fixedscope221","fixedtime221",
         "nolearn221","undamped221","passive221","nocross221","early221",
         "later221","context221","nochange221","noassist221","blank221",
         "blind221","point221")
# Low/high action thresholds, strength of the urgency brake, transfer of
# estimated restoration to previously tested stations, probe opportunity price.
from params221 import PARAMS
def logistic(x):
    return 1./(1.+exp(-clip(x,-24.,24.)))


class Individual221(Individual220):
    def __init__(self,seed=714,mode="adaptive221",*,stream=None,**kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 221 mode")
        super().__init__(seed,"adaptive220",stream=stream,**kw)
        self.arm=mode
        self.params221=PARAMS
        self._reset221()

    def _reset221(self):
        self.field221=Field221()
        self._lens221={}
        self._report221={}
        self.counts221=dict(attentive=0,mask_steps=0,revised=0,unknown=0,
                            damped=0,reranked=0,offers=0,started=0,kept=0,
                            rejected=0)

    def enter(self):
        super().enter()
        self._reset221()

    def freeze(self):
        super().freeze()
        self._lens221={}
        self._report221={}

    def _usable(self):
        ep=self.field221.occasion
        if self.locked or self.arm=="nochange221" or ep is None:
            return False
        if self.arm=='blind221':
            return self.t-ep.begin<TTL
        return self.field221.eligible(self.t,self.arm)

    def _spatial(self,time):
        ep=self.field221.occasion
        if self.arm=="fixedtime221":
            return ep.spread() if time-ep.begin<=12 else (0.,)*4
        w=ep.forecast(time)
        if self.arm=="fixedscope221":
            return (0.,0.,0.,sum(w))
        if self.arm=="point221":
            return (sum(w),0.,0.,0.)
        return w

    def _risk221(self,s,weights,revert):
        ep=self.field221.occasion
        p=prob(weights,ep.members[s])
        # If the most recent observation already showed the alternative,
        # only the possibility of a return to baseline is in question.
        return clip((1.-p)*self.params221[3] if revert else p)

    def planning_view(self):
        """Read-only inference. Values are (actual, possible, P(different), display, revert)."""
        if not self._usable():
            return {}
        ep=self.field221.occasion
        if self.arm=="fixedtime221" and self.t-ep.begin>=12:
            return {}
        lo,hi=self.params221[:2]
        weights=self._spatial(self.t+2)
        lens={}
        for s,j in ep.base.items():
            actual=self.wm.service[s][0]
            revert=actual!=j
            alt=j if revert else ep.alternate(s)
            p=self._risk221(s,weights,revert)
            display=actual if p<lo else alt if p>=hi and self.arm!='blank221' else None
            lens[s]=(actual,alt,p,display,revert)
        return lens

    def _navigate(self,o,d):
        now=self.t+1
        self._report221=dict(start=now,source=None,lens=(),brake=None,probe=None)
        lens=self._lens221=self.planning_view()
        old=self.wm.service
        if lens:
            ep=self.field221.occasion
            self.counts221["attentive"]+=1
            view=old.copy()
            changes=blank=0
            for s,(actual,_,_,display,_) in lens.items():
                if display!=actual:
                    view[s]=(display,*old[s][1:])
                    changes+=1
                    blank+=int(display is None)
            self.counts221["mask_steps"]+=int(changes>0)
            self.counts221["revised"]+=changes
            self.counts221["unknown"]+=blank
            self._report221.update(
                source=dict(first=ep.first,pair=ep.pair,begin=ep.begin,shock=ep.context,
                            receipts=tuple(ep.signals.items()),width=ep.spread(),life=ep.duration(),
                            presence=sum(self._spatial(now)),rho=self.field221.dependence()),
                lens=tuple(lens.items()))
            self.wm.service=view
        try:
            result=super()._navigate(o,d)
        finally:
            self.wm.service=old
        self._report221.update(target=self.destination)
        return result

    def _relief219(self,o,d,paths,frontier,ranked,local,cache,rates,pressure):
        if self.arm=="noassist221":
            prior=self._suppress220
            self._suppress220=True
            try:
                return super()._relief219(o,d,paths,frontier,ranked,local,cache,rates,pressure)
            finally:
                self._suppress220=prior
        super()._relief219(o,d,paths,frontier,ranked,local,cache,rates,pressure)
        if not self._lens221 or not ranked or not self._report220.get("screen"):
            return
        # Attenuate the directed premium only. Keep exploration, pre-existing
        # service cost, ordinary value and all entries in the factual book.
        prior=max(ranked,key=lambda x:x[0])[1]
        weight=self.params221[2] if self.arm!='undamped221' else 0.
        urgency=self._report220["urgent"]
        growth=self._report220["growth"]
        by_time={}
        damped=[]
        for ix,(v,s,projection,risk) in enumerate(ranked):
            evidence=self._lens221.get(s)
            if not evidence:
                continue
            actual,alt,_,j,revert=evidence
            if j is None or not urgency[j]:
                continue
            steps=len(paths[s])
            end=self.t+steps+1
            if end not in by_time:
                by_time[end]=self._spatial(end)
            diff=self._risk221(s,by_time[end],revert)
            error=diff if actual==j else 1.-diff
            if error<1.e-9:
                continue
            m=cache[s]
            relief=min(m.yield_if_hit,d[j]+growth[j]*(1+steps))
            stale=clip((self.t-m.last_hit-18.)/156.)
            q=1.
            if s in self.return220.failed:
                failed=self.return220.failed[s]
                q=self.return220.estimate(s,end,self.last_hit220>failed[0])[0]
            directed=urgency[j]*relief*(1.-.60*stale)*q/(1.+steps)**.88
            cut=weight*error*directed
            damped.append((s,j,error,cut))
            ranked[ix]=(v-cut,s,projection,risk)
        if damped:
            post=max(ranked,key=lambda x:x[0])[1]
            self._report221["brake"]=dict(before=prior,after=post,items=tuple(damped))
            self.counts221["damped"]+=int(weight>0)
            self.counts221["reranked"]+=int(prior!=post)

    def _probe221(self,o,d,paths,ranked):
        """Compare real detours with information on the ordinary route.

        Need pressure and projected opportunity loss are forecasts, not charges.
        A probe must be a different next action and pay normal physical costs.
        """
        ep=self.field221.occasion
        if not self._lens221 or not ranked or ep.asked>=3:
            return None
        now=self.t+1
        if self.arm=='later221' and now-ep.begin<6:
            return None
        best,normal,_,_=max(ranked,key=lambda x:x[0])
        usual=self._map219[0] if normal is None else paths[normal]
        if normal in self._lens221 and normal not in ep.signals:
            # A first-hand sample is already expected on the best route.
            self.counts221["kept"]+=1
            return None
        if self._report220.get("urgent") is None:
            return None
        u=max(self._report220["urgent"][j] for j in ep.pair)
        h=horizon(d,self.goals.forecast())
        proposals=[]
        for i,(v,s,_,_) in enumerate(ranked):
            if s not in self._lens221 or s in ep.signals or s==o.site:
                continue
            route=paths[s]
            if len(route)>2 or (usual and route[0]==usual[0]):
                continue
            weights=self._spatial(now+len(route))
            p=prob(weights,ep.members[s])
            if not .10<p<.90:
                continue
            novelty=1. if self.arm=='independent221' else 1.-self.field221.dependence()*ep.near[s][0]
            margin=max(0.,best-v)/max(.05,abs(best),abs(v))
            useful=4.*p*(1.-p)*novelty*sum(weights)*(.36+.64*min(1.,u))
            # Waiting lets the best plan supply information while avoiding a commitment.
            excess=max(0,len(route)-len(usual))
            cost=margin+.18*excess+.15*len(self.benefit.cross_ticks)/LIMIT
            score=useful-self.params221[4]*cost
            proposals.append((score,-len(route),i,p,useful,cost,novelty))
        if not proposals:
            return None
        score,_,i,p,worth,cost,novelty=max(proposals)
        if self.arm!='early221' and score<-.20:
            self.counts221["rejected"]+=1
            return None
        v,s,_,_=ranked[i]
        route=("frontier" if normal is None else "stay" if not usual else
               "near" if len(usual)==1 else "far")
        z=self.timing218.proposal(start=now,origin=o.site,target=s,deadline=h,
                  ordinary=normal,route=route,distance=len(paths[s]),planned=len(usual),
                  bid=v,best=best,label="role",strategy=self._trace["strategy"],
                  uncertainty=4.*p*(1.-p),used=len(self.benefit.cross_ticks),mode="adaptive218")
        # Reuse realized 12-step credit but separate the target from outage receipts.
        group=("role",h<=3,score>0.)
        mass,total=self.feedback219.cells.get(group,(0.,0.))
        raw=.012*(score-.19)
        residual=clip(total/(mass+36.),-.012,.012)
        gain=raw+residual
        p0=.10+.80*logistic(390.*raw)
        auth=.10+.80*logistic(390.*gain)
        if self.arm=="early221":
            p0=auth=.90
        z.update(p=auth,p0=p0)
        # p_change=1 marks distinct first planned actions in this new class of
        # offers. It is not the trained 219 2:12 prediction or a new sample for it.
        decision=dict(start=now,target=s,p=auth,p0=p0,gain=gain,raw=raw,
            mid=0.,stratum=group,p_change=1.,m1=raw/2,m0=-raw/2,
            count=1,index=0,score=score,information=worth,
            options=(dict(target=s,gain=gain,score=score,information=worth,p_change=1.),))
        offer=self.benefit.assign(now,("cross","role",h<=3),sum(d)/5.,auth,
                   mode="prior217",intervention=self._forced217)
        launch=offer["chosen"]
        self._choice218=self.timing218.open(z,offer)
        self._choice219=dict(decision,chosen=launch,role_check=True)
        self._enroll219(self._choice219)
        self._view.update(offer=offer,reason="inspect-role" if launch else "wait-role",
                          origin=o.site,target=s,started=launch)
        self._report221["probe"]=dict(target=s,ordinary=normal,p=auth,prior=p0,worth=worth,
            cost=cost,score=score,change=p,novelty=novelty,correction=residual,
            chosen=launch,distance=len(paths[s]),age=now-ep.begin)
        ep.asked+=1
        self.counts221['offers']+=1
        self.counts221['started']+=int(launch)
        if launch:
            self._commit217=dict(start=now,origin=o.site,target=s,moves=len(paths[s]))
            self._view["active"]=now
            return i
        return None

    def _redirect217(self,o,d,paths,ranked,local):
        if self.arm=="nocross221":
            return None
        if (self.locked or self._commit217 or self.arm=="passive221" or
            self._recent217==(self.t,o.site) or self.t+1<=self.timing218.until or
            len(self.benefit.cross_ticks)>=LIMIT):
            return super()._redirect217(o,d,paths,ranked,local)
        return self._probe221(o,d,paths,ranked)

    def receive(self,r):
        pending=self.pending
        before=self.wm.service.get(pending[0].site) if pending else None
        super().receive(r)
        if self.locked:
            return
        old=before[0] if before else None
        self.field221.step(self.t,pending[1],r,old,self.wm.service,
                           self._judgment217 is not None and not any(r.intake),self.arm)

    @property
    def trace221(self):
        return deepcopy(self._report221)

    def progress221(self):
        return dict(**self.field221.summary(),**self.counts221)

    def explain(self):
        report=super().explain()
        report.update(version="IDDCD 3.0 Alpha 221",decision221=self.trace221,
                      progress221=self.progress221())
        return report

