"""IDDCD 3.0 Alpha 220. Protect urgent needs and recheck stale action memories.

The subject receives only its own five gaps, public percepts and validated receipts.
All modes share the same bounded candidate graph, gate, ledger and intervention costs.
"""
from copy import deepcopy
from mind219 import Individual219
from recovery220 import Returns220
from regulator216 import clip

MODES = ("adaptive220","unprotected220","oldreturn220","oldmap220","oldboth220",
         "repair220","rescue220","bothonly220","static220","noage220","passive220",
         "nolearn220","replay220","noguide220","noforecast220")
# local commitment, priority, missing-role search, persistence, local cost,
# neighbourhood credit and pauses after common / first / repeated failures
DEFAULT = (1.5, 1., .35, .50, .50, .8, 4, 10, 16)
SEVERE = .75


def urgency(gaps, rates, streak, carry):
    # No future observation. The five projections are made on one fixed horizon.
    return tuple(clip((d+7.*r-.48)/.27)*(1.+carry*min(1.,run/20.))
                 for d,r,run in zip(gaps,rates,streak,strict=True))


class Individual220(Individual219):
    def __init__(self,seed=714,mode="adaptive220",*,stream=None,**kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 220 mode")
        super().__init__(seed,"adaptive219",stream=stream,**kw)
        self.arm=mode
        self.params220=DEFAULT
        self._reset220()

    def _reset220(self):
        self.return220=Returns220()
        self.age220=(0,)*5
        self.cost220=(0.,)*5
        self.last_hit220=-1
        self._suppress220=False
        self._report220={}
        self.screens220=self.reorders220=0
        self.near220={}

    def enter(self):
        super().enter()
        self._reset220()

    def freeze(self):
        super().freeze()
        self.return220.latest=None
        self._report220={}

    def decide(self,o,d,*,context=None,lookup=None,intervention=None,force217=None,
               suppress220=False):
        """One-step evaluator ablation only. Feedback and future protection are untouched."""
        if type(suppress220) is not bool or (suppress220 and
                (self.pending is not None or self.locked or self.arm!="adaptive220")):
            raise ValueError("single-step suppression requires a fresh Alpha 220 decision")
        same=self.pending is not None
        self._suppress220=suppress220
        try:
            cmd=super().decide(o,d,context=context,lookup=lookup,intervention=intervention,
                               force217=force217)
        finally:
            self._suppress220=False
        if not same and not self.locked:
            self.return220.prepare(o,self.t,cmd,self.last["kind"]=="trial",self.last_hit220)
        return cmd

    def _navigate(self,o,d):
        peak=max(d)
        self._report220=dict(start=self.t+1,screen=False,changed=False,alias=None,
                             age=self.age220,anchor=tuple(i for i,b in enumerate(d) if b==peak))
        move,kind=super()._navigate(o,d)
        guard=not self.locked and self.arm not in ("oldmap220","oldboth220","replay220","rescue220")
        actual,redo=self.return220.movement(self.net,o.site,move,self.t,guard)
        self._report220.update(alias=redo,command=move,goal=self.destination)
        return actual,kind

    def _recover(self):
        return self.arm not in ("oldreturn220","oldboth220","repair220","replay220")

    def _cooldown(self,site,count,label):
        if not self._recover():
            return super()._cooldown(site,count,label)
        pause=self.params220[6] if label=="global" else self.params220[7+int(count>1)]
        self.hold[site]=self.t+pause

    def _pause(self,label,streak):
        if self._recover():
            return 3
        return super()._pause(label,streak)

    def _redirect217(self,o,d,paths,ranked,local):
        if self.arm=="passive220":
            return None
        return super()._redirect217(o,d,paths,ranked,local)

    def _relief219(self,o,d,paths,frontier,ranked,local,cache,rates,pressure):
        # The 216 engine calls this once after compiling all bids, before any
        # commitment, possible retrieval, comparison or random authorization.
        self._map219=(frontier,cache,rates,pressure)
        if self.locked or not ranked:
            return
        if self.arm in ("replay220","repair220"):
            return super()._relief219(o,d,paths,frontier,ranked,local,cache,rates,pressure)
        local_weight,weight,search,persist,cost,guide=self.params220[:6]
        if self.arm in ("bothonly220","rescue220"):
            local_weight=1.
        protect=not self._suppress220 and self.arm not in ("unprotected220","rescue220","bothonly220")
        learn=self.arm!="nolearn220"
        recover=self._recover()
        if self.arm=="noage220":
            persist=0.
        growth=tuple(r+x for r,x in zip(rates,self.cost220))
        if self.arm=="noforecast220":
            growth=(0.,)*5
        urgent=urgency(d,growth,self.age220,persist)
        if self.arm=="static220":
            urgent=tuple(float(g>=SEVERE) for g in d)
        served={cache[s].role for _,s,_,_ in ranked if s is not None}
        unseen=tuple(j for j,p in enumerate(urgent) if j not in served and p>0.)
        blind=max((urgent[j] for j in unseen),default=0.)
        t=self.t
        if guide and self.arm!="noguide220":
            # Compress only the paths already visited by this planning pass.
            # No second search. A prior neighbourhood is a hint, not a service.
            links={}
            for s,path in paths.items():
                j=cache[s].role
                if path and j is not None:
                    links.setdefault(j,(s,len(path),t,cache[s].last_hit))
            self.near220[o.site]=links
        else:
            guide=0.
        ceiling=max(urgent)
        bids=[]
        for i,(value,site,projected,risk) in enumerate(ranked):
            q=1.
            pred=None
            j=None
            if site is None:
                span=len(frontier)
                premium=search*blind/(1.+span)
            else:
                m=cache[site]
                j=m.role
                span=len(paths[site])
                if site in self.return220.failed:
                    failed=self.return220.failed[site]
                    if recover:
                        q,q0,key=self.return220.estimate(site,t+span+1,self.last_hit220>failed[0],learn)
                        pred=(q0,key)
                    else:
                        q=1.-.90*min(1.,.42+.28*failed[1])*2.**(-(t-failed[0])/38.)
                if not span:
                    value*=local_weight
                value*=q
                # Opportunity cost: avoid expensive stale projects for a smaller
                # immediate need. An unseen function carries no asserted benefit.
                stale=clip((t-m.last_hit-18.)/156.) if j is not None else 1.
                premium=0.
                if j is not None:
                    relief=min(m.yield_if_hit,d[j]+growth[j]*(span+1))
                    premium=weight*urgent[j]*relief*(1.-.60*stale)*q/(1.+span)**.88
                    if not span:
                        premium-=value*cost*clip(ceiling-urgent[j])*clip(1.-d[j]/.47)
                if blind:
                    age=clip((t-self.seen.get(site,t-56))/40.) if span else 0.
                    premium+=search*blind*(.70*stale+.30*age)*q/(1.+span)**.78
                    if guide and span:
                        reach=0.
                        prior=self.near220.get(site,{})
                        for need in unseen:
                            link=prior.get(need)
                            if link is None:
                                continue
                            end,extra,at,observed=link
                            if end==o.site or self.wm.service[end][0]!=need:
                                continue
                            if self.hold.get(end,0)>t+span+extra:
                                continue
                            if t+span+extra-self.wm.service[end][2]<self.wm.cooldown:
                                continue
                            recency=2.**(-((t-at)/110.+(t-observed)/300.))
                            reach=max(reach,guide*urgent[need]*recency/(1.+span+extra))
                        premium+=reach
            plus=premium if protect else 0.
            bids.append((value,plus,j,q,pred))
            ranked[i]=(value+plus,site,projected,risk)
        old=max(range(len(bids)),key=lambda i:bids[i][0])
        new=max(range(len(bids)),key=lambda i:ranked[i][0])
        self._report220.update(screen=True,changed=old!=new,urgent=urgent,
            blind=blind,growth=growth,neutral=ranked[old][1],priority=ranked[new][1],
            ordinary=bids[old],preferred=bids[new],enabled=protect)
        self.screens220+=1
        self.reorders220+=int(old!=new)

    def receive(self,r):
        current=self.pending
        prior=self.wm.service.get(current[0].site) if current is not None else None
        super().receive(r)
        if self.locked:
            return
        self.age220=tuple(n+1 if g>=SEVERE else 0
                          for n,g in zip(self.age220,r.gaps))
        self.cost220=tuple(.91*p+.09*v for p,v in zip(self.cost220,r.expense))
        ledger=self.return220
        if r.action in (1,2,3):
            ledger.moves[r.site,r.action]=r.serial
            redo=self._report220["alias"]
            if redo is not None:
                ledger.rechecked+=1
                ledger.disagreements+=int(r.after.site!=redo[2])
        if self._judgment217 is not None:
            hit=any(r.intake)
            j=self.wm.service[r.site][0] if hit else None
            if hit:
                self.last_hit220=self.t
            times=self._run217.get(r.site,(0,0))[0]
            ledger.settle(self.t,r.site,hit,j,prior[0] if prior else None,
                          times,self._judgment217["after"])
        elif self.provisional is None:
            ledger.latest=None

    @property
    def trace220(self):
        return deepcopy(self._report220)

    def progress220(self):
        lib=self.return220
        return dict(screened=self.screens220,changed=self.reorders220,
            aliases=lib.rechecked,disproved=lib.disagreements,streaks=self.age220,
            returns=lib.tested,reopened=lib.returned,same=lib.restored,
            new_role=lib.replaced,new_use=lib.unknown,failed_again=lib.missed,
            active=len(lib.failed),learned=len(lib.cells),movements=len(lib.moves),
            index=len(self.near220),brier_sum=lib.loss,prior_sum=lib.base_loss)

    def explain(self):
        v=super().explain()
        v.update(version="IDDCD 3.0 Alpha 220",decision220=self.trace220,
                 progress220=self.progress220())
        return v
