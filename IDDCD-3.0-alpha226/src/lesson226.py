"""A prospective shadow student of forecasts. No calendar or external teacher.

Input = one observed successful intake (or silence) per tick, and at most
one 20-bit suggestion every four ticks during the demonstration. No choice
in this shadow analysis reaches the acting policy.
"""
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from math import fsum
from random import Random

from recovery226 import Duration226, HORIZONS

CUT = 1024
SPLIT = 640
SHUFFLE = 32669995
FIELDS = ("first", "stable", "reversed", "age", "varied", "other")


def demand(ok,reason):
    if not ok:
        raise ValueError(reason)


def encode(probs):
    demand(len(probs)==5 and all(0<=x<=1 for x in probs)
           and list(probs)==sorted(probs,reverse=True),"non-survival forecast")
    return tuple(int(15*x+.5) for x in probs)


def rotate(rows):
    """Preserve time block, marginal and the five-dimensional joint distribution."""
    groups = {}
    for t,x,p in rows:
        groups.setdefault((t-1)//128,[]).append((t,x,p))
    rng = Random(SHUFFLE)
    result = []
    for batch in groups.values():
        j = rng.randrange(1,len(batch)) if len(batch)>1 else 0
        result.extend((t,x,w) for (t,x,_),(_,_,w) in zip(batch,batch[j:]+batch[:j],strict=True))
    return result,sum(len(g) for g in groups.values() if len(g)>1)


@dataclass(frozen=True)
class Table:
    split: int|None
    weights: tuple

    def predict(self,x):
        return self.weights[0 if self.split is None else int(x[self.split])]


def learn(rows):
    """Exact error comparisons, no break ties by floating-point noise."""
    fit = [(x,p) for t,x,p in rows if t<=SPLIT]
    recent = [(x,p) for t,x,p in rows if t>SPLIT]
    def pool(points, prior):
        return tuple((sum(p[i] for _,p in points)+3*w)/(len(points)+3)
                     for i,w in enumerate(prior))
    def objective(r,block):
        return sum((v-y)**2 for x,p in block
                   for v,y in zip(r.predict(x),p,strict=True))
    average = tuple(Fraction(sum(p[i] for _,p in fit),len(fit)) if fit else Fraction(15,2)
                    for i in range(5))
    mean = Table(None,(average,))
    winner = None
    for i in range(len(FIELDS)):
        subsets = [[r for r in fit if int(r[0][i])==flag] for flag in (0,1)]
        if min(map(len,subsets))<3:
            continue
        node = Table(i,tuple(pool(points,average) for points in subsets))
        if winner is None or objective(node,fit)<objective(winner,fit):
            winner = node
    if winner is None or len(recent)<4 or objective(winner,recent)>=objective(mean,recent):
        winner = mean
    def finish(q):
        return Table(q.split,tuple(tuple(float(v/15) for v in r) for r in q.weights))
    return finish(winner),finish(mean)


class Shadow:
    """Seal the inquiry sheet at the boundary. Retain only the chosen tables."""
    def __init__(self):
        self.native = Duration226()
        self.first = {}
        self.varied = set()
        self.recent = deque()
        self.sheet, self.scores = [],{}
        self.last_request = -4
        self.current = None
        self.frozen = None

    def tick(self,intake):
        q = self.native
        t = q.t+1
        demand((t<=CUT)==(self.frozen is None),"must close at the cut")
        self.current = None
        while self.recent and self.recent[0][0]<t-32:
            self.recent.popleft()
        if intake is None:
            q.advance(t)
            return
        s,k = intake
        demand(type(s) is int and 0<=s<20 and type(k) is int and 0<=k<5,"bad intake")
        old,date,count = q.last.get(s,(None,0,0))
        prior = q.open.get(s)
        q.observe(t,s,old,k)
        if prior and t-prior[2]<=144 and prior[2] in self.scores:
            item = self.scores[prior[2]]
            item["return" if k==prior[0] else "confirmed"] = t
        if old is None:
            self.first[s] = k
            return
        if old!=k:
            pair = frozenset((old,k))
            if q.change and q.change[0]=="start":
                x = (old==self.first[s],count>=2,k==self.first[s],
                     t-date>24,s in self.varied,
                     any(i!=s and pair==p for _,i,p in self.recent))
                self.current = s,old,x,tuple(q.forecast(s))
            self.varied.add(s)
            self.recent.append((t,s,pair))

    def wants(self):
        return (self.current is not None and self.frozen is None
                and self.native.t-self.last_request>=4 and self.native.t<=CUT)

    def teach(self,code):
        demand(self.wants(),"no pending lesson")
        demand(len(code)==5 and list(code)==sorted(code,reverse=True)
               and all(type(z) is int and 0<=z<=15 for z in code),"invalid 20-bit lesson")
        t = self.native.t
        site,_,x,prior = self.current
        self.sheet.append((t,x,tuple(code)))
        if t>SPLIT:
            self.scores[t]=dict(initial=prior,confirmed=t)
        self.last_request = t
        return dict(t=t,site=site,code=list(code),native=list(prior))

    def seal(self):
        demand(self.native.t==CUT and self.frozen is None,"incorrect boundary")
        chosen,mean = learn(self.sheet)
        shuffled,moved = rotate(self.sheet)
        other,_ = learn(shuffled)
        changes = sum(a!=b for a,b in zip(self.sheet,shuffled,strict=True))
        positive = negative = episodes = 0
        differences,proxy = [],[]
        for t,x,_ in self.sheet:
            if t<=SPLIT:
                continue
            item = self.scores[t]
            used = False
            for h,s,n in zip(HORIZONS,chosen.predict(x),item["initial"],strict=True):
                if t+h<=item["confirmed"]:
                    y = 1
                elif item.get("return",CUT+max(HORIZONS)+1)<=t+h:
                    y = 0
                else:
                    continue
                positive += y
                negative += 1-y
                differences.append((s-y)**2-(n-y)**2)
                proxy.append((t,h,y))
                used=True
            episodes += used
        qualified = min(episodes,positive,negative)>=8
        adopt = qualified and fsum(differences)<0
        self.frozen = chosen,mean,other,adopt
        self.sheet.clear()
        self.scores.clear()
        self.current=None
        return dict(rule=chosen.split,sham_rule=other.split,adopt=adopt,eligible=qualified,
                    moved=moved,altered=changes,proxy=proxy,episodes=episodes,
                    weights=chosen.weights)

    def predict(self):
        demand(self.frozen is not None and self.native.t>CUT,"not detached")
        if self.current is None:
            return
        selected,mean,shuffled,adopt = self.frozen
        site,old,x,n = self.current
        s = list(selected.predict(x))
        return dict(t=self.native.t,site=site,old=old,N=list(n),S=s,
                    M=list(mean.predict(x)),R=list(shuffled.predict(x)),A=s if adopt else list(n))
