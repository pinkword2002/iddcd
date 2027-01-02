"""IDDCD 3.0 Alpha 223. Authority over an existing, bounded 222 rule graph.

The subject observes only personal receipts. Proposals never write factual memory.
A randomized offer estimates the effect of temporary permission, not the value
of a hidden station label. Paired worlds are reserved for the evaluator.
"""
from collections import deque
from math import exp
from random import Random

from network222 import Network222, covers, HORIZON, COST

E, A, P, D, G = 1, 2, 4, 8, 16
BITS = (E,A,P,D,G)
NAMES = ("exist","activate","propose","decide","develop")
ALL = sum(BITS)
WINDOW = 12
VARIANTS = ("adaptive223","sham223","reverse223","nogrowth223","noeffect223",
            "nointeraction223","duplicates223","open223","unshielded223",
            "flat223","native223","nodevvalue223","child223")
STAT = ("added","external_births","personal_births","removals",
        "development_blocked","development_checks","development_help","development_harm",
        "development_stops","sleep","proposal_checks","proposal_wins","proposal_losses",
        "duplicates","withheld","starts","pairs","complete","paired_complete",
        "rejected","slot_trials","slot_allow","no_decision","gated_steps","guarded_steps",
        "eligible_proposals","active","decision_nodes",
        "development_nodes","kept","canceled",
        "develop_only","retired_credit","matches","no_increment","context_rescued")


def loss(gaps):
    """Need burden. Costs already charged to the five gaps are not charged twice."""
    top=max(gaps)
    return .25*sum(gaps)/5 + .35*top + .30*(top>=.75) + .10*(top>=1.)


def gain(y,hold):
    """Relative gain versus the opposite record prediction, only after measurement."""
    return y-COST if hold else COST-y


def ht(reduction,bits,prob):
    """Marginal randomized intent-to-treat scores and a two-node interaction.

    At most two independent assignments. No clipping in these estimating equations.
    """
    if not (1<=len(bits)==len(prob)<=2):
        raise ValueError("wrong number of assignments")
    w=[]
    for z,p in zip(bits,prob,strict=True):
        if type(z) is not bool or not .15<=p<=.80:
            raise ValueError("invalid propensity")
        w.append(1./p if z else -1./(1.-p))
    return tuple(reduction*x for x in w), (reduction*w[0]*w[1] if len(w)==2 else None)


def update(acc,key,y):
    n,total=acc.get(key,(0.,0.))
    acc[key]=(.93*n+1.,.93*total+y)


def score(acc,key,prior):
    n,v=acc.get(key,(0.,0.))
    return v/(n+prior)


def flags(mask):
    return {k: bool(mask&b) for b,k in zip(BITS,NAMES)}


class Rights223(Network222):
    def __init__(self,variant,stream):
        if variant not in VARIANTS:
            raise ValueError("unknown authority policy")
        # Max over same-sign alternatives. The same observation earns no vote bonus.
        super().__init__("solo222")
        self.variant=variant
        self.rng=Random("IDDCD223/rights/"+str(stream))
        self.now=0
        self.stop_growth=variant=="nogrowth223"
        self.profile={}
        self.scores={}
        self.meter=dict.fromkeys(STAT,0)
        self.block=None
        self.trace={}
        self.rights={}
        self.last_settlement=None
        self.recent_settlements=deque(maxlen=12)
        self.public_log=deque(maxlen=96)
        self.opened=None
        self.force=None

    def _add(self,t,src,sign,clauses,kind,parents=()):
        if parents and any(uid not in self.nodes or not self.develop(uid,t) for uid in parents):
            self.meter["development_blocked"]+=1
            return None
        p=super()._add(t,src,sign,clauses,kind,parents)
        if p is None:
            return
        self.profile[p.uid]=dict(cap=ALL,sleep=0,rest=0,examples=0.,net=0.,children=0.,
            legacy=0.,born_from=tuple((i,self.nodes[i].sign,self.nodes[i].clauses) for i in parents),
            how=kind,trials=0,admits=0,last_effect=None)
        if self.variant=="child223" and src and not parents:
            self.profile[p.uid]["cap"] &= ~D
        self.meter["added"]+=1
        if parents:
            self.meter["external_births" if src else "personal_births"]+=1
        self.public_log.append((t,p.uid,"admit",parents))
        return p

    def _remove(self,t,unit):
        self.public_log.append((t,unit.uid,"remove",unit.source))
        self.profile.pop(unit.uid)
        self.scores.pop(("id",unit.uid),None)
        self.rights.pop(unit.uid,None)
        self.meter["removals"]+=1
        super()._remove(t,unit)

    def restrict(self,uid,maximum):
        """An optional manual ceiling, for interventions. A grant cannot be forged."""
        if type(maximum) is not int or not 0<=maximum<=ALL:
            raise ValueError("expected five-bit ceiling")
        p=self.nodes[uid]
        if not maximum&E:
            self._remove(self.now,p)
        else:
            self.profile[uid]["cap"]=maximum
            self.public_log.append((self.now,uid,"ceiling",maximum))

    def develop(self,uid,t):
        q=self.profile[uid]
        return bool(q["cap"]&G and t>=q["rest"] and
                    not (self.nodes[uid].source and self.stop_growth))

    def _differentiate(self,t,group):
        valid=[p for p in group if self.develop(p.uid,t)]
        self.meter["development_blocked"]+=len(group)-len(valid)
        super()._differentiate(t,valid)

    def _fuse(self,t,group):
        super()._fuse(t,[p for p in group if self.develop(p.uid,t)])

    def advance(self,t,old=None,new=None):
        self.now=t
        super().advance(t,old,new)

    def feedback(self,t,site,old,new,feature,predicted):
        # Score a pre-existing proposal before letting the receipt update its rule.
        # Records are conditionally observed. This is not an action-value estimate.
        if feature is not None and old is not None:
            y=int(old!=new)
            dev={}
            for p in self.nodes.values():
                if p.born>=t or not covers(p.clauses,feature):
                    continue
                q=self.profile[p.uid]
                mask=self.rights.get(p.uid,0)
                if mask&P and p.eligible(feature):
                    z=gain(y,p.sign)
                    q["examples"]=.90*q["examples"]+1
                    q["net"]=.90*q["net"]+z
                    self.meter["proposal_checks"]+=1
                    self.meter["proposal_wins" if z>0 else "proposal_losses"]+=1
                # Future value of a split/fusion as a predictor. Compare to its
                # fixed parent on the child's support, including a keep fallback.
                for uid,sign,condition in q["born_from"]:
                    if uid not in self.profile:
                        continue
                    parent=sign if covers(condition,feature) else 0
                    delta=(COST if parent else y)-(COST if p.sign else y)
                    dev.setdefault(uid,[]).append(delta)
            for uid,changes in dev.items():
                # One personal measurement per parent, however many descendants.
                q=self.profile[uid]
                v=sum(changes)/len(changes)
                q["children"]=.95*q["children"]+1
                q["legacy"]=.95*q["legacy"]+v
                self.meter["development_checks"]+=1
                if v:
                    self.meter["development_help" if v>0 else "development_harm"]+=1
                if (self.variant!="nodevvalue223" and q["children"]>=5 and
                        q["legacy"]<-.85 and t>=q["rest"]):
                    self.meter["development_stops"]+=1
                    q["rest"]=t+96
                    q["children"]=q["legacy"]=0.
                    self.public_log.append((t,uid,"rest_development",q["rest"]))
        super().feedback(t,site,old,new,feature,predicted)

    def _masks(self,t,awake):
        out={}
        for uid,p in self.nodes.items():
            q=self.profile[uid]
            cap=q["cap"]
            m=E|(G if self.develop(uid,t) else 0)
            if awake and cap&A and t>=q["sleep"]:
                m|=A
                if cap&P and p.live:
                    m|=P
            out[uid]=m
        return out

    def _family(self,p,high):
        return ("role",p.operation,p.sign,high)

    def _merit(self,p,high):
        q=self.profile[p.uid]
        reliability=q["net"]/(q["examples"]+5.)
        utility=0.
        if self.variant!="noeffect223":
            own=score(self.scores,("id",p.uid),6.)
            group=score(self.scores,self._family(p,high),12.)
            # Pooling for a policy heuristic. An individual's window is included
            # in its group, not treated as a second independent observation.
            utility=.65*own+.35*group
        return (1.1*reliability+.6*(p.margin-.1)+3.0*utility
                -.03*(sum(map(len,p.clauses))-1))

    @staticmethod
    def _pair_key(member,candidates,features):
        # Two singletons can flip the same sites but yield different joint votes.
        # Compare each against every available opponent, not only the top two.
        w,p=member
        result=[]
        for v,q in candidates:
            if p.sign==q.sign:
                continue
            bits=0
            for j,(x,a,b) in enumerate(features):
                y=w if p.eligible(x) else 0.
                z=v if q.eligible(x) else 0.
                low,high=(z,y) if p.sign else (y,z)
                if max(b,high)-max(a,low)>.06:
                    bits|=1<<j
            result.append(bits)
        return tuple(result)

    def _offers(self,t,book,lens,high):
        """Compute each external node's one-node counterfactual on current records."""
        own=[]
        others=[]
        for uid,p in self.nodes.items():
            if self.rights[uid]&P and self.profile[uid]["cap"]&D:
                (others if p.source else own).append((max(.01,p.margin),p))
        if not others:
            return []
        features=[]
        for site,entry in book.items():
            if site in lens or entry[2]+1>=t:
                continue
            x=self.memory.encode(t,entry)
            scores=[0.,0.]
            for w,p in own:
                if w>scores[p.sign] and p.eligible(x):
                    scores[p.sign]=w
            features.append((x,*scores))
        changes={}
        for w,p in others:
            touched=0
            for j,(x,a,b) in enumerate(features):
                if (b-a>.06)==bool(p.sign):
                    continue
                new=(max(b,w)-a>.06) if p.sign else (b-max(a,w)>.06)
                if new==bool(p.sign) and p.eligible(x):
                    touched|=1<<j
            self.meter["matches"]+=1
            if not touched:
                self.meter["no_increment"]+=1
                continue
            changes.setdefault((p.sign,touched),[]).append((w,p))
        result=[]
        for (sign,touched),group in changes.items():
            best={}
            for member in group:
                w,p=member
                if self.variant=="duplicates223":
                    key=p.uid
                else:
                    key=self._pair_key(member,others,features) if len(group)>1 else ()
                candidate=(self._merit(p,high),-p.uid,touched)
                if key not in best or candidate>best[key]:
                    best[key]=candidate
            self.meter["duplicates"]+=len(group)-len(best)
            if self.variant!="duplicates223":
                self.meter["context_rescued"]+=len(best)-1
            result.extend(best.values())
        return sorted(result,reverse=True)[:2]

    def _open(self,t,gaps,offers):
        nodes=[self.nodes[-i] for _,i,_ in offers]
        ids=tuple(p.uid for p in nodes)
        high=max(gaps)>=.55
        groups=tuple(self._family(p,high) for p in nodes)
        joint=None
        tweak=0.
        if len(ids)==2:
            joint=("pair",int(nodes[0].sign==nodes[1].sign),bool(offers[0][2]&offers[1][2]))
            if self.variant not in ("nointeraction223","noeffect223"):
                tweak=score(self.scores,joint,24.)
            self.meter["pairs"]+=1
        prob=tuple(.30 if self.variant=="flat223" else
                   .15+.65/(1.+exp(-max(-12.,min(12.,-1.15+3.*v+1.5*tweak))))
                   for v,_,_ in offers)
        draws=tuple(self.rng.random() for i in ids)
        bits=tuple(u<p for u,p in zip(draws,prob,strict=True))
        if self.force is not None:
            if len(self.force)!=len(bits):
                raise ValueError("wrong intervention width")
            bits=self.force
        for uid,v in zip(ids,bits,strict=True):
            q=self.profile[uid]
            q["trials"]+=1
            q["admits"]+=int(v)
        proposal=dict(start=t+1,ids=ids,groups=groups,joint=joint,
                   diff=tuple(x[2] for x in offers),p=prob,z=bits,draws=draws,
                   anchor=loss(gaps),override=self.force is not None)
        self.block=dict(proposal,total=0.,n=0)
        self.opened=proposal
        self.meter["starts"]+=1
        self.meter["slot_trials"]+=len(ids)
        self.meter["slot_allow"]+=sum(bits)
        self.meter["no_decision"]+=int(not any(bits))
        self.meter["rejected"]+=len(ids)-sum(bits)

    def prepare(self,t,book,lens,gaps,cut):
        """Only the next action is authorized. Existing permission does not force use."""
        self.opened=None
        self.last_settlement=None
        awake=bool(self.memory.recent and t-self.memory.recent[-1][0]<HORIZON)
        self.rights=self._masks(t,awake)
        safe=max(gaps)<.75 or self.variant=="unshielded223"
        post=t>=cut
        if (awake and post and safe and not self.disabled and self.block is None
                and self.variant!="open223"):
            candidates=self._offers(t,book,lens,max(gaps)>=.55)
            if candidates:
                self._open(t,gaps,candidates)
        authorized=set()
        if self.block:
            authorized={uid for uid,v in zip(self.block["ids"],self.block["z"],strict=True) if v}
        for uid,p in self.nodes.items():
            m=self.rights[uid]
            q=self.profile[uid]
            self.meter["active"]+=int(bool(m&A))
            self.meter["eligible_proposals"]+=int(bool(m&P))
            self.meter["development_nodes"]+=int(bool(m&G))
            self.meter["kept"]+=1
            if post and m&P and q["cap"]&D:
                if not p.source or (not self.disabled and safe and
                                     (self.variant=="open223" or uid in authorized)):
                    self.rights[uid]=m|D
                    self.meter["decision_nodes"]+=1
                elif p.source:
                    self.meter["withheld"]+=1
            if m&G and not self.rights[uid]&D:
                self.meter["develop_only"]+=1
        self.meter["guarded_steps"]+=int(awake and post and not safe)
        self.meter["gated_steps"]+=int(awake and post)
        self.trace=dict(step=t+1,high=max(gaps)>=.75,guard=not safe,opened=self.opened,
                   rights=tuple((i,m) for i,m in self.rights.items()),
                   current=self.block["start"] if self.block else None)

    def eligible(self):
        return [(max(.01,p.margin),p) for i,p in self.nodes.items()
                if self.rights.get(i,0)&D and p.live and not (p.source and self.disabled)]

    def settle(self,t,gaps):
        self.last_settlement=None
        block=self.block
        if block is None:
            return
        if block["start"]+block["n"]!=t:
            raise RuntimeError("misaligned decision window")
        block["total"]+=loss(gaps)
        block["n"]+=1
        if block["n"]!=WINDOW:
            return
        actual=block["total"]/WINDOW
        delta=block["anchor"]-actual
        effects,synergy=ht(delta,block["z"],block["p"])
        evidence=dict(block,mean=actual,credit=None if block["override"] else effects,
                      synergy=None if block["override"] else synergy)
        self.last_settlement=evidence
        self.recent_settlements.append(evidence)
        self.meter["complete"]+=1
        # Forced assignments do not enter the observational estimator.
        if not block["override"]:
            for uid,key,value in zip(block["ids"],block["groups"],effects,strict=True):
                update(self.scores,key,value)
                if uid not in self.nodes:
                    self.meter["retired_credit"]+=1
                    continue
                k=("id",uid)
                update(self.scores,k,value)
                q=self.profile[uid]
                q["last_effect"]=value
                if (self.variant!="noeffect223" and self.scores[k][0]>=3.5
                        and score(self.scores,k,6.)<-.08):
                    self.meter["sleep"]+=1
                    q["sleep"]=t+64
                    self.scores.pop(k)
                    self.public_log.append((t,uid,"sleep",q["sleep"]))
            if synergy is not None:
                update(self.scores,block["joint"],synergy)
                self.meter["paired_complete"]+=1
        self.block=None

    def summary(self):
        return dict(**self.meter,waiting=self.block["n"] if self.block else 0,
                    cells=len(self.scores),units=len(self.nodes),
                    no_external=self.disabled,growth_off=self.stop_growth)

    def rights_graph(self):
        return [dict(node,permissions=flags(self.rights.get(node["id"],E)),
                     profile=dict(self.profile[node["id"]])) for node in self.graph()]
