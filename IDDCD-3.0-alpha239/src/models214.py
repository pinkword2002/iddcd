"""Bounded discovery of alternative *predictive* failure mechanisms.

Only newly settled first attempts create rows. Each proposal starts with zero
out-of-sample cases. All proposals compete against the same online intercept.
"""
from collections import deque
from math import exp,log


def features214(site,known):
    east,lane,label=site
    return (int(east),int(lane),label,int(known))


def _clip214(x):
    return min(.975,max(.025,x))


def _loss214(p,y):
    return -log(p if y else 1-p)


def _partition214(rows):
    """Fit a depth <=2 tree. Predicate values must have appeared in the window."""
    def cost(group):
        n=len(group)
        h=sum(y for _,y in group)
        p=(h+1)/(n+2)
        return -h*log(p)-(n-h)*log(1-p),p
    tested=0
    def grow(group,depth):
        nonlocal tested
        base,mean=cost(group)
        best=None
        if depth<2 and len(group)>=12:
            for j in range(4):
                values=sorted({x[j] for x,_ in group})
                for v in values[:1] if len(values)==2 else values:
                    if len(values)<2:
                        continue
                    tested+=1
                    yes,no=[],[]
                    for row in group:
                        (yes if row[0][j]==v else no).append(row)
                    if min(len(yes),len(no))<5:
                        continue
                    improvement=base-cost(yes)[0]-cost(no)[0]
                    if improvement>1.8 and (best is None or improvement>best[0]):
                        best=improvement,j,v,yes,no
        if best is None:
            return mean
        _,j,v,yes,no=best
        return (j,v,grow(yes,depth+1),grow(no,depth+1))
    tree=grow(rows,0)
    return tree if isinstance(tree,tuple) else None,tested


class _Expert214:
    def __init__(self,born,tree=None,latent=None):
        self.born=born
        self.tree=tree
        self.code="state" if tree is None else "split"
        self.low,self.high,self.switch,self.h=latent or (0.,0.,0.,0.)
        self.n=0
        self.fresh=0
        self.score=0.
        self.peak=0.
        self.active=False
        self.ever=False
        self.weight=0.

    def predict(self,x):
        if self.code=="state":
            return self.low+(self.high-self.low)*self.h
        f=self.tree
        while isinstance(f,tuple):
            f=f[2] if x[f[0]]==f[1] else f[3]
        return _clip214(f)

    def filter(self,y,p):
        if self.code=="state":
            posterior=self.h*(self.high if y else 1-self.high)/(p if y else 1-p)
            self.h=self.switch+(1-2*self.switch)*posterior

    def score_next(self,x,y,base_loss):
        p=self.predict(x)
        self.n+=1
        self.fresh+=1
        self.score=.95*self.score+base_loss-_loss214(p,y)
        self.peak=max(self.score,.95*self.peak)
        self.filter(y,p)
        prior=self.active
        if not self.active and self.fresh>=6 and self.score>1.0 and base_loss>_loss214(p,y):
            self.active=self.ever=True
        if self.active and (self.score<-.25 or self.peak-self.score>3.):
            self.active=False
            # A demoted structure needs a new validation sequence to regain authority.
            self.fresh=0
            self.score=self.peak=0.
        self.weight=exp(min(4.,self.score*.8)) if self.active else 0.
        return prior!=self.active


def _latent214(rows,born):
    """Fit a two-state filter only if positively correlated residual runs appear."""
    ys=[y for _,y in rows]
    mu=sum(ys)/len(ys)
    if not .04<mu<.96:
        return None
    pairs=list(zip(ys,ys[1:]))
    cov=sum((a-mu)*(b-mu) for a,b in pairs)/len(pairs)
    if cov/(mu*(1-mu))<.10:
        return None
    low=_clip214(mu*.36)
    high=_clip214(mu+.73*(1-mu))
    transition=min(.24,max(.04,sum(a!=b for a,b in pairs)/(2*len(pairs))))
    e=_Expert214(born,latent=(low,high,transition,.5))
    for y in ys:
        e.filter(y,e.predict(None))
    return e


class Competition214:
    """At most four challengers and 64 examples. No seed or environment access."""
    def __init__(self,mode="full"):
        self.mode=mode
        self.rows=deque(maxlen=64)
        self.experts=[]
        self.history=deque(maxlen=24)
        self.local={}
        self.n=0
        self.mass,self.total=1.,8.
        self.generated=self.granted=self.revoked=self.discarded=0
        self.trials=self.state_births=self.state_grants=0
        self.loss=self.control_loss=0.

    def baseline(self):
        return _clip214(self.mass/self.total)

    def predict(self,x):
        if self.mode=="local":
            seq=self.local.get(x[:3],())
            return (1+sum(seq))/(6+len(seq))
        num=self.baseline()
        den=1.
        for e in self.experts:
            if e.active:
                num+=e.weight*e.predict(x)
                den+=e.weight
        return num/den

    def _birth(self,e):
        if len(self.experts)==4:
            drop=min(self.experts,key=lambda m:(m.active,m.score,m.born))
            self.experts.remove(drop)
            self.discarded+=1
            self.history.append((self.n,"evict",drop.code,drop.born))
        self.experts.append(e)
        self.generated+=1
        self.state_births+=int(e.code=="state")
        self.history.append((self.n,"propose",e.code,e.born))

    def update(self,x,failed):
        if type(failed) is not bool:
            raise TypeError("requires a settled first press")
        y=int(failed)
        self.n+=1
        loss0=_loss214(self.baseline(),y)
        self.control_loss+=loss0
        self.loss+=_loss214(self.predict(x),y)
        for e in self.experts:
            if e.score_next(x,y,loss0):
                self.granted+=int(e.active)
                self.revoked+=int(not e.active)
                self.state_grants+=int(e.active and e.code=="state")
                self.history.append((self.n,"grant" if e.active else "revoke",e.code,e.born))
        self.mass=.963*self.mass+y
        self.total=.963*self.total+1
        self.rows.append((x,y))
        if self.mode=="local":
            self.local.setdefault(x[:3],deque(maxlen=8)).append(y)
        if self.mode not in ("no_models","local") and self.n>=32 and self.n%16==0:
            structure,k=_partition214(self.rows)
            self.trials+=k
            if structure is not None:
                self._birth(_Expert214(self.n,tree=structure))
            state=_latent214(self.rows,self.n)
            if state is not None and self.mode!="no_latent":
                self._birth(state)

    def report(self):
        return dict(n=self.n,generated=self.generated,granted=self.granted,revoked=self.revoked,
                    discarded=self.discarded,split_tests=self.trials,state_births=self.state_births,
                    state_grants=self.state_grants,mean_loss=self.loss/max(1,self.n),
                    baseline_loss=self.control_loss/max(1,self.n),recent=list(self.history),
                    candidates=[dict(born=e.born,kind=e.code,structure=e.tree,heldout=e.n,since_reset=e.fresh,active=e.active,
                            evidence=e.score,p_high=e.h if e.code=="state" else None) for e in self.experts])
