"""Alpha 221. A bounded predictive model of what a real station will provide.

There is one attended contrast at a time. Station and action names are
opaque. No coordinates, map, environmental seed, true labels or clock
schedule. Only receipts already accepted by the 220 book enter observe().
"""
from regulator216 import clip

SCALES = (8., 32., 86.)
WIDTHS = ("one", "nearby", "distributed", "broad")
LIFE = (0.32,0.42,0.26)
MIX = ((.58,.16,.16,.10), (.17,.18,.20,.45))
TTL = 116
ZERO = (0.,)*12

def survival(age,scale):
    """Tail of a lifetime measured from detection, not the invisible onset."""
    return 1./(1.+(age/scale)**3)

def proximity(edges,s,t):
    """Cheap feature on prior paid transitions. No expansion of a new route."""
    if s==t:
        return 1.
    a,b=edges.get(s,()),edges.get(t,())
    ab,ba=t in a,s in b
    if ab and ba:
        return 1.
    if ab or ba:
        return .68
    if any(i in b and i is not None for i in a):
        return .42
    return 0.

def reduce_mass(x):
    return (x[0]+x[1]+x[2],x[3]+x[4]+x[5],x[6]+x[7]+x[8],x[9]+x[10]+x[11])

def prob(x,y):
    return x[0]*y[0]+x[1]*y[1]+x[2]*y[2]+x[3]*y[3]

def copy_link(rate,similar,observed,kernels):
    # A shared latent trigger is a hypothesis, not a detected common cause.
    influence=rate*similar
    return tuple(p+influence*(observed-p) for p in kernels)


class Episode221:
    def __init__(self,t,site,other,base,prompt,prior):
        self.begin=self.when=t
        self.first=site
        self.base=base  # pre-witness roles, never modified
        self.pair=(base[site],other)
        self.context=prompt
        self.active=prior
        self.done=ZERO
        self.signals={site:(t,1)}
        self.members={}
        self.near={}
        self.different=0
        self.followups=0
        self.opposed=0
        self.repeats=0
        self.asked=0

    def alternate(self,site):
        return self.pair[int(self.base[site]==self.pair[0])]

    def ahead(self,t):
        """Survival conditional on the last piece of actual evidence."""
        if t<self.when:
            raise ValueError('past prediction')
        if t==self.when:
            return self.active
        fade=tuple(survival(t-self.begin,h)/survival(self.when-self.begin,h)
                   for h in SCALES)
        return tuple(w*fade[k%3] for k,w in enumerate(self.active))

    def forecast(self,t):
        return reduce_mass(self.ahead(t))

    def spread(self):
        return reduce_mass(tuple(a+b for a,b in zip(self.active,self.done)))

    def duration(self):
        return tuple(sum(self.active[k::3])+sum(self.done[k::3]) for k in range(3))

    def recompute(self,edges,dependence,mode):
        # At most one current item of evidence per distinct station in this episode.
        # Repeated successful presses there test persistence, not an extra source.
        for s in self.base:
            if s in self.signals:
                self.members[s]=(float(self.signals[s][1]),)*4
                self.near[s]=(1.,s)
                continue
            link=proximity(edges,self.first,s)
            kernels=(.035,.09+.78*link,.44,.974)
            similar,last=0.,None
            for j in self.signals:
                v=proximity(edges,j,s)
                if v>similar:
                    similar,last=v,j
            self.near[s]=(similar,last)
            if last is not None and mode!='independent221':
                kernels=copy_link(dependence,similar,self.signals[last][1],kernels)
            self.members[s]=kernels

    def add(self,t,site,role):
        """Forward filter over 4 spatial hypotheses x 3 durations x alive/ended."""
        if t<=self.when:
            raise ValueError('duplicate or out of order evidence')
        if role not in self.pair or site not in self.base:
            raise ValueError('unbound observation')
        y=int(role!=self.base[site])
        prev=self.members[site]
        live=self.ahead(t)
        on,off=[],[]
        # Small observation floor for other changes and model mismatch.
        for k,mass in enumerate(live):
            p=.018+.964*prev[k//3]
            on.append(mass*(p if y else 1.-p))
            off.append((self.active[k]+self.done[k]-mass)*(.024 if y else .976))
        norm=sum(on)+sum(off)
        self.active=tuple(x/norm for x in on)
        self.done=tuple(x/norm for x in off)
        self.when=t
        self.followups+=1
        self.opposed+=1-y
        self.repeats+=int(site in self.signals)
        self.different+=int(site not in self.signals)
        self.signals[site]=(t,y)

    def corroborated(self):
        return sum(x for _,x in self.signals.values())>=2


class Field221:
    """Persistent summaries of receipts and conditional spatial agreement."""
    def __init__(self):
        self.n=0
        self.last=0
        self.fits=[ZERO,ZERO]
        self.occasion=None
        self.contacts={}       # local graph features from paid moves
        self.misses={}         # last double failure per station
        self.recent=[-10_000]*5
        self.typical=[None]*5
        self.buckets=[(0.,0.),(0.,0.)]  # no visible common edge / linked
        self.observed=self.changes=self.confirmed=self.dropped=0
        self.repeated=self.adjacent=self.separate=0
        self.outside=self.finished=self.displaced=0
        self.last_update=None

    def dependence(self):
        far,close=self.buckets
        a=(close[1]+5.)/(close[0]+8.)
        b=(far[1]+4.)/(far[0]+8.)
        # A shrunk association proxy. Common-cause and homophily are not identified.
        return clip(.22+1.4*(a-b),.06,.78)

    def prior(self,context,mode):
        mass=self.fits[int(context)]
        pool=tuple(q*h for q in MIX[int(context)] for h in LIFE)
        if mode=='nolearn221':
            return pool
        strength=3.
        total=strength+sum(mass)
        return tuple((x+strength*y)/total for x,y in zip(mass,pool))

    def background(self,t,before,receipt):
        # The only information on exogenous need growth comes from uncensored
        # before/after balances after paying fees. No imputation at either bound.
        for j,g in enumerate(receipt.gaps):
            if not 0.<g<1.:
                continue
            delta=g-before[j]-receipt.expense[j]+receipt.intake[j]
            past=self.typical[j]
            if past is None:
                self.typical[j]=delta
            else:
                if delta-past>max(.009,.64*past):
                    self.recent[j]=t
                self.typical[j]=past+.018*(delta-past)
        if receipt.action in (1,2,3):
            self.contacts.setdefault(receipt.site,[None]*3)[receipt.action-1]=receipt.after.site

    def cue(self,t,old,new):
        failed=[label for at,label in self.misses.values() if t-at<=42]
        relevant=sum(j in (old,new) for j in failed)
        unusual=t-max(self.recent[old],self.recent[new])<=46
        # Failure clustering is context, not an additional observed role.
        return bool((unusual and relevant) or (relevant>=2 and relevant*4>=3*len(failed)))

    def finish(self,mode):
        ep=self.occasion
        if ep is None:
            return
        if ep.followups:
            if mode!='nolearn221':
                k=int(ep.context)
                self.fits[k]=tuple(.92*old+a+b for old,a,b in
                                   zip(self.fits[k],ep.active,ep.done))
            self.finished+=1
        self.occasion=None

    def observe(self,t,site,old,new,book,mode):
        """One call per accepted intake. Book already contains this true receipt."""
        if t<=self.last:
            raise ValueError('duplicate role receipt')
        self.last=t
        self.observed+=1
        self.last_update=None
        ep=self.occasion
        conflict=old is not None and old!=new
        self.changes+=int(conflict)
        if ep is not None:
            if t-ep.begin>TTL:
                self.finish(mode)
            elif site in ep.base and new in ep.pair:
                if site not in ep.signals:
                    proximity_score,neighbor=ep.near[site]
                    linked=proximity_score>0.
                    x,y=self.buckets[linked]
                    same=(ep.signals[neighbor if linked else ep.first][1]==int(new!=ep.base[site]))
                    self.buckets[linked]=(.96*x+1.,.96*y+int(same))
                    self.adjacent+=int(linked)
                    self.separate+=int(not linked)
                else:
                    self.repeated+=1
                before=ep.corroborated()
                ep.add(t,site,new)
                self.confirmed+=int(not before and ep.corroborated())
                ep.recompute(self.contacts,self.dependence(),mode)
                self.last_update=(t,'support' if new!=ep.base[site] else 'counter',site)
                # Avoid passing a later, observed recurrence to an obsolete closed state.
                if conflict and new!=ep.base[site] and sum(ep.active)<.07:
                    self.finish(mode)
                else:
                    return
            elif conflict:
                self.outside+=int(site in ep.base)
                self.displaced+=1
                self.finish(mode)
        if not conflict:
            return
        alerted=self.cue(t,old,new)
        base={s:r[0] for s,r in book.items() if r[0] in (old,new)}
        base[site]=old
        self.occasion=Episode221(t,site,new,base,alerted,self.prior(alerted,mode))
        self.occasion.recompute(self.contacts,self.dependence(),mode)
        self.n+=1
        self.dropped+=int(not alerted)
        self.last_update=(t,'start',site,old,new,alerted)

    def eligible(self,t,mode):
        ep=self.occasion
        if ep is None or t-ep.begin>=TTL:
            return False
        return ep.context or (mode!='context221' and ep.corroborated())

    def step(self,t,prior,r,old,book,double,mode):
        self.last_update=None
        self.background(t,prior,r)
        if self.occasion is not None and t-self.occasion.begin>TTL:
            self.finish(mode)
        if double:
            self.misses[r.site]=(t,old)
        if any(r.intake):
            self.observe(t,r.site,old,book[r.site][0],book,mode)

    def summary(self):
        return dict(episodes=self.n,observations=self.observed,changes=self.changes,
                    opposed_cue=self.dropped,corroborated=self.confirmed,other=self.outside,
                    displaced=self.displaced,learned=self.finished,association=self.dependence(),
                    repeats=self.repeated,linked=self.adjacent,remote=self.separate)

