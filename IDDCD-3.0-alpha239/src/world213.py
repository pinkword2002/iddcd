"""IDDCD Alpha 213. The online agent sees only public packets and its own receipts."""
from __future__ import annotations

from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from math import exp, log

from prev212 import (Individual212, MOVES212, Percept212, Receipt212, REPLAY212,
                     DRIFT179, Lens, Port, development139)

MODES = ("full", "one", "uncached", "no_peer", "no_self", "no_subjective",
         "no_implicit", "old_plan", "old_keys")
VERSION = "IDDCD 3.0 Alpha 213"


def _ratio(pair):
    return pair[0] / sum(pair)


def _evidence(pair, correct, decay=.965):
    return (pair[0]*decay + int(correct), pair[1]*decay + int(not correct))


@dataclass(frozen=True, slots=True)
class Site213:
    """Subject-independent estimate, NOT the world's hidden rules."""
    role: int | None
    yield_if_hit: float
    last_hit: int
    strength: float
    prior_hit: float


@dataclass(frozen=True, slots=True)
class Future213:
    site: tuple
    duration: float
    state: tuple
    score: float
    role: int | None


class World213:
    """Persistent implicit experience. Forecasts never enter this ledger."""
    def __init__(self):
        self.service = {}  # station -> (observed use, amount, time, support)
        self.reliability = {}  # (source type, context) -> correct/incorrect
        self.ability = {True:(9.,1.), False:(3.,2.)}  # known and new station
        self.cooldown = 5
        self.feedback = 0
        self.peer_trials = 0
        self.social_yield = {}  # empirical need-5 intake by observed request
        self.events = deque(maxlen=16)

    def learn(self, o, receipt, detail):
        if o.site in self.service and not o.ready:
            # Lower bound from actually seeing an unavailable station.
            age = receipt.serial-1-self.service[o.site][2]
            if 0 <= age < 32:
                self.cooldown = max(self.cooldown, age+1)
        if receipt.action not in (4,5) or not o.ready:
            return
        hit = any(receipt.intake)
        self.feedback += 1
        key = (receipt.action-4) ^ int(not hit)  # only under the exclusive-key contract
        known = o.site in self.service
        self.ability[known] = _evidence(self.ability[known], hit)
        for kind, bit in detail.get("calibrate", ()):
            self.reliability[kind] = _evidence(self.reliability.get(kind,(3.,1.)),bit == key)
            self.peer_trials += int(kind.startswith("peer"))
        self.events.append((receipt.serial,o.site,receipt.action,hit,detail.get("p")))
        if not hit:
            return
        role = max(range(5),key=receipt.intake.__getitem__)
        y = receipt.intake[role]
        prev = self.service.get(o.site)
        strength = .82*prev[3] if prev and prev[0]==role else 0.
        avg = (strength*prev[1]+y)/(1.+strength) if strength else y
        self.service[o.site] = (role,avg,receipt.serial-1,1.+strength)
        if role==4:
            amount,n = self.social_yield.get(o.help==1,(.8,2.))
            self.social_yield[o.help==1] = (.91*amount+y, .91*n+1.)


class Workspace213:
    """One decision, one read-only view of experience. Branch state stays in Future213."""
    def __init__(self,agent,o,d,pressure):
        self.agent,self.o,self.d,self.pressure = agent,o,d,pressure
        self.store,self.t,self.mode = agent.wm,agent.t,agent.variant
        self.rates = tuple(agent.goals.forecast()) if self.mode!="no_self" else DRIFT179
        self.cache = {}
        self.reads = self.fits = self.rolls = 0

    def latent(self,site):
        # Cache is confined to this snapshot. No action-, time- or state-dependent
        # branch results are shared. Re-reading a site cannot create evidence.
        self.reads += 1
        if self.mode!="uncached" and site in self.cache:
            return self.cache[site]
        self.fits += 1
        record = self.store.service.get(site)
        if self.mode=="no_implicit":
            # Static public memory of which kind of need was served is retained.
            prev = self.agent.scope.direct.get(site)
            record = (prev[0],.425,-10000,1.) if prev else None
        prior = _ratio(self.store.ability[record is not None]) if self.mode!="no_self" else .8
        if record:
            j,y,when,n=record
            if j==4 and site==self.o.site and self.mode!="no_peer":
                group = self.store.social_yield.get(self.o.help==1)
                if group:
                    y = .35*y+.65*group[0]/group[1]
            out = Site213(j,y,when,n,prior)
        else:
            out = Site213(None,.40,-10000,0.,prior)
        if self.mode!="uncached":
            self.cache[site] = out
        return out

    def compile(self,paths):
        # P binds a candidate to a witnessed path, current availability and use.
        options = []
        for site,path in paths.items():
            mem=self.latent(site)
            if site==self.o.site:
                if not self.o.ready:
                    continue
            elif self.t+len(path)-mem.last_hit < self.store.cooldown:
                continue
            options.append(site)
        return options

    def simulate(self,site,steps,prior=None):
        """Approximate success after at most one retry. Never calls the habitat."""
        self.rolls += 1
        m = self.latent(site)
        state = self.d if prior is None else prior.state
        span = steps+1+(1-m.prior_hit)
        before = tuple(min(1.,x+span*r) for x,r in zip(state,self.rates))
        j = m.role
        if j is None:
            # Unknown service: explicit uniform uncertainty, no imputed label.
            after = tuple(x-min(x,m.yield_if_hit)/5 for x in before)
            gain = .26+sum(before)/5
        else:
            current = before[j]
            relief = min(current,m.yield_if_hit)
            after = before[:j]+(current-relief,)+before[j+1:]
            # Appraisal changes the ordering, never the factual use or yield.
            gain = relief*(1.+1.5*(current+after[j])) + .14*self.pressure[j]
            gain += .155*min(1.,current/.07)*max(0.,1.-max(before))
            if self.mode!="no_implicit":
                gain += .035*min(1.,(self.t-m.last_hit)/144.)
        if self.mode=="no_subjective":
            gain = m.yield_if_hit
        return Future213(site,span,after,gain/(span**1.06),j)


def _routes213(net,src,limit):
    """Bounded search of learned transitions only."""
    queue=deque([(src,())])
    found={src}
    paths={}
    frontier=None
    while queue and len(paths)<limit:
        node,seq=queue.popleft()
        paths[node]=seq
        for move in MOVES212:
            target=net.predict(node,move)
            if target is None:
                if frontier is None:
                    frontier=seq+(move,)
            elif target not in found:
                queue.append((target,seq+(move,)))
                found.add(target)
    return paths,frontier


class EvidencePort213(Port):
    """Retain selected confidences before 212 applies its global peer-trust cap."""
    def read(self,*args,**kwargs):
        packet=super().read(*args,**kwargs)
        self.selected={channel:q for channel,bit,q in packet["trace"]}
        return packet


class Individual213(Individual212):
    """U learns from receipts, P binds public sources and paths, C ranks hypothetical futures."""
    def __init__(self,seed=213,mode="full",*,budget=2,window=32,bank=REPLAY212):
        if mode not in MODES:
            raise ValueError("unknown Alpha 213 mode")
        super().__init__(seed,"full",budget=budget,window=window,bank=bank)
        self.port=EvidencePort213(self.port.bank,self.port.model,self.port.policy)
        self.variant=mode
        self.wm=World213()
        self.reads=self.fits=self.rolls=self.revisions=0
        self._latest_cf=None
        self._board={}
        self._distance={}
        self._prior_key=None

    def enter(self):
        super().enter()
        # Skill and source portability require separate evidence in a new population.
        self.wm=World213()
        self._latest_cf=None
        self._board={}
        self._distance.clear()
        self._prior_key=None

    def _navigate(self,o,d):
        self._board={}
        if self.variant=="old_plan":
            return super()._navigate(o,d)
        report=o.help if self.variant!="no_peer" else -1
        pressure=self.goals.drive.update(d,o.weather,report,"full",.22,.16)
        if o.meter is not None and o.ready:
            return None,"measured"
        if self.retry==o.site and o.ready:
            return None,"retry"
        if max(d)<.055:
            self.destination=None
            return 0,"rest"
        paths,frontier=_routes213(self.net,o.site,12)
        self.expanded+=len(paths)
        w=Workspace213(self,o,d,pressure)
        # U activation: which needs have at least one reachable learned service?
        covered={w.latent(s).role for s in paths}
        missing=[j for j in range(5) if j not in covered]
        urgent=max((d[j] for j in missing),default=0.)
        if self.variant=="no_subjective":
            urgent=.2 if missing else 0.
        exploration=.10+.80*urgent+.16*bool(missing)
        options=w.compile(paths)
        first=[w.simulate(s,len(paths[s])) for s in options]
        first.sort(key=lambda f:f.score+(exploration/f.duration if f.role is None else 0.),reverse=True)
        shortlist=first[:4]
        best=-1.
        target=second=None
        winning=None
        for z in shortlist:
            immediate=z.score+(exploration/z.duration if z.role is None else 0.)
            follow=0.
            later=None
            if self.variant!="one" and z.role is not None and len(shortlist)>1:
                if z.site not in self._distance:
                    links,_=_routes213(self.net,z.site,12)
                    self.scanned+=len(links)
                    self._distance[z.site]={s:len(p) for s,p in links.items()}
                dist=self._distance[z.site]
                for y in shortlist:
                    if y.site==z.site or y.site not in dist or y.role is None:
                        continue
                    future=w.simulate(y.site,dist[y.site],z)
                    if future.score>follow:
                        follow,later=future.score,future
            score=immediate+.47*(.95**z.duration)*follow
            if score>best:
                best,target,second,winning=score,z.site,later,z
        self.total_plans+=int(second is not None)
        self.valued+=w.rolls
        self.reads+=w.reads
        self.fits+=w.fits
        self.rolls+=w.rolls
        self._board=dict(implicit_sites=len(paths),compiled=len(options),pressure=pressure,
                         first=first[0].site if first else None,selected=target,
                         projected=winning.state if winning else None,
                         next_site=second.site if second else None,
                         next_projected=second.state if second else None,
                         evaluations=w.rolls,lookups=w.reads,computations=w.fits)
        if frontier and exploration/(1+len(frontier))>best:
            self.destination=None
            return frontier[0],"explore"
        if target is None:
            self.destination=None
            return self.rng.choice(MOVES212),"seek"
        self.revisions+=int(first[0].site!=target)
        self.destination=target
        if target==o.site:
            return None,"local"
        # P compiles only the next real action. Check the goal again next tick.
        plan=self.net.plan(o.site,target,20,len(paths[target]))
        self.expanded+=self.net.last["expanded"]
        self.used_macros+=int(self.net.last["max_depth"]>0)
        return (plan or paths[target])[0],"pursue"

    def _initial(self,s):
        self._prior_key=super()._initial(s)
        return self._prior_key

    def _choose_key(self,o,d,can):
        # Use the inherited port exactly once; reuse its selected trace and language charges.
        act,info=super()._choose_key(o,d,can)
        if self.variant=="old_keys" or info["route"]=="familiar" or info["kind"]=="meter":
            return act,info
        b,q,why=self._prior_key
        lens=Lens(12)
        lens.set_environment(o.present,o.trace)
        if info["peer"] is not None:
            lens.record("B",0,info["peer"],o.roots[2])
        def vote(bit,confidence,source):
            lens.record("A",0,bit,source,log(confidence/(1-confidence))/log(3.))
        if b is not None:
            vote(b,q,("memory",))
        # Bind by causal source, not by message count. A copied panel report
        # is not an independent witness. A disagreement within one root is quarantined.
        groups={}
        for channel,root,bit,quality in info["trace"]:
            groups.setdefault(root,[]).append((channel,bit,quality))
        calibrate=[]
        for root,items in groups.items():
            if len({i[1] for i in items})>1:
                continue
            physical=[v for v in items if v[0]!="text"]
            channel,bit,soft=max(physical or items,key=lambda i:i[2])
            if channel=="text":
                if self.variant=="no_peer":
                    vote(bit,.65,root)
                    continue
                if root in o.roots[:2]:
                    kind="echo"
                else:
                    kind="peer"+str((o.present,o.trace,o.help==1))
                # Recover the parser reliability before the inherited global trust cap.
                soft=self.port.selected["text"]
                if o.present is not True:
                    soft=min(.58,soft)
            else:
                kind=channel
            calibrate.append((kind,bit))
            learned=_ratio(self.wm.reliability.get(kind,(3.,1.)))
            conf=max(.501,min(.94,.32*soft+.68*learned))
            vote(bit,conf,root)
        six=lens.six(0)
        p=six[0] if six[0] is not None else .5
        chosen=info["bit"] if p==.5 else int(p>.5)
        confidence=max(p,1-p)
        if self.variant!="no_self":
            # Self refers to the agent's own calibration error, not B's reliability.
            drift=self.self_monitor[0]/max(1.,self.self_monitor[1])
            confidence=.5+(confidence-.5)*(1.-min(.40,max(0.,drift-.08)))
        precision=_ratio(self.instrument) if self.variant!="no_self" else .90
        # C compares expected avoided failure with delay, effort and scarce budget.
        value=(precision-confidence)*(.18+max(d))-.107-.012*len(self.audits)
        ask=can and info["route"]=="normal" and why!="failure" and value>0.
        info.update(bit=chosen,p=confidence,six=six,calibrate=tuple(calibrate),
                    sources=[s for s,items in groups.items() if len({v[1] for v in items})==1],
                    uncertain=confidence<.7,review_gain=value,alternatives=(1.-p,p))
        return (6 if ask else 4+chosen),info

    def decide(self,o,d):
        repeated=self.pending is not None
        act=super().decide(o,d)
        if not repeated:
            self.last["world"]=self._board
            self._latest_cf=None
        return act

    def receive(self,r):
        prev=self.pending
        # Validate the full matching receipt before changing world state.
        super().receive(r)
        o,_,a=prev
        if not self.locked:
            if a in MOVES212:
                self._distance.clear()  # discard all cached distances after motion
            self.wm.learn(o,r,self.last)
        if a in (4,5) and o.ready:
            hit=any(r.intake)
            self._latest_cf=dict(serial=r.serial,actual=a,alternative=9-a,
                                 assumption="ready and exactly one effective key",
                                 would_serve=not hit,amount=0. if hit else None)

    def counterfactual(self,*,exclusive=True):
        """Same observed instant. With no exclusivity/availability evidence abstain."""
        cf=deepcopy(self._latest_cf)
        if cf is not None and exclusive is not True:
            cf.update(assumption="unverified structure",would_serve=None,
                      probability_bounds=(0.,1.),amount=None)
        return cf

    def explain(self):
        status=super().explain()
        status.update(mode=self.variant,version=VERSION,development=development139())
        status["world213"]=deepcopy(dict(
            objective=dict(observed_stations=len(self.wm.service),learned_cooldown=self.wm.cooldown,
                           learned_edges=len(self.net.edges)),
            subjective=dict(pressure=self.goals.drive.power,goal=self.destination),
            self_model=dict(growth=tuple(self.goals.forecast()),
                            known_accuracy=_ratio(self.wm.ability[True]),
                            new_accuracy=_ratio(self.wm.ability[False])),
            other=dict(attributable_trials=self.wm.peer_trials,
                       trust={k:_ratio(v) for k,v in self.wm.reliability.items() if k.startswith("peer")}),
            explicit=self._board,lookups=self.reads,computations=self.fits,
            simulations=self.rolls,reranked=self.revisions,real_presses=self.wm.feedback,
            conditional_cf=self.counterfactual(),unrestricted_cf=self.counterfactual(exclusive=False)))
        return status

    def perspectives(self):
        """Four aligned descriptions of the *one* pending decision, including unknowns."""
        if self.pending is None:
            return None
        o,d,act=self.pending
        lens=Lens(12)
        lens.set_environment(o.present,o.trace)
        six=self.last.get("six",lens.six(0))
        return deepcopy(dict(
            stamp=(self.epochs,self.t+1,o.site),
            objective=dict(ready=o.ready,weather=o.weather,subject_present=o.present,
                           influence_trace=o.trace,observed_service=self.wm.service.get(o.site),
                           sources=self.last.get("sources",[])),
            subjective=dict(perceived_gaps=d,pressure=self.goals.drive.power,
                            estimated_second_key=six[0],goal=self.destination,
                            comparison=self._board),
            self_model=dict(known_accuracy=_ratio(self.wm.ability[True]),
                            new_accuracy=_ratio(self.wm.ability[False]),
                            growth=tuple(self.goals.forecast()),action=act,
                            saved_feedback=self.wm.feedback),
            other=dict(attributed_report=self.last.get("peer"),report_weighted_view=six[4],
                       asked_for_help=o.help if o.help!=-1 else None,
                       context_reliability={k:_ratio(v) for k,v in self.wm.reliability.items()
                                            if k.startswith("peer")}),
            six=six,route=self.last["path"]))
