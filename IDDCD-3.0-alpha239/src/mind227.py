"""IDDCD 3.0 Alpha 227. A version can be offered without receiving a vote."""
from copy import deepcopy

from evidence227 import Evidence227
from expiry225 import Quarantine225
from gain227 import Prices227, Value227
from gate225 import nominate, present, awake
from lease227 import Induction227
from mind222 import Individual222
from mind226 import Individual226, blank
from recovery226 import HORIZONS
from rights223 import E, P, D, G, ALL, flags
from rights226 import Rights226
from value224 import code

MODES = ("adaptive227", "mute227", "nogroup227", "rule227", "static227", "native227",
         "sham227", "timer227", "noemp227", "noupdate227", "nonempty227", "pilot227")
# pilot227 and static227 collect no randomized feedback. The former is reserved
# for the pre-trial evaluation and has the same decision rule as the latter.


def baseline(g, t, book, lens, legacy, allowed):
    """Exact 225 mask for the current nomination, before executing a permission."""
    if not awake(g,t):
        return ()
    team = [(max(.01,p.margin),p) for i,p in g.nodes.items()
            if g.rights.get(i,0)&D and p.live and (not p.source or i in allowed and not g.disabled)]
    return tuple(s for s,r in book.items() if s not in lens and r[2]+1<t and
                 (s in legacy or g.evaluate(g.memory.encode(t,r),team)[0]))


def overrule(g):
    for i,m in g.rights.items():
        if m&D:
            g.rights[i] &= ~D
            g.meter["decision_nodes"] -= 1
            g.meter["withheld"] += 1
            g.meter["develop_only"] += int(bool(m&G))


def _skip():
    return dict(kind="absent",raw=None,old=None,new=None)


class Individual227(Individual226):
    """Explicit research model. The public CLI and external default stay shadow."""
    def __init__(self, seed=714, mode="adaptive227", *, stream=None, teacher_steps=1024, **kw):
        if mode not in MODES:
            raise ValueError("unknown Alpha 227 policy")
        self.mode227 = mode
        base = {"native227":"native226","sham227":"sham226"}.get(mode,"adaptive226")
        super().__init__(seed,base,stream=stream,teacher_steps=teacher_steps,**kw)

    def _reset222(self):
        Individual222._reset222(self)
        cut = self.teacher_steps if self.teacher222 is not None else 0
        if cut and self.mode227!="timer227":
            # One opaque source sees the same receipts as the older tutor.
            # Nothing is queried after disconnection.
            from rival226 import Anchor226
            self.teacher222 = Anchor226()
        self.network222 = g = Rights226(self.mode225,self.seed223,cut)
        g.program = Induction227(cut)
        if not cut:
            g.program.finish(False)
        g.duration = Evidence227(self.t)
        self.versions = Quarantine225()
        self._report225 = {}
        self._received225 = False
        self._report226 = blank()
        self._report227 = {}
        self._suppress227 = None
        self.value227 = Value227((self.seed223,self.t))
        self.counters227 = dict.fromkeys(("steps","eligible","used","empty","identical",
                "group_changed","local_changed","fallback","offers","accepted","proposed",
                "high","high_used","high_release","previews","abstained","held","suspended",
                "shielded","validated","tested","candidate","mature","different"),0)

    def channels226(self,count):
        raise ValueError("227 has one joint demonstration channel")

    def limit227(self, maximum):
        self._available()
        if type(maximum) is not int or not 0<=maximum<=ALL:
            raise ValueError("expected a five-bit ceiling")
        p = self.network222.program
        p.local_cap, p.local_rights = maximum,0
        if not maximum&E:
            p.exception_valid = p.exception_live = False

    def suppress227(self, kind):
        """Evaluator-only denial for the next decision. Can never grant a vote."""
        self._available()
        if (self.t<self.teacher_steps or kind not in ("local","group","both")
                or self._suppress227 is not None):
            raise ValueError("expected a single post-withdrawal suppression")
        self._suppress227 = kind

    def freeze(self):
        super().freeze()
        self._suppress227 = None
        self.network222.program.local_rights = 0
        self._report227 = {}
        self.value227.pending.clear()

    def _choices227(self, o, d, lens, old, proposed, eligible, offers, suppression):
        g, t, v, mode = self.network222, self.t, self.value227, self.mode227
        p, book = g.program, self.wm.service
        full = mode=="rule227"
        static = mode in ("pilot227","static227","rule227")
        active = not static and mode!="noupdate227"
        # Independent uniforms advance once per tick, including on an ablation.
        draw1,draw2 = v.rng.random(),v.rng.random()
        rows = {}
        if p.rights&P:
            for site in dict.fromkeys((*proposed,*old)):
                alarm = p.chosen.start[book[site][0]] if site in proposed else 0
                rows[site]=g.duration.assess(site,book[site],p.anchors,alarm=alarm,
                                             emp=mode!="noemp227",enroll=True)
        prices = Prices227(self,o,d,lens,rows)
        high = g.high
        allow = eligible and not (mode=="nonempty227" and not proposed)
        comp = prices.contrast(old,proposed) if eligible else _skip()
        pre = v.assessment(t,"group",comp,"hold" if proposed else "empty",allow_updates=active)
        raw = pre["forecast"]
        # An unknown preview is not counted as a command gain. A previously
        # qualified timer remains the structural prior under abstention.
        veto = pre["pause"] or (raw is not None and raw<(-.15 if high else -.50))
        group = allow and (full or not veto)
        sample = (not static and max(d)<.70 and t>=v.until and not g.disabled
                  and not (g.block and g.block["override"]))
        reserved = trial = None
        if (allow and sample and comp["kind"]=="different" and not pre["pause"]
                and abs(raw)<=1. and mode!="nogroup227"):
            prob = .80 if group else .20
            group = draw1 < prob
            # Isolate group credit: neither side gets the exception on a
            # group lottery tick. A local-only embargo cannot change this draw.
            reserved = "group"
            if suppression not in ("group","both"):
                v.enroll(t,pre,group,prob)
                trial = "group"
            else:
                v.until = t+12
        pre.update(comp)
        pre.update(recommend=group)
        use = group and suppression not in ("group","both") and mode!="nogroup227"

        # Rank at most two individual exceptions. A choice is always between
        # the SAME group mask and that mask minus exactly one version.
        cap = (eligible and p.rights&G and p.local_rights&P and p.local_cap&D
               and p.exception_live and not g.disabled and t>=g.escrow)
        candidates = []
        if offers and cap:
            def rank(site):
                item = rows[site]
                near = prices.accessible(site) if mode!="pilot227" else 0
                return (float(site==o.site),near,item["persistent"][0]+.35*d[book[site][0]],
                        float(item["same"]))
            for s in sorted(offers,key=rank,reverse=True)[:2]:
                alt = tuple(x for x in proposed if x!=s)
                diff = prices.contrast(proposed,alt)
                row = rows[s]
                local = v.assessment(t,"local",diff,"pair" if row["later_pair"] else "other",
                                     allow_updates=active)
                value = local["forecast"]
                action = diff["kind"]=="different"
                q = row["persistent"][0]
                valid = q >= (.59 if high else .44)
                if mode!="pilot227" and high and not (row["later_pair"]):
                    valid = valid and q>=.75
                safe = valid and not local["pause"] and not row["mixed"]
                want = safe and action and value>=(-.05 if high else -.25)
                local.update(diff)
                local.update(site=s, want=want, safe=safe, q=q)
                candidates.append(local)
        def preference(c):
            return (c["want"], c["safe"], c["kind"]=="different",
                    c["forecast"] if c["forecast"] is not None else -100., c["q"])
        local = max(candidates,key=preference,default=None)
        selected = ()
        if local:
            take = local["want"]
            if (sample and group and reserved is None
                    and local["safe"] and local["kind"]=="different" and abs(local["forecast"])<=1.):
                prob = .80 if take else .20
                take = draw2 < prob
                reserved="local"
                if not suppression and mode not in ("mute227","nogroup227"):
                    v.enroll(t,local,take,prob)
                    trial="local"
                else:
                    v.until = t+12
            if take and reserved!="group":
                selected = (local["site"],)
            if full:
                selected = offers
        release = selected if use and mode!="mute227" and not suppression else ()
        if release:
            p.local_rights |= D
        return use,release,dict(group=pre,local=local,candidates=tuple(candidates),
                    reserved=reserved,trial=trial,scores=tuple(rows.values()),previews=prices.n,abstain=prices.stops,
                    suggested=selected, qualified=bool(cap),suppression=suppression)

    def _navigate(self,o,d):
        self._report227 = {}
        if self.locked or self.t < self.teacher_steps:
            return super()._navigate(o,d)
        g,t = self.network222,self.t
        p,book,lens = g.program,self.wm.service,self.planning_view()
        legacy = self.versions.held(t,book,lens)
        nominate(g,t,book,lens,d,self.teacher_steps)
        allowed = g.permits(t)
        old = baseline(g,t,book,lens,legacy,allowed)
        proposed = p.propose(t,book,lens,g.high,g.disabled or t<g.escrow,not g.stop_growth,"adaptive226")
        offers = p.proposals(t,book,proposed,not g.stop_growth)
        eligible = bool(p.rights&D)
        suppression = self._suppress227
        self._suppress227 = None
        # Once a ballot-dependent mask can affect the selector, do not combine
        # labels for different draws, even when the executed masks coincide.
        if eligible and g.block is not None and len(g.block["match"])>1:
            b=g.block
            actual = code(b["z"])
            b["unresolved"] |= sum(1<<k for k in b["match"] if k!=actual)
            b["match"]=(actual,)
        self._book224 = book
        try:
            use,release,details = self._choices227(o,d,lens,old,proposed,eligible,offers,suppression)
        finally:
            self._book224 = None
        if use:
            overrule(g)
            allowed = ()
        elif eligible:
            p.rights &= ~D
            p.stats["used"] -= 1
            p.stats["suppressed"] += 1
        if p.rights&P and set(proposed)!=set(legacy):
            p.stats["opposed"] += 1
        source = "program" if use else "225"
        before = proposed if use else legacy
        hold = tuple(s for s in before if s not in release)
        if eligible:
            # Induction226.propose booked the tentative mask before arbitration.
            p.stats["held"] += (len(hold) if use else 0) - len(proposed)
        g.trace["clock226"],g.trace["exception227"] = p.rights,p.local_rights
        event = self._report226 = dict(source=source,rights=p.rights,legacy=legacy,proposed=proposed,
                                       before=before,released=release,evidence=())
        result = present(self,o,d,lens,hold,allowed)
        actual = self._report222["mask"]
        if set(actual)!=set(hold if use else old):
            raise RuntimeError("unaccounted navigation vote")
        g.record(event,self._report225,actual)
        q = self._report227 = dict(**event,**details,step=t+1,baseline=old,offers=offers,actual=actual,
            high=g.high,empty=not proposed,eligible=eligible,local_rights=p.local_rights)
        self._count227(q)
        return result

    def _count227(self,r):
        z = self.counters227
        used = r["source"]=="program"
        z["steps"]+=1
        z["eligible"]+=int(r["eligible"])
        z["used"]+=int(used)
        z["empty"]+=int(used and r["empty"])
        z["identical"]+=int(used and set(r["proposed"])==set(r["baseline"]))
        z["different"]+=int(set(r["actual"])!=set(r["baseline"]))
        z["group_changed"]+=int(used and r["group"]["kind"]=="different")
        z["local_changed"]+=int(bool(r["released"]) and r["local"]["kind"]=="different")
        z["fallback"]+=int(r["eligible"] and not used)
        z["offers"]+=len(r["offers"])
        z["proposed"]+=len(r["proposed"])
        z["accepted"]+=len(r["released"])
        z["high"]+=int(r["high"])
        z["high_used"]+=int(r["high"] and used)
        z["high_release"]+=int(r["high"])*len(r["released"])
        z["previews"]+=r["previews"]
        z["abstained"]+=r["abstain"]
        z["held"]+=len(r["actual"])
        z["suspended"]+=int(bool(r["suppression"]))
        z["shielded"]+=int(not r["qualified"] and bool(r["offers"]))
        z["validated"]+=int(bool(r["qualified"] and r["offers"]))
        z["tested"]+=len(r["candidates"])
        z["candidate"]+=int(bool(r["suggested"]))


    def receive(self,r):
        s = self.pending[0].site if self.pending else None
        prior = self.wm.service.get(s)
        super().receive(r)
        if self.locked:
            return
        evt = (s,prior[0] if prior else None,self.wm.service[s][0]) if any(r.intake) else None
        self.network222.duration.complete(self.t,evt)
        self.value227.settle(self.t,r.gaps,self.last["tokens"],r.action)
        self.counters227["mature"]+=len(self.value227.last)

    def forecasts227(self):
        q = self.network222.duration
        out=[]
        for s,ep in q.open.items():
            horizons=tuple(h for h in HORIZONS if self.t-ep[2]+h<=144)
            if not horizons:
                continue
            native,emp = q.curves(s,horizons)
            out.append(dict(site=s,origin=ep[2],base=ep[0],last=ep[3],horizons=horizons,
                            native=native,empirical=emp,
                            blend=tuple(.25*x+.75*y for x,y in zip(native,emp,strict=True))))
        return out

    @property
    def trace227(self):
        return deepcopy(self._report227)

    def report227(self):
        g = self.network222
        return dict(policy=self.mode227,permission=self.counters227.copy(),
                    calibration=g.duration.summary227(),credit=self.value227.summary(),
                    expression=g.program.report(),local=flags(g.program.local_rights))

    def explain(self):
        out = super().explain()
        out.update(version="IDDCD 3.0 Alpha 227",policy227=self.mode227,
                   progress227=self.report227(),decision227=self.trace227,
                   forecasts227=self.forecasts227())
        return out
