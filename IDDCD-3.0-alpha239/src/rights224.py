"""Alpha 224. Five permissions, competing nomination policies and delayed credit.

Node scarcity, personal receipt induction and predicate validity remain in the
frozen 222/223 graph. The subject never imports a donor score or a world label.
"""
from collections import deque
from random import Random

from network222 import COST
from rights223 import Rights223, P, D, WINDOW, score, update, loss
from routes224 import contrasts
from value224 import LONG, POLICIES, Prospective224, logistic, code, settle_credit


def recent(p):
    """Personal, pre-nomination signed prediction gain over up to six receipts."""
    y = [v for x,v in list(p.history)[-6:]]
    return len(y), (1 if p.sign else -1)*(sum(y)-COST*len(y))/(len(y)+2.)


def neighbourhood(units, own, probes):
    """Return record masks for personal rules and for all *single* additions.

    Singleton equality is deliberately not enough to declare redundancy.
    """
    features = []
    for x in probes:
        a = [0.,0.]
        for w,p in own:
            if w > a[p.sign] and p.eligible(x):
                a[p.sign] = w
        features.append((x,*a))
    base = sum(1<<j for j,(_,a,b) in enumerate(features) if b-a>.06)
    votes, singles = {}, {}
    for w,p in units:
        v = tuple(w if p.eligible(x) else 0. for x,a,b in features)
        votes[p.uid] = v
        singles[p.uid] = sum(1<<j for j,(_,a,b) in enumerate(features)
            if (max(b,v[j])-a if p.sign else b-max(a,v[j])) > .06)
    pairs = {}
    for _,p in units:
        if not p.sign:
            continue
        for _,q in units:
            if q.sign:
                continue
            u,v = votes[p.uid],votes[q.uid]
            combined = sum(1<<j for j,(_,a,b) in enumerate(features)
                           if max(b,u[j])-max(a,v[j])>.06)
            pairs[p.uid,q.uid] = pairs[q.uid,p.uid] = combined
    return base,singles,pairs


def family_forecast(acc, operation, sign):
    # Predict a child's own later action credit from earlier, *completed* trials.
    return score(acc,("birth",operation,sign),10.)


def risk_reason(p,q,t):
    n,net = recent(p)
    if n >= 4 and net < -.045:
        return "prediction"
    if q["cool"] > t:
        return "return"
    return None


class Rights224(Rights223):
    def __init__(self, mode, stream):
        if mode not in POLICIES:
            raise ValueError("unknown value policy")
        # Keep measuring 223's child prediction signal, but do not let it
        # suspend G. A separate behavioral rule below manages future growth.
        super().__init__("nodevvalue223",stream)
        self.policy224 = mode
        self.selector = Random("IDDCD224/slate/"+str(stream))
        self.forecaster = Prospective224()
        self.future = {}
        self.choices = {}
        self.complements = {}
        self.delayed = deque()
        self.matured224 = None
        self.late_history = deque(maxlen=6)
        self.shortlist = None
        self.counts224 = dict.fromkeys((
            "screens","danger","cooling","veto_available","veto_considered","veto_chosen",
            "meta_updates","meta_changed","previews","abstained","different_views","joined_views",
            "class_reduced","class_all","verified_diff","certified_same","unknown","credited",
            "delayed","late_canceled","rescued","slow_retired","growth_records","growth_action",
            "growth_halts","birth_trials","birth_positive","lag_review","lag_holds","late_zero",
            "risk_windows","pair_grades","unseen_pair","formed_pairs"),0)
        self.birth_eval = [0,0.,0.,0.]
        self.forecast_eval = [0,0.,0.,0,0.,0.]

    def _add(self,t,src,sign,clauses,kind,parents=()):
        p = super()._add(t,src,sign,clauses,kind,parents)
        if p is None:
            return None
        self.profile[p.uid].update(
            proven=0, unchanged=0, unclear=0, long_runs=0, positive=0,
            prebirth=family_forecast(self.future,kind,sign) if parents and src else None,
            pretested=False, impact=0., support=0., confirmed=0, cool=0,
            reviews=0, observed=0, last_long=None)
        return p

    def _remove(self,t,unit):
        self.future.pop(("id",unit.uid),None)
        for pair in tuple(self.complements):
            if unit.uid in pair:
                del self.complements[pair]
        super()._remove(t,unit)

    @property
    def behavioral(self):
        return self.policy224 not in ("predict224","fixedprob224")

    @property
    def feedback_long(self):
        return self.behavioral and self.policy224 != "short224"

    def _merit(self,p,high):
        q = self.profile[p.uid]
        reliability = q["net"]/(q["examples"]+5.)
        _,local = recent(p)
        key = self._family(p,high)
        def value(book):
            return .65*score(book,("id",p.uid),6.) + .35*score(book,key,12.)
        u = value(self.scores) if self.behavioral else 0.
        if self.feedback_long:
            u = .45*u + .55*value(self.future)
        trust = .80*reliability + .35*local + .65*(p.margin-.1)
        return trust + 5.*u - .03*(sum(map(len,p.clauses))-1)

    def _offers(self,t,book,lens,high):
        self.shortlist = None
        others,own = [],[]
        for uid,p in self.nodes.items():
            if not (self.rights[uid]&P and self.profile[uid]["cap"]&D):
                continue
            if p.source:
                self.counts224["screens"] += 1
                flag = risk_reason(p,self.profile[uid],t)
                if flag:
                    self.counts224["cooling" if flag=="return" else "danger"] += 1
                    if self.policy224 != "norisk224":
                        continue
            (others if p.source else own).append((max(.01,p.margin),p))
        if not others:
            return []
        probes = [self.memory.encode(t,e) for s,e in book.items()
                  if s not in lens and e[2]+1<t]
        base,single,pair = neighbourhood(others,own,probes)
        merit = {p.uid:self._merit(p,high) for w,p in others}
        primary,latent = {},[]
        self.meter["matches"] += len(others)
        peers = tuple(p for w,p in others)
        for p in peers:
            i = p.uid
            if single[i] == base:
                latent.append(i)
                self.meter["no_increment"] += 1
                continue
            key = (p.sign,single[i],tuple(pair[i,q.uid] for q in peers if p.sign != q.sign))
            candidate = (merit[i],-i,single[i]^base)
            if key not in primary or candidate > primary[key]:
                primary[key] = candidate
        regular = sorted(primary.values(), reverse=True)
        self.meter["duplicates"] += len(others)-len(latent)-len(primary)
        self.meter["context_rescued"] += len(primary)-len({k[:2] for k in primary})
        if not regular:
            return []
        best = regular[:2]
        hidden = []
        for v,negative_id,diff in regular:
            i = -negative_id
            for j in latent:
                if (i,j) not in pair or pair[i,j] == single[i]:
                    continue
                # A vote which only limits another vote. Keep the contrast to
                # that vote separately from the singleton contrast (= zero).
                effect = pair[i,j]^single[i]
                hidden.append((v + .5*merit[j] + .04*effect.bit_count()/diff.bit_count(),
                               (v,-i,diff),(merit[j],-j,0),effect))
        self.counts224["veto_available"] += len(hidden)
        selected = None
        if hidden and self.policy224 != "noveto224":
            self.counts224["veto_considered"] += 1
            _,leader,reserve,changed = max(hidden)
            bucket = ("guard",high)
            value = score(self.choices,bucket,12.)
            probability = .5
            if self.feedback_long and self.policy224 != "fixed224":
                probability = .20+.60*logistic(35.*value)
            draw = self.selector.random()
            protect = draw < probability
            if protect:
                best = [leader,reserve]
                self.counts224["veto_chosen"] += 1
            self.counts224["meta_changed"] += int(protect != (draw < .5))
            selected = (bucket,probability,draw,protect,-leader[1],-reserve[1],changed)
        self.shortlist = selected
        return best

    def _open(self,t,gaps,offers):
        ids = tuple(-x[1] for x in offers)
        high = max(gaps)>=.55
        nodes = tuple(self.nodes[i] for i in ids)
        groups = tuple(self._family(p,high) for p in nodes)
        joint = None
        guard = bool(self.shortlist and self.shortlist[3])
        effect = 0.
        if len(ids)==2:
            joint = ("duo",guard,nodes[0].sign==nodes[1].sign,bool(offers[0][2]&offers[1][2]))
            if self.behavioral and self.policy224 != "nopair224":
                effect = score(self.scores,joint,30.)
                if self.feedback_long:
                    effect = .45*effect+.55*score(self.future,joint,30.)
            self.meter["pairs"] += 1
            self.counts224["formed_pairs"] += int(effect != 0)
        p = tuple(.15+.65*logistic(-.95+3.*v+3.*effect) for v,i,r in offers)
        if self.policy224 == "fixedprob224":
            p = (.4,)*len(ids)
        draws = tuple(self.rng.random() for _ in ids)
        bits = tuple(x<y for x,y in zip(draws,p,strict=True))
        if self.force is not None:
            if type(self.force) is not tuple or len(self.force)!=len(bits) or any(
                    type(z) is not bool for z in self.force):
                raise ValueError("invalid forced assignment")
            bits = self.force
        for uid,z in zip(ids,bits,strict=True):
            q = self.profile[uid]
            q["trials"] += 1
            q["admits"] += int(z)
        young = tuple((p.operation,p.sign,p.parents,self.profile[p.uid]["prebirth"]) for p in nodes)
        risky = tuple(risk_reason(p,self.profile[p.uid],t) for p in nodes)
        self.counts224["risk_windows"] += int(any(risky))
        forecast,late = self.forecaster.forecast
        self.opened = dict(start=t+1, ids=ids, groups=groups, joint=joint, guard=guard,
            diff=tuple(x[2] for x in offers), p=p, z=bits, draws=draws, slate=self.shortlist,
            young=young,risk=risky,origin=loss(gaps),anchor=forecast,late=late,
            override=self.force is not None)
        self.block = dict(self.opened,total=0.,n=0,match=tuple(range(1<<len(ids))),
                          diverged=0,unresolved=0)
        self.meter["starts"] += 1
        self.meter["slot_trials"] += len(ids)
        self.meter["slot_allow"] += sum(bits)
        self.meter["no_decision"] += int(not any(bits))
        self.meter["rejected"] += len(ids)-sum(bits)

    def prepare(self,t,book,lens,gaps,cut):
        self.matured224 = None
        self.shortlist = None
        self.forecaster.observe(t,gaps)
        super().prepare(t,book,lens,gaps,cut)
        self.trace["queue"] = len(self.delayed)

    def _score(self,b,t,late):
        scores = self.future if late else self.scores
        stats = self.counts224
        developmental = {}
        for j,(i,f,v) in enumerate(zip(b["ids"],b["groups"],b["credit"],strict=True)):
            update(scores,f,v)
            if late and b["young"][j][2]:
                how,sign,parents,estimate = b["young"][j]
                update(scores,("birth",how,sign),v)
                for uid in parents:
                    if uid in self.nodes:
                        developmental.setdefault(uid,[]).append((v,b["action"][j]))
            if i not in self.nodes:
                if late:
                    stats["slow_retired"] += 1
                else:
                    self.meter["retired_credit"] += 1
                continue
            key = ("id",i)
            update(scores,key,v)
            q = self.profile[i]
            if not late:
                q["last_effect"] = v
                label = b["action"][j]
                q["proven" if label else "unchanged" if label==0 else "unclear"] += 1
                if b["guard"]:
                    q["reviews"] += 1
                continue
            q["long_runs"] += 1
            q["last_long"] = v
            q["positive"] += int(v>0.)
            q["observed"] += int(b["action"][j]==1)
            if q["prebirth"] is not None and not q["pretested"]:
                forecast = q["prebirth"]
                q["pretested"] = True
                stats["birth_trials"] += 1
                stats["birth_positive"] += int(forecast>0.)
                self.birth_eval[0] += 1
                self.birth_eval[1] += (v-forecast)**2
                self.birth_eval[2] += v*v
                self.birth_eval[3] += abs(forecast)
            # A suspension is reversible. The evidence ceiling and personal
            # receipt ledger are unaffected. No current block is rewritten.
            if self.feedback_long and b["action"][j]==1 and scores[key][0] >= 2.7:
                stats["lag_review"] += 1
                if (self.policy224 != "norisk224" and score(scores,key,6.)<-.024
                        and t>=q["cool"]):
                    q["cool"] = t+48
                    stats["lag_holds"] += 1
                    self.public_log.append((t,i,"pause_nomination",q["cool"]))
        if b["synergy"] is not None:
            update(scores,b["joint"],b["synergy"])
            if not late:
                self.meter["paired_complete"] += 1
        if late:
            if b["guard"] and all(i in self.nodes for i in b["ids"]):
                count,team,cross,seen = self.complements.get(b["ids"],(0.,0.,0.,0))
                ids = b["support_set"]
                both = (int(3 in ids)-int(0 in ids))*(b["anchor"]-b["mean"])/b["mass"]
                self.complements[b["ids"]] = (
                    .95*count+1., .95*team+both, .95*cross+b["synergy"],
                    seen+int(b["action"][1]==1))
                stats["pair_grades"] += 1
            for uid,values in developmental.items():
                # One update per parent per matured window, no multiplication
                # of the same return by the number of descendants.
                q = self.profile[uid]
                witness = any(e==1 for x,e in values)
                stats["growth_records"] += 1
                stats["growth_action"] += int(witness)
                # Accumulate every assignment. Selecting only action-changing
                # rows here would condition the score on a post-treatment event.
                q["impact"] = .95*q["impact"]+sum(v for v,e in values)/len(values)
                q["support"] = .95*q["support"]+1.
                q["confirmed"] += int(witness)
                if (self.feedback_long and self.policy224 != "nograde224"
                        and witness and q["support"]>=2.7 and q["impact"]<-.16 and t>=q["rest"]):
                    q["rest"] = t+96
                    q["impact"] = q["support"] = 0.
                    q["confirmed"] = 0
                    stats["growth_halts"] += 1
                    self.meter["development_stops"] += 1
                    self.public_log.append((t,uid,"pause_development",q["rest"]))
            if b["slate"]:
                k,p,_,z,*_ = b["slate"]
                # A second, independent treatment: choose which shortlist to test.
                update(self.choices,k,(b["anchor"]-b["mean"])*(1./p if z else -1./(1.-p)))
                stats["meta_updates"] += 1

    def _finish(self,b,t,late):
        actual = b["total"]/b["n"]
        anchor = b["late"] if late else b["anchor"]
        match = b["match"] if self.policy224 != "raw224" else (code(b["z"]),)
        evidence = dict(b, **settle_credit(b["p"],match,anchor,actual))
        evidence["action"] = contrasts(b)
        evidence["support_set"] = match
        if b["override"]:
            evidence["credit"] = evidence["synergy"] = None
            return evidence
        j = 3 if late else 0
        self.forecast_eval[j] += 1
        self.forecast_eval[j+1] += (actual-anchor)**2
        self.forecast_eval[j+2] += (actual-b["origin"])**2
        self._score(evidence,t,late)
        stats = self.counts224
        if late:
            stats["delayed"] += 1
            stats["late_zero"] += int(not any(evidence["credit"]))
        else:
            stats["class_reduced"] += int(len(match)>1)
            stats["class_all"] += int(len(match)==1<<len(b["ids"]))
            stats["credited"] += len(b["ids"])
            stats["verified_diff"] += evidence["action"].count(1)
            stats["certified_same"] += evidence["action"].count(0)
            stats["unknown"] += evidence["action"].count(None)
            if b["guard"]:
                stats["rescued"] += int(evidence["action"][1]==1)
                stats["unseen_pair"] += int(evidence["action"][1] is None)
        return evidence

    def settle(self,t,gaps):
        self.matured224 = self.last_settlement = None
        v = loss(gaps)
        for b in self.delayed:
            if b["start"]+b["n"] != t:
                raise RuntimeError("misaligned long-term credit")
            b["total"] += v
            b["n"] += 1
        if self.delayed and self.delayed[0]["n"] == LONG:
            mature = self.delayed.popleft()
            self.matured224 = self._finish(mature,t,True)
            self.late_history.append(self.matured224)
        b = self.block
        if b is None:
            return
        if b["start"]+b["n"] != t:
            raise RuntimeError("misaligned short-term credit")
        b["total"] += v
        b["n"] += 1
        if b["n"] == WINDOW:
            self.last_settlement = self._finish(b,t,False)
            self.recent_settlements.append(self.last_settlement)
            self.meter["complete"] += 1
            self.delayed.append(b)
            self.block = None
        if len(self.delayed)>3:
            raise RuntimeError("unbounded delayed queue")

    def cancel224(self):
        self.counts224["late_canceled"] += len(self.delayed)
        self.delayed.clear()
        self.matured224 = None

    def summary(self):
        out = super().summary()
        out.update(self.counts224, pending48=len(self.delayed), long_cells=len(self.future),
                   choice_cells=len(self.choices), pair_cells=len(self.complements),
                   birth_metrics=tuple(self.birth_eval),
                   control_metrics=tuple(self.forecast_eval))
        return out
