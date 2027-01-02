"""IDDCD 3.0 Alpha 239. Selective restriction of a learned action permission.

Public ports see one current observation and one real receipt. Alternatives
are forecasts in the learned map. The actor receives no scores for other arms.
"""
from copy import deepcopy
from mind227 import Individual227
from choice228 import options,compare,final_mask,MODES
from forecast229 import Calibration229
from guard230 import restricted230,support230
from inherit231 import Returns231
from prior231 import SCOPE231
from nodes232 import Cells232,pattern
from budget233 import Budget233
from words234 import packet
from world235 import Projection235,KINDS,known_plans
from social236 import Hearing236
from rights223 import D

class Individual239(Individual227):
    """Research controller. Day-to-day CLI / Live remain observational by default."""
    def __init__(self,seed=714,mode="adaptive239",*,stream=None,teacher_steps=1024,
                 world_kind=None,**kw):
        self.configure239(mode,world_kind)
        super().__init__(seed,mode="rule227",stream=stream,teacher_steps=teacher_steps,**kw)

    def configure239(self,mode,world_kind=None):
        # Researchers may share an identical pre-treatment prefix. A switch
        # after scored deployment starts would contaminate the comparison.
        if hasattr(self,"teacher_steps") and (self.t>self.teacher_steps or self.locked
                            or self.pending is not None or self._report239.get("scheduled")):
            raise RuntimeError("only a detached prefix can be assigned")
        cfg=options(mode)
        if (getattr(self,"t",0)>0 and cfg["filter"]!=self.settings239["filter"]):
            raise RuntimeError("different scope features require a fresh demonstration history")
        if world_kind is not None:
            if world_kind not in KINDS:
                raise ValueError("invalid projection")
            cfg["dual"]=world_kind=="dual"
        self.mode239=mode
        self.settings239=cfg

    def _reset222(self):
        super()._reset222()
        self.cal229=Calibration229()
        self.return231=Returns231()
        self.cells232=Cells232()
        self.cost233=Budget233()
        self.dialogue236=Hearing236()
        self._report239={}
        self._once239=False
        self.counters239=dict.fromkeys(("steps","eligible","eligible_local","budget",
            "unknown","local","group","denied","possible","objection","speculation",
            "urgent","changed","forced","high_changed","risk","no_command",
            "scoped","would_change","roles_checked","effective","probe_after_change","reused","prefilter","scenarios"),0)

    def freeze(self):
        super().freeze()
        self._once239=False
        self._report239={}
        self.cal229.jobs.clear()
        self.dialogue236.active.clear()

    def force_rule_once(self):
        """Scoring-only intervention: keep this history's own full rule for ONE turn."""
        self._available()
        if self.t<self.teacher_steps or self._once239 or self._suppress227:
            raise ValueError("one post-withdrawal intervention at a time")
        self._once239=True

    def suppress227(self,kind):
        if self._once239:
            raise ValueError("conflicting interventions")
        return super().suppress227(kind)

    def question239(self):
        """Public inquiry, no hidden observation. At most four calls per 32 steps."""
        self._available()
        h=self.dialogue236
        if (not self.settings239["peer"] or self.t<self.teacher_steps or
            not h.free(self.t) or self.network222.disabled):
            return None
        book=self.wm.service
        q=self._report227
        # Previous offers remain possible questions only if their versions
        # have not already been freshly measured.
        offers=q.get("offers",())
        sites=tuple(dict.fromkeys((*offers,*q.get("proposed",()),*q.get("baseline",()))))
        for s in sites:
            if s in book and s not in h.active and book[s][2]+1<self.t:
                return (s,book[s][2]+1,book[s][0])
        return None

    def hear239(self,question,sequence,text,decoder):
        """Convenience entry for a trusted local callback, never serialized."""
        commitment,claim=packet(text,decoder)
        self.accept239(question,sequence,commitment,claim)

    def accept239(self,question,sequence,commitment,claim):
        """Data-only B port. Use an external sandbox for an untrusted decoder."""
        if question is None or type(question) is not tuple or question!=self.question239():
            raise ValueError("unsolicited testimony")
        self.dialogue236.accept(self.t,self.wm.service,*question,sequence,commitment,claim)

    def _navigate(self,o,d):
        self._report239={}
        command=super()._navigate(o,d)
        actual=self._report222.get("mask",())
        if not self._report239:
            self._report239=dict(step=self.t+1,reason="frozen" if self.locked else "prefix",
                                 rule=actual,scheduled=False)
        self._report239.update(actual=actual)
        self._once239=False
        return command

    def _choices227(self,o,d,lens,old,proposed,eligible,offers,suppression):
        use,release,details=super()._choices227(o,d,lens,old,proposed,eligible,offers,suppression)
        ref=final_mask(proposed,release) if use else tuple(old)
        g,t,cfg=self.network222,self.t,self.settings239
        p,book=g.program,self.wm.service
        z=self.counters239
        forced=self._once239 or self.mode239=="reference239"
        info=self._report239=dict(step=t+1,rule=ref,reason="reference",scheduled=False,
                  forced=forced,high=g.high,choice="reference")
        z["steps"]+=1
        z["eligible"]+=int(use)
        z["eligible_local"]+=int(bool(release))
        z["forced"]+=int(forced)
        if not use or suppression or g.disabled or t<g.escrow:
            info["reason"]="prior_gate"
            return use,release,details

        scope=self.return231.scope(t,SCOPE231) if cfg["filter"] else 31
        rows={r["version"][0]:r for r in details["scores"]}
        spoken=self.dialogue236.estimates(t,book,cfg["trust"]) if cfg["peer"] and self.dialogue236.active else {}
        if spoken and any(s in rows for s in spoken):
            self.dialogue236.stats["informative"]+=1
        if cfg["cells"]:
            for site,row in rows.items():
                key=pattern(t,site,book[site],p.anchors.modal.get(site),scope)
                val,delegated,m=self.cells232.consult(key)
                row.update(personal=val,delegate=delegated,authority=m)
        info.update(scope=scope,peer=tuple(spoken.items()))
        local=restricted230(rows,release,scope,book,g.high,cfg,spoken)
        scoped=tuple(s for s in release if (scope>>book[s][0])&1)
        z["scoped"]+=int(scoped!=release)
        if cfg["scope_only"]:
            if scoped!=release:
                z["would_change"]+=1
                if not forced:
                    info.update(reason="scope_only",choice="local")
                    z["local"]+=1
                    z["changed"]+=1
                    if not scoped:p.local_rights&=~D
                    return True,scoped,details
            return use,release,details
        candidate={}
        if local!=release and cfg["local"]:
            candidate["local"]=final_mask(proposed,local)
        if cfg["group"] and set(ref)!=set(old) and (
            "local" not in candidate or set(candidate["local"])!=set(old)):
            candidate["group"]=tuple(old)
        if not candidate:
            info["reason"]="identical"
            return use,release,details
        z["possible"]+=1
        z["urgent"]+=int(g.high)
        z["objection"]+=int("local" in candidate)
        table=known_plans(details,old,proposed)
        base_key=frozenset(ref)
        if base_key in table:
            for name,mask in tuple(candidate.items()):
                k=frozenset(mask)
                if (table[base_key] is None or k in table and
                    (table[k] is None or table[k][0]==table[base_key][0])):
                    del candidate[name]
            if not candidate:
                z["prefilter"]+=1
                info["reason"]="same_or_unavailable"
                return use,release,details
        if not self.cost233.acquire(t,1+len(candidate),cfg["budget"]):
            z["budget"]+=1
            info["reason"]="budget"
            return use,release,details
        model=Projection235(self,o,d,lens,rows,spoken,cfg)
        plans={name:model.run(sites,table) for name,sites in (("reference",ref),*candidate.items())}
        z["reused"]+=model.reuse
        z["scenarios"]+=len(model.hypotheses)+1
        self.cost233.stopped+=sum(plan is None for plan in plans.values())
        self.cost233.reads+=sum(len(x) for x in model.active_paths.values())
        info.update(plans=plans,alternatives=candidate,comparisons={})
        reference=plans["reference"]
        if not reference:
            z["unknown"]+=1
            info["reason"]="no_preview"
            return use,release,details
        winner="reference"
        best=0.
        for which in candidate:
            forecast=plans[which]
            support=support230(rows.get(reference["site"]))
            test=compare(reference,forecast,kind=which,high=g.high,supported=support,settings=cfg)
            if test is None:
                z["no_command"]+=1
                continue
            info["comparisons"][which]=test
            z["risk"]+=int(test["why"]!="gain")
            z["speculation"]+=int(test["point"]>test["margin"] and not test["permit"])
            gain=test["floor" if cfg["enforce"] else "point"]-test["margin"]
            if test["permit"] and gain>best:
                winner,best=which,gain
        info["intent"]=winner
        if not info["comparisons"]:
            info["reason"]="no_contrast"
            return use,release,details
        z["roles_checked"]+=1
        z["would_change"]+=int(winner!="reference")
        if forced:winner="reference"
        selected=plans[winner]
        info["scheduled"]=self.cal229.prepare(t,selected["key"],selected["forecasts"])
        info["choice"]=winner
        if winner=="reference":
            info["reason"]="forced" if forced else "limited"
            z["denied"]+=1
            return use,release,details
        z["changed"]+=1
        z["high_changed"]+=int(g.high)
        z[winner]+=1
        info["reason"]="narrow" if winner=="local" else "fallback"
        if winner=="group" or not local:p.local_rights&=~D
        return (False,(),details) if winner=="group" else (True,local,details)

    def receive(self,r):
        site=self.pending[0].site if self.pending else None
        record=self.wm.service.get(site)
        modal=self.network222.program.anchors.modal.get(site)
        super().receive(r)
        if self.locked:return
        t=self.t
        self.cal229.settle(t,max(r.gaps)>=.75)
        self.cells232.expire(t)
        claim_site=new=None
        if any(r.intake):
            claim_site=site
            new=self.wm.service[site][0]
            old=record[0] if record else None
            if old is not None and not self.network222.stop_growth:
                # Same factual prefix for every ablation. Its outcomes cannot
                # change the labels of earlier deliberations retroactively.
                scope=self.return231.scope(t-1,SCOPE231) if self.settings239["filter"] else 31
                self.cells232.learn(t,pattern(t-1,site,record,modal,scope),int(new==old))
            if self.settings239["filter"]:
                self.return231.receive(t,site,old,new,modal)
        self.dialogue236.grade(t,claim_site,new)
        q=self._report239
        if q.get("comparisons"):
            expected=q["plans"][q["choice"]]["cmd"]
            # -1 means the unresolved LOCAL class. A measurement (6)
            # certifies the class but delivers no supply on the present turn.
            q["verified_command"]=r.action==expected or (expected==-1 and r.action in (4,5,6))
            if q.get("choice")!="reference":
                self.counters239["effective"]+=int(q["verified_command"])
                self.counters239["probe_after_change"]+=int(r.action==6)

    @property
    def trace239(self):
        return deepcopy(self._report239)

    def report239(self):
        return dict(policy=self.mode239,projection="dual" if self.settings239["dual"] else "single",
             counters=dict(self.counters239),calibration=self.cal229.summary(),growth=self.cells232.report(),
             cost=self.cost233.summary(),dialogue=self.dialogue236.summary())

    def explain(self):
        out=super().explain()
        out.update(version="IDDCD 3.0 Alpha 239",decision239=self.trace239,progress239=self.report239())
        return out
