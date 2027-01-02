"""Learn the proximal effect of an assignment, using only the chosen trajectory."""
from collections import deque
from math import exp, log
from random import Random

HORIZON = 12
DECAY = .96
LIMIT = 4
FAMILIES = ("cross","recall")


def clip_p(x):
    return min(.90,max(.10,x))


def effect(a,p,r,m1,m0):
    """Augmented inverse probability score using forecasts fixed before the coin."""
    if type(a) is not bool or not .10 <= p <= .90:
        raise ValueError("both arms must have positive probability")
    return m1-m0+((r-m1)/p if a else -(r-m0)/(1.-p))


class Benefit217:
    """One offer per clock tick. Outcomes may overlap, never use unobserved labels."""
    def __init__(self,seed):
        if type(seed) is not int:
            raise ValueError("need an integer stream seed")
        self.coins = Random("IDDCD217/benefit/"+str(seed))
        self.cross_ticks = deque(maxlen=LIMIT)
        self.tables = {}
        self.active = deque()
        self.last = None
        self.settled = 0
        self.t = self.offered = self.complete = self.cancelled = 0
        self.offers = dict.fromkeys(FAMILIES,0)
        self.starts = dict.fromkeys(FAMILIES,0)
        self.sums = dict.fromkeys(FAMILIES,0.)

    def cancel(self):
        self.cancelled += len(self.active)
        self.active.clear()
        self.last = None

    def prune(self,t):
        while self.cross_ticks and self.cross_ticks[0] <= t-32:
            self.cross_ticks.popleft()

    def _read(self,key):
        return self.tables.get(key,(0.,0.,0.,0.,0.,0.))

    def estimate(self,ctx):
        w,tot,n0,y0,n1,y1 = self._read((ctx[0],))
        prior = tot/(w+15.)
        mass,s,a,b,c,d = self._read(ctx)
        # Predict the two realized returns separately. No pair of potential
        # outcomes, latent flags or unchosen labels enter these tables.
        m0 = (b+6.*y0/(n0+6.))/(a+6.)
        m1 = (d+6.*y1/(n1+6.))/(c+6.)
        return (s+9.*prior)/(mass+9.), m0, m1, mass

    def assign(self,t,ctx,initial,p0,*,mode,intervention=None):
        if (type(ctx) is not tuple or len(ctx)<2 or ctx[0] not in FAMILIES
            or type(t) is not int or t<=max(self.t,self.settled)
            or (intervention is not None and type(intervention) is not bool)
            or not .1<=p0<=.9 or not 0.<=initial<=1.):
            raise ValueError("ineligible trial")
        k = ctx[0]
        if k=="cross" and len(self.cross_ticks)>=LIMIT:
            raise ValueError("cross-check allowance exhausted")
        q,m0,m1,mass = self.estimate(ctx)
        bid = 0. if mode=="prior217" else q
        if mode=="coin217":
            p=.5
        else:
            z=log(p0/(1.-p0))+min(2.7,max(-2.7,68.*bid))
            p=clip_p(1./(1.+exp(-z))) if bid else p0
        coin = self.coins.random()
        choice = coin<p
        if intervention is not None:
            choice=intervention
        if choice and k=="cross":
            self.cross_ticks.append(t)
        v=dict(start=t,kind=k,ctx=ctx,p=p,p0=p0,m0=m0,m1=m1,q=q,
               mass=mass,initial=initial,chosen=choice)
        self.active.append(dict(**v,total=0.,count=0))
        self.t=t
        self.offered+=1
        self.offers[k]+=1
        self.starts[k]+=int(choice)
        return v

    def receive(self,t,gaps):
        if (type(t) is not int or t<=self.settled or
            any(t!=x["start"]+x["count"] for x in self.active)):
            raise RuntimeError("unsettled or duplicate tick")
        if (type(gaps) is not tuple or len(gaps)!=5 or
            any(type(x) not in (float,int) or not 0.<=x<=1. for x in gaps)):
            raise ValueError("invalid receipt outcomes")
        self.settled=t
        self.last=None
        loss = sum(gaps)/5.
        for x in self.active:
            x["total"]+=loss
            x["count"]+=1
        if not self.active or self.active[0]["count"]<HORIZON:
            return None
        x=self.active.popleft()
        if x["count"]!=HORIZON:
            raise RuntimeError("misaligned reward window")
        reward=x["initial"]-x["total"]/HORIZON
        a=x["chosen"]
        gamma=effect(a,x["p"],reward,x["m1"],x["m0"])
        k=x["kind"]
        for key in ((k,),x["ctx"]):
            n,g,n0,r0,n1,r1=self._read(key)
            self.tables[key]=(DECAY*n+1., DECAY*g+gamma,
                              DECAY*n0+(not a), DECAY*r0+(0. if a else reward),
                              DECAY*n1+a, DECAY*r1+(reward if a else 0.))
        self.complete+=1
        self.sums[k]+=gamma
        self.last=dict(**x,stop=t,reward=reward,gamma=gamma)
        return self.last
