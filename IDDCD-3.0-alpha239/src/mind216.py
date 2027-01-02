"""IDDCD Alpha 216. One public history, a selective gate, and one actual action.

No simulator, task labels, episode length or environmental random source. A
successful service closes an opportunity; two misses do not reveal their cause.
"""
from copy import deepcopy

from letta215 import focus215
from memory215 import recall215
from mind215 import Individual215, PICKS, TTL
from models214 import features214
from prev212 import MOVES212, REPLAY212
from regulator216 import Adapt216, Config216 as C, clip
from world213 import Workspace213, _routes213


MODES = ("adaptive","mute","always","unguarded","fixed","common","contrast",
         "flat","cue_off","lottery","monitor","expensive","cheap","uncalibrated","dense")
LIMIT=10


class Individual216(Individual215):
    def __init__(self,seed=714,mode="adaptive",*,actor="A",epoch=0,cap=6,
                 budget=2,window=32,bank=REPLAY212):
        if (mode not in MODES or type(cap) is not int or not 1<=cap<=6 or
            type(budget) is not int or not 0<=budget<=2 or type(window) is not int or window!=32):
            raise ValueError("invalid Alpha 216 policy or budget")
        super().__init__(seed,"base",actor=actor,epoch=epoch,cap=cap,
                         budget=budget,window=window,bank=bank)
        self.arm=mode
        self.reg=Adapt216(seed)
        self._last_strategy=None
        self._trace={}
        self._intervention=None
        self.prior_encoded=0

    @property
    def trace216(self):
        return deepcopy(self._trace)

    def enter(self):
        super().enter()
        self.prior_encoded+=self.encoded
        self.expired=self.encoded=0
        old=self.reg
        self.reg=Adapt216(0)
        self.reg.costs=old.costs
        self.reg.rng=old.rng
        self._last_strategy=None
        self._trace={}

    def decide(self,o,d,*,context=None,lookup=None,intervention=None):
        # Explicit fork settings are used only in the evaluator on isolated copies.
        if intervention not in (None,"read","skip"):
            raise ValueError("unknown intervention")
        repeated=self.pending is not None
        self._intervention=intervention
        try:
            a=super().decide(o,d,context=context,lookup=lookup)
        finally:
            self._intervention=None
        if repeated:
            return a
        first=a in (4,5) and self.last["kind"]!="trial"
        old=self.scope.direct.get(o.site)
        self.reg.active=self.reg.probs(o.site) if first else None
        if first and old is not None:
            age=self.t-old[2]
            bucket,_,_=self.reg.can_reuse(age,.5)
            self.reg.cue_decision=(bucket,old[1]+3)
        self._trace.update(cue_calls=self.last["calls"],kind=self.last["kind"])
        return a

    def _choose_key(self,o,d,can):
        old=self.scope.direct.get(o.site)
        if (self.arm!="cue_off" and old and o.meter is None and
            not (self.provisional and self.provisional[0]==o.site)):
            age=self.t-old[2]
            q=.50+.485*2.**(-age/92.)
            _,cred,n=self.reg.can_reuse(age,q)
            if .915>q and n>=4. and cred>C.cue and age<=90 and self.scope.advice(o.site) is None:
                self.reg.saved_reads+=1
                self._trace["cue_reused"]=True
                bit=old[1]-1
                return 4+bit,dict(route="familiar",kind="skill",p=cred,bit=bit,sources=["skill"])
        return super()._choose_key(o,d,can)

    def _policy(self):
        if self.arm=="fixed":
            return "economy",None
        if self.arm=="common":
            return "common",None
        if self.arm=="contrast":
            return "contrast",max(range(3),key=lambda i:self.reg.adv[i+1])
        return self.reg.policy,self.reg.feature

    def _memory(self,site,role,prior,base,best_other,sensitivity,d,urgent):
        """Only a station we can currently act on gets a retrieval request.

        Sensitivity is in utility per unit of failure probability. The bound is
        exact for this final linear adjustment, not for a full future rollout.
        """
        a,tr=self.reg,self._trace
        if not self.episodes or self.locked or role is None:
            tr["gate"]="no-evidence"
            return base
        if role not in self.focal and base<best_other:
            tr["gate"]="outside-focus"
            return base
        if self.arm!="always" and len(a.costs)>=LIMIT:
            tr["gate"]="budget"
            return base
        context=(tr["strategy"],base>=best_other)
        advantage,n=a.reliability(context)
        if self.arm=="uncalibrated":
            advantage,n=0.,0.
        margin=abs(base-best_other)
        potential=max(0.,sensitivity*C.recall_scale-margin)
        skill=clip(.40+8.*advantage+.23/(1.+n),.04,.90)
        gain=potential*skill*(.8+.60*d[role])
        price=C.min_read*(1.+1.5*len(a.costs)/LIMIT)
        if self.arm=="expensive":
            price*=5.
        elif self.arm=="cheap":
            price*=.2
        tr.update(eligible=True,margin=margin,bound=sensitivity*C.recall_scale,
                  gain=gain,price=price,skill=advantage,
                  opportunity=potential,probe=False)
        a.tests+=1
        if self._intervention is not None:
            call=self._intervention=="read"
            label="intervention"
        elif self.arm=="mute":
            call,label=False,"disabled"
        elif self.arm=="always":
            call,label=True,"always"
        elif self.arm=="lottery":
            call,label=a.rng.random()<C.lottery,"lottery"
        elif gain>price:
            call,label=True,"value"
        else:
            # Small calibration sample for prediction error. No simulated labels.
            call=(a.rng.random()<.06/(1.+n*.04) and len(a.costs)<LIMIT//2)
            label="probe" if call else ("bounded" if potential==0 else "cost")
            tr["probe"]=call
        tr["gate"]=label
        if not call:
            a.denied+=1
            return base
        self.queries215+=1
        a.costs.append(self.t)
        tr.update(read=1,query_site=site)
        ids=None if self._lookup is None else self._lookup(site,self.t+1)
        rows=recall215(self.episodes,self.actor,self.epoch,self.t+1,site,k=PICKS,
                       candidate_ids=ids,exact=False)
        selected=[]
        # Only measured episodes. Incompatible periods and weak analogies can be
        # suppressed in planning, but are not erased from the evidence ledger.
        used=[]
        for r in rows:
            match=sum(v==u for v,u in zip(r["site"],site))
            age=self.t+1-r["seq"]
            if match<2 or not 1<=age<=TTL:
                continue
            w=(1. if match==3 else .20)*2**(-age/32.)
            self.analogies+=int(match==2)
            selected.append((r["seq"],w,int(not r["success"])))
            allowed=(r["seq"]>a.barrier and
                     (match==3 or (age<=36 and tr["strategy"]!="common" and
                      (tr["axis"] is None or site[tr["axis"]]==r["site"][tr["axis"]]))))
            if allowed or self.arm=="unguarded":
                used.append(selected[-1])
        def delta(source):
            return clip(sum(w*(y-prior) for _,w,y in source)/
                        (3.+sum(w for _,w,_ in source)),-C.recall_scale,C.recall_scale)
        raw,filtered=delta(selected),delta(used)
        reasons=[]
        if len(selected)>len(used):
            reasons.append("stale-or-analogy")
        if self.arm!="unguarded":
            if n>=3. and advantage < -.012:
                reasons.append("poor-prediction")
                filtered=0.
            if urgent and filtered>0:
                reasons.append("protect-need")
                filtered=0.
            if tr["strategy"]=="common" and a.fast>.40 and filtered>0:
                reasons.append("shared-loss")
                filtered=0.
        if self.arm=="monitor":
            filtered=0.
        refs=tuple(row[0] for row in selected)
        after=base-sensitivity*filtered
        cross=(base>=best_other)!=(after>=best_other)
        tr.update(blocked=bool(reasons),reasons=reasons,change=filtered,
                  applied=bool(filtered),reversal=cross,raw_change=raw,
                  retained=tuple(x[0] for x in used))
        a.blocks+=int(bool(reasons))
        a.crossings+=int(cross)
        self.hits215+=len(refs)
        self.adjusted+=int(bool(filtered))
        self.bindings.append(dict(site=site,role=role,refs=refs,prior=prior,
                                  proposal=prior+raw,used=prior+filtered))
        if selected:
            self._grade=(context,prior,prior+raw)
        return after

    def _navigate(self,o,d):
        self._board={}
        self._work=(0,0)
        self.destination=None
        self._query=self._grade=None
        self.bindings=[]
        self.refs=()
        a=self.reg
        a.cue_decision=None
        while a.costs and a.costs[0]<=self.t-32:
            a.costs.popleft()
        strategy,axis=self._policy()
        code=(strategy,axis)
        self._trace=dict(strategy=strategy,axis=axis,switched=self._last_strategy not in (None,code),
             model_calls=0,
             read=0,query_site=None,gain=0.,price=0.,blocked=False,gate="commitment",
             eligible=False,applied=False,reversal=False,probe=False,cue_reused=False)
        self._last_strategy=code
        a.total_turns+=1
        a.by_strategy[strategy]+=1
        # Intervention arm removes per-need information in planning only.
        if self.arm=="flat":
            d=(sum(d)/5,)*5
        focus=focus215(d,self._ctx_prior215,capacity=2)
        self.focal_changes+=int(bool(self.focal) and self.focal!=focus)
        self.focal=focus
        pressure=self.goals.drive.update(d,o.weather,o.help,"full",.22,.16)
        if o.ready and o.meter is not None:
            return None,"measured"
        if o.ready and self.provisional and self.provisional[0]==o.site:
            self.retry_count+=1
            return None,"test alternate"
        if max(d)<.055:
            self._trace["gate"]="rest"
            return 0,"rest"
        self._trace["gate"]="no-local-choice"
        paths,frontier=_routes213(self.net,o.site,self.cap)
        self.expanded+=len(paths)
        w=Workspace213(self,o,d,pressure)
        offers=w.compile(paths)
        covered={w.latent(s).role for s in paths}
        absent=set(range(5))-covered
        need=max((d[i] for i in absent),default=0.)
        curiosity=C.roam+.84*need+.18*bool(absent)
        free=clip((.68-max((d[i] for i in covered if i is not None),default=0.))/.4)
        ranked=[]
        local=None
        for site in offers:
            steps=len(paths[site])
            if self.hold.get(site,0)>self.t+steps:
                continue
            m=w.latent(site)
            j=m.role
            # Failure of the first key affects delay. Failure of both attempts
            # affects choice of station. A common shock is a poor reason to move.
            # A common or pooled forecast can be reused across destinations.
            # Call the detailed spatial expert only for a local offer or when
            # the contrast policy actually needs other stations' forecasts.
            if site==o.site or strategy=="contrast" or self.arm=="dense":
                p=self.models.predict(features214(site,j is not None))
                self._trace["model_calls"]+=1
                a.evaluations+=1
            else:
                p=self.models.baseline()
            risk=0.
            if strategy=="contrast":
                joint=a.probs(site)
                risk=clip(joint[axis+2]-.35*joint[0],0.,.86)
            lag=(.40 if j is None else .50*(1.-2**(-max(0,self.t+steps-m.last_hit)/42.)))
            delay=1+steps+C.delay*lag+(1.-C.delay)*p
            if strategy=="common":
                delay=1+steps+lag+.12*a.fast
            state=tuple(min(1.,g+rate*delay) for g,rate in zip(d,w.rates))
            if j is None:
                gain=curiosity+.19+sum(d)/5
                projected=tuple(g-min(g,.4)/5 for g in state)
            else:
                g=state[j]
                relief=min(m.yield_if_hit,g)
                projected=state[:j]+(g-relief,)+state[j+1:]
                risk_pressure=clip((g-C.urgency)/(1.-C.urgency))
                gain=relief*(1.+1.6*(g+projected[j]))+.25*min(1.,g/.055)*free+C.pressure*pressure[j]
                gain+=C.reserve*risk_pressure*relief
                if absent:
                    gain+=need*C.appeal*min(1.,(self.t-m.last_hit)/95.)
            unit=gain/delay**1.05
            value=unit*(1-C.local*risk)
            if steps and need>C.threshold:
                # With no local service known for the deprived need, let stale
                # areas of the reachable map compete with repeated nearby use.
                age=clip((self.t-self.seen.get(site,self.t-64))/48.)
                value+=C.depart*age*clip((need-C.threshold)/(1.-C.threshold))/steps
            if site==o.site:
                local=(len(ranked),j,p,unit)
            ranked.append((value,site,projected,risk))
        if frontier:
            ranked.append((curiosity/(1+len(frontier)),None,None,None))
        self.valued+=len(ranked)
        self._work=(len(paths),len(ranked))
        self.rolls+=len(ranked)-int(bool(frontier))
        self.reads+=w.reads
        self.fits+=w.fits
        # 219 can revalue this same snapshot. No second graph expansion.
        revise = getattr(self,"_relief219",None)
        if revise is not None:
            revise(o,d,paths,frontier,ranked,local,w.cache,w.rates,pressure)
        # Public-plan hook for 217. No additional search or hidden simulator.
        selector = getattr(self,"_redirect217",None)
        if selector is not None:
            index = selector(o,d,paths,ranked,local)
            if index is not None:
                ranked,local=[ranked[index]],None
        if local is not None and len(ranked)>1:
            ix,j,prior,unit=local
            b,site,state,risk=ranked[ix]
            rival=max(r[0] for i,r in enumerate(ranked) if i!=ix)
            danger=j is not None and d[j]>=.70 and d[j]>=max(d)-.05
            b=self._memory(site,j,prior,b,rival,unit,d,danger)
            ranked[ix]=(b,site,state,risk)
        score,target,state,risk=max(ranked,key=lambda row:row[0],default=(None,None,None,None))
        self._board=dict(pressure=pressure,selected=target,compiled=len(offers),
                         projected_if_served=state,risk=risk,opportunity=score,
                         lookups=w.reads,computations=w.fits)
        if target is None:
            if frontier:
                return frontier[0],"explore"
            others=[s for s in paths if s!=o.site]
            if not others:
                return self.rng.choice(MOVES212),"seek"
            oldest=min(others,key=lambda u:self.hold.get(u,0)+w.latent(u).last_hit+len(paths[u]))
            return paths[oldest][0],"seek"
        self.destination=target
        if target==o.site:
            return None,"local"
        return paths[target][0],"pursue"

    def receive(self,r):
        prev=self.pending
        super().receive(r)   # validates before attributing a result
        o,_,act=prev
        a=self.reg
        if self.locked:
            a.pending=a.active=a.cue_decision=None
            return
        hit=bool(any(r.intake))
        first=act in (4,5) and o.ready and self.last["kind"]!="trial"
        if first:
            if self._grade is not None:
                a.grade_memory(*self._grade,not hit)
            a.pending=(o.site,a.active,a.cue_decision,self.t)
            if not hit and self.provisional is None:
                a.pending=None   # censored, no forced completion
        if a.pending is not None and act in (4,5) and (hit or not first):
            site,probs,cue,n=a.pending
            if site!=o.site or self.t-n!=int(not first):
                raise RuntimeError("outcome scope mismatch")
            if hit and cue is not None:
                a.grade_key(cue[0],act==cue[1])
            previous,_=self._policy()
            a.finish(self.t,site,probs,not hit,fixed=self.arm in ("fixed","common"))
            a.pending=None
            if not hit:
                hold=(C.local_hold if previous=="contrast" else
                      C.common_hold if previous=="common" else C.short_hold)
                if hold:
                    self.hold[site]=self.t+hold
                else:
                    self.hold.pop(site,None)
        a.active=a.cue_decision=None
        self._grade=None

    def explain(self):
        out=deepcopy(super().explain())
        a=self.reg
        out.update(version="IDDCD 3.0 Alpha 216",control216=dict(
            mode=self.arm,policy=self._policy(),strategy_evidence=tuple(a.adv),
            switches=a.switches,closed=a.closed,searches=self.queries215,graded=a.score_count,
            average_brier_gain=a.loss_gain/max(1,a.score_count),trace=self.trace216))
        return out
