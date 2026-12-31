"""Alpha 214 agent. No simulator, reward function, change schedule or random world seed."""
from __future__ import annotations
from math import log
from copy import deepcopy
from models214 import Competition214,features214
from trust214 import Trust214
from world213 import Individual213,Workspace213,_routes213
from prev212 import REPLAY212,Lens,Percept212,Receipt212,MOVES212

VERSION214="IDDCD 3.0 Alpha 214"
MODES214=("full","local","no_models","no_latent","fixed_trust")


class Individual214(Individual213):
    """Bounded receding horizon, real feedback, abstention under structural uncertainty."""
    def __init__(self,seed=214,mode="full",budget=2,window=32,cap=6,bank=REPLAY212):
        if mode not in MODES214 or type(cap) is not int or not 1<=cap<=12:
            raise ValueError("invalid variant or graph budget")
        super().__init__(seed,"full",budget=budget,window=window,bank=bank)
        self.policy214=mode
        self.cap=cap
        self._new214()

    def _new214(self):
        self.models=Competition214(self.policy214)
        self.trust=Trust214()
        self.hold={}
        self.provisional=None
        self._query=None
        self._settled=None
        self._work=(0,0)
        self.backoffs=self.retry_count=self.dynamic_votes=0
        self.diagnostics={"meter":0,"success":0}

    def enter(self):
        super().enter()
        self._new214()

    def _offer_risk(self, site, role, risk):
        """Alpha 215 extension point. All 214 controls return the original risk."""
        return risk

    def _navigate(self,o,d):
        self._board={}
        self._work=(0,0)
        self.destination=None
        self._query=None
        pressure=self.goals.drive.update(d,o.weather,o.help,"full",.22,.16)
        if o.ready and o.meter is not None:
            return None,"measured"
        if self.provisional and self.provisional[0]==o.site and o.ready:
            self.retry_count+=1
            return None,"test alternate"
        if max(d)<.055:
            return 0,"rest"
        paths,frontier=_routes213(self.net,o.site,self.cap)
        self.expanded+=len(paths)
        w=Workspace213(self,o,d,pressure)
        # U activates known uses. P compiles only these witnessed paths.
        covered={w.latent(s).role for s in paths}
        absent=[i for i in range(5) if i not in covered]
        need=max((d[i] for i in absent),default=0.)
        curiosity=.12+.83*need+.18*bool(absent)
        free=min(1.,max(0.,(.68-max((d[i] for i in covered if i is not None),default=0.))/.4))
        offers=w.compile(paths)
        best=-1.
        target=None
        winner=None
        calls=0
        for site in offers:
            steps=len(paths[site])
            if self.hold.get(site,0)>self.t+steps:
                continue
            m=w.latent(site)
            j=m.role
            x=features214(site,j is not None)
            risk=self._offer_risk(site,j,self.models.predict(x))
            delay=1+steps+risk
            state=tuple(min(1.,g+rate*delay) for g,rate in zip(d,w.rates))
            if j is None:
                gain=curiosity+.19+sum(d)/5
                projected=tuple(g-min(g,.40)/5 for g in state)
            else:
                g=state[j]
                relief=min(m.yield_if_hit,g)
                projected=state[:j]+(g-relief,)+state[j+1:]
                gain=relief*(1+1.6*(g+projected[j]))+.25*min(1.,g/.055)*free+.10*pressure[j]
                if absent:
                    gain+=need*.48*min(1.,(self.t-m.last_hit)/95.)
            # Shrink the nominal projection by prospective non-delivery risk.
            value=gain*(1-.85*risk)/(delay**1.05)
            calls+=1
            if value>best:
                best,target=value,site
                winner=(x,risk,projected)
        self.rolls+=calls
        if frontier:
            calls+=1
            if curiosity/(1+len(frontier))>best:
                target=None
        self.valued+=calls
        self._work=(len(paths),calls)
        self.reads+=w.reads
        self.fits+=w.fits
        self._board=dict(pressure=pressure,selected=target,compiled=len(offers),
                         projected_if_served=winner[2] if target is not None else None,
                         risk=winner[1] if target is not None else None,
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
        # Never run a second graph search behind the charged search.
        return paths[target][0],"pursue"

    @staticmethod
    def _vote(lens,key,q,root):
        if q<.5:
            key,q=1-key,1-q
        q=min(.995,q)
        if q>.5:
            lens.record("A",0,key,root,log(q/(1-q))/log(3.))

    def _choose_key(self,o,d,can):
        alt=self.provisional
        if alt is not None and alt[0]==o.site and o.meter is None:
            # A real intervention, with no fictitious evidence for the other key.
            bit=1-alt[1]
            return 4+bit,dict(route="normal",kind="trial",p=.5,bit=bit,sources=[])
        if o.meter is not None:
            if self.buffer.get((self.epochs,o.site))!=o.meter:
                raise RuntimeError("lost purchased reading")
            return 4+o.meter,dict(route="normal",kind="meter",p=.86,bit=o.meter,sources=["meter"])
        bit,q,why=self._initial(o.site)
        if why=="local" and q>=.915:
            return 4+bit,dict(route="familiar",kind="skill",p=q,bit=bit,sources=["skill"])
        route="direct" if max(d)>=.745 else "normal"
        names=("image","wave","text")
        e=self.port.read(o.image,o.wave,o.text,sources=names,route=route,risk=max(d))
        self.tokens+=e["tokens"]
        self.calls+=e["calls"]
        lens=Lens(12)
        lens.set_environment(o.present,o.trace)
        if bit is not None:
            self._vote(lens,bit,q,("memory",))
        groups={}
        speaker=None
        for chan,b,c in e["trace"]:
            root=o.roots[names.index(chan)]
            groups.setdefault(root,[]).append((chan,b,c))
            if chan=="text":
                speaker=b
                lens.record("B",0,b,root)
        ctx=(o.present,o.trace,o.help==1)
        prior=self.trust.prob(ctx) if self.policy214!="fixed_trust" else .70
        selected=[]
        for origin,rows in groups.items():
            if len({v[1] for v in rows})!=1:
                continue
            physical=[v for v in rows if v[0]!="text"]
            chan,b,c=max(physical or rows,key=lambda row:row[2])
            if chan=="text":
                if origin not in o.roots[:2]:
                    self._query=(ctx,b)
                    c=.5+(prior-.5)*min(1.,(c-.5)/.29)
                    self.dynamic_votes+=int(c!=.5)
                else:
                    # An echo can relay an absent reading but is not a witness.
                    c=min(.68,c)
            else:
                c=min(.78,c)
            self._vote(lens,b,c,origin)
            selected.append(origin)
        six=lens.six(0)
        p=six[0] if six[0] is not None else .5
        pick=int(p>.5) if p!=.5 else int(self.rng.random()<.5)
        confidence=max(p,1-p)
        # One paid observation may calibrate an uncertain, unshared testimony.
        ask=(can and route=="normal" and self._query is not None and confidence<.59
             and (self.t%3==0 or max(d)>.60))
        info=dict(route=route,kind=why,p=confidence,bit=pick,sources=selected,
                  attributed=speaker,six=six,trust=prior,model=e["code"],
                  conflict=e["conflict"],uncertain=confidence<.68)
        return (6 if ask else 4+pick),info

    def decide(self,o,d):
        repeated=self.pending is not None
        act=super().decide(o,d)
        if repeated:
            return act
        ne,nv=self._work
        if ne>self.cap or nv>self.cap+1 or self.last["calls"]>1:
            raise AssertionError("search or text budget exceeded")
        self.last.update(expanded=ne,valued=nv)
        self._settled=None
        if act in (4,5) and self.last["kind"]!="trial":
            x=features214(o.site,o.site in self.wm.service)
            self._settled=x
            self.last["predicted_failure"]=self.models.predict(x)
        return act

    def receive(self,r):
        if type(r) is not Receipt212 or self.pending is None:
            raise ValueError("expected a pending action")
        o,d,act=self.pending
        if any(after+1.e-12<min(1.,max(0.,before+cost-y))
               for before,cost,y,after in zip(d,r.expense,r.intake,r.gaps,strict=True)):
            raise ValueError("unexplained decrease in need under nonnegative drift")
        pressed=act in (4,5) and o.ready
        hit=any(r.intake)
        # No 'peer' or 'calibrate' is supplied to 212/213, which would otherwise
        # treat all misses as negative key labels. Keep the raw feedback pathway.
        old_instrument=self.instrument
        support=self.support.copy()
        super().receive(r)
        self._latest_cf=None
        self.provisional=None
        if pressed:
            self.retry=None
            self.misses.pop(o.site,None)
            if not hit:
                self.support=support
                self.instrument=old_instrument
            if not self.locked and self._settled is not None:
                self.models.update(self._settled,not hit)
            if hit:
                self.hold.pop(o.site,None)
            elif self.last["kind"]=="trial":
                self.hold[o.site]=self.t+12
                self.backoffs+=1
            elif r.after.ready:
                self.provisional=(o.site,act-4)
            self._latest_cf=dict(serial=r.serial,actual=act,alternative=9-act,
                                 actual_served=hit,would_serve=None,bounds=(0.,1.),amount=None,
                                 assumption="unverified availability and exclusivity")
        if not self.locked and self._query is not None and (hit or act==6):
            label=(act-4) if hit else r.after.meter
            ctx,b=self._query
            self.trust.update(ctx,bool(label==b))
            self.diagnostics["success" if hit else "meter"]+=1
        self._query=None
        self._settled=None

    def counterfactual(self,*,exclusive=False):
        cf=deepcopy(self._latest_cf)
        if cf is not None and exclusive is True:
            yes=not cf["actual_served"]
            cf.update(would_serve=yes,amount=None if yes else 0.,
                      bounds=(int(yes),int(yes)),assumption="exactly one functioning key")
        return cf

    def perspectives(self):
        result=super().perspectives()
        if result is not None:
            result["other"].update(attributed_report=self.last.get("attributed"),
                                    current_trust=self.last.get("trust"))
            result["other"].pop("context_reliability",None)
            result["objective"]["first_press_failure_risk"]=self.last.get("predicted_failure")
        return result

    def explain(self):
        status=super().explain()
        status.update(version=VERSION214,mode=self.policy214)
        world=status.pop("world213")
        world["other"]=self.trust.report()
        world.update(conditional_cf=self.counterfactual(exclusive=True),
                     unrestricted_cf=self.counterfactual(),models=self.models.report(),
                     trust_evidence=self.diagnostics.copy(),backoffs=self.backoffs,
                     trials=self.retry_count,cap=self.cap)
        status["world214"]=world
        return status
