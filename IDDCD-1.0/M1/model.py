"""IDDCD M1. Independent, bounded computational hypothesis, no network or outside actions.
An agent can read two historical blocks. Test examples are held by the evaluator.
"""
from dataclasses import dataclass, field
from itertools import combinations
from math import exp, tanh, fsum
import numpy as np

PAIRS = tuple(combinations(range(8), 2))
K = len(PAIRS)
WORLDS = ("aligned", "unrelated", "misleading")
METHODS = ("dynamic", "ordinary", "constant", "no_drive", "shuffled", "alternate", "no_access")
TASKS = ("S", "O", "J")


@dataclass(frozen=True)
class Config:
    ticks: int = 24           # each of two offline periods
    budget: int = 16          # validation operations per period
    threshold: float = .375   # signed agreement = 2*accuracy-1
    accuracy: float = .70     # criterion on each of two separate test halves
    scale: float = 1.0
    drift: float = .20
    relief: float = .65

    def __post_init__(self):
        if not 0 <= self.budget <= self.ticks: raise ValueError("invalid budget")
        if not (0 < self.threshold <= 1 and .5 < self.accuracy <= 1): raise ValueError("threshold")
        if not 0 <= self.scale <= 10: raise ValueError("scale")


@dataclass(frozen=True)
class Archive:
    x: np.ndarray             # [2,64,8] previously seen cues
    y: np.ndarray             # [2,64,3] previously seen noisy labels
    prior: tuple              # supplied orders of 28 pairs for S and O


@dataclass(frozen=True)
class World:
    archive: Archive
    needs: tuple
    service: tuple            # feedback only once, between periods
    test: tuple               # read solely by evaluate(), after freezing
    random: np.ndarray        # shared random numbers: period, gate/route/shuffle, tick


def make_world(seed, name):
    """Distinct signed pair functions with disjoint arguments. World changes only prior rank."""
    if name not in WORLDS: raise ValueError(name)
    rng = np.random.default_rng(seed)
    ix = rng.permutation(8)
    truth = [PAIRS.index(tuple(sorted(ix[k:k+2]))) for k in (0,2)]
    signs = rng.choice([-1,1], 2)
    prior = []
    for j in truth:
        r = rng.permutation([k for k in range(K) if k != j]).tolist()
        rank = int(rng.integers(*dict(aligned=(0,6),unrelated=(0,K),misleading=(K-6,K))[name]))
        r.insert(rank, j)
        prior.append(tuple(r))
    def sample(n):
        x = rng.choice([-1,1], (n,8)).astype(np.int16)
        u, v = [x[:,PAIRS[j][0]]*x[:,PAIRS[j][1]]*s for j,s in zip(truth,signs)]
        y = (np.column_stack((u,v,u*v))*np.where(rng.random((n,3))<.2,-1,1)).astype(np.int16)
        return x,y
    x,y = sample(128)
    # Separate streams prevent changes in ranking code from changing the controller's draws.
    return World(Archive(x.reshape(2,64,8),y.reshape(2,64,3),tuple(prior)),
                 tuple(rng.uniform(.1,.9,2).tolist()), sample(16),sample(1024),
                 np.random.default_rng([seed,721]).random((2,3,24)))


@dataclass(frozen=True)
class Rule:
    pair: int
    sign: int


@dataclass
class Agent:
    needs: tuple
    m: float = 0.
    z: float = 0.
    c: int = 0
    h: float = 0.
    cursor: list = field(default_factory=lambda:[0,0,0])
    pending: list = field(default_factory=lambda:[None,None,None])
    stored: list = field(default_factory=lambda:[None,None,None])
    versions: list = field(default_factory=list)
    accesses: list = field(default_factory=lambda:[0,0,0])
    passed: int = 0
    feedback: tuple = ()

    def available(self):
        # Joint search is a new feasible operation only after BOTH base rules are stored.
        return [k for k in range(3) if self.stored[k] is None
                and (k<2 or (self.stored[0] is not None and self.stored[1] is not None))
                and (self.pending[k] is not None or self.cursor[k] < (K if k<2 else 1))]

    def orient(self):
        self.m = .70*self.m + .30*(self.needs[0]-self.needs[1]+.30*self.c)
        self.z = .65*self.z + .35*self.m
        self.c = 0            # content lasts one tick

    def predict(self, x, k, rule=None):
        r = rule if rule is not None else self.stored[k]
        if r is None: return np.ones(len(x),dtype=np.int16)
        if k == 2: return r.sign*self.predict(x,0)*self.predict(x,1)
        i,j = PAIRS[r.pair]
        return r.sign*x[:,i]*x[:,j]

    def inspect(self, archive, k, step, access=True, threshold=.375):
        """One call = one 64-row check. A proposed rule cannot be committed on its first check."""
        assert k in self.available()
        self.accesses[k] += 1
        stage = int(self.pending[k] is not None)
        x, y = archive.x[stage], archive.y[stage,:,k]
        if stage == 0:
            j = archive.prior[k][self.cursor[k]] if k<2 else -1
            self.cursor[k] += 1
            corr = float(np.mean(self.predict(x,k,Rule(j,1))*y))
            rule = Rule(j, 1 if corr >= 0 else -1)
            score = abs(corr)
        else:
            rule = self.pending[k]
            score = float(np.mean(self.predict(x,k,rule)*y))
        passed = score >= threshold
        self.passed += int(passed)
        self.pending[k] = rule if passed and not stage else None
        if stage and passed:
            self.stored[k] = rule
            self.versions.append((step,TASKS[k],rule.pair,rule.sign))
        self.h = .80*self.h + .20*(1 if passed else -1)
        self.c = (1,-1,0)[k] if (access and passed) else 0
        return dict(stage=stage+1,pair=rule.pair,sign=rule.sign,score=score,
                    passed=int(passed),committed=int(stage and passed))


def softmax(xs):
    if not xs: return []
    mx = max(xs)
    v = [exp(x-mx) for x in xs]
    total = fsum(v)
    return [x/total for x in v]


def distribution(a, method="dynamic", scale=1.):
    """Returns drive, probability of starting (if resources allow), conditional route and options."""
    ks = a.available()
    ns,no = a.needs
    mean = (ns+no)/2
    q = tanh(a.z)
    v = [ns*(1+q)/2,no*(1-q)/2,0.]
    logits = [2.4*v[k]+.85*(a.pending[k] is not None) for k in ks]
    if not ks: return None,0.,[],[]
    if method == "ordinary":
        # Single categorical policy, expanded state features, no separate drive state or gate.
        base = -1.65+.675*(ns+no)+scale*exp(-.25+.225*(ns+no)+.2*q+.55*q*(ns-no)+.45*a.h)
        raw = [exp(x) for x in logits]
        total = sum(raw)
        mass = [exp(base)*x/total for x in raw] + [1.]
        probs = [x/sum(mass) for x in mass]
        p = sum(probs[:-1])
        return None,p,[x/p for x in probs[:-1]],ks
    d = scale*exp(-.25+.45*mean+.20*q+.55*q*(ns-no)+.45*a.h)
    if method=="constant": d=1.
    if method=="no_drive": d=0.
    p = 1./(1.+exp(1.65-1.35*mean-d))
    return d,p,softmax(logits),ks


def sample_route(ks, probs, u):
    total=0.
    for k,p in zip(ks,probs):
        total += p
        if u<total: return k
    return ks[-1]


def offline(a, archive, method, cfg, period, draws, reference=None, trace=None):
    """No service or test arrays are arguments. No new observations enter during this period."""
    if method not in METHODS: raise ValueError(method)
    steps = []
    if method in ("shuffled","alternate"):
        assert reference is not None
        schedule = (set(np.argsort(draws[2,:cfg.ticks])[:len(reference)].tolist())
                    if method=="shuffled" else set(reference))
    for t in range(cfg.ticks):
        a.orient()
        d,p,r,ks = distribution(a,method,cfg.scale)
        if len(steps)>=cfg.budget: p=0.
        if method in ("shuffled","alternate"):
            p=float(bool(ks) and len(steps)<cfg.budget and t in schedule)
        take = draws[0,t] < p
        step = period*cfg.ticks+t+1
        detail = dict(stage="",pair="",sign="",score="",passed="",committed="")
        chosen = ""
        if take:
            if method=="alternate":
                # Prefer the pending candidate, then the less inspected route, then S.
                k=min(ks,key=lambda x:(a.pending[x] is None,a.accesses[x],x))
            else:
                k=sample_route(ks,r,draws[1,len(steps)])
            chosen=TASKS[k]
            steps.append(t)
            detail=a.inspect(archive,k,step,method!="no_access",cfg.threshold)
        if trace is not None:
            trace.append(dict(step=step,period=period+1,n_s=a.needs[0],n_o=a.needs[1],
                          m=a.m,q=tanh(a.z),drive=d,p_start=p,route_S=(r[ks.index(0)] if 0 in ks else 0.),
                          before="".join(TASKS[k] for k in ks),chosen=chosen,**detail,
                          h_after=a.h,content_after=a.c,stored_after="".join(TASKS[k] for k,x in enumerate(a.stored) if x),
                          spent_in_period=len(steps)))
    return tuple(steps)


def learn(world, method, cfg=Config(), reference=None, trace=None):
    a = Agent(world.needs)
    times = []
    if cfg.ticks!=24: raise ValueError("draws provided for 24 ticks per period")
    for period in range(2):
        times.append(offline(a,world.archive,method,cfg,period,world.random[period],
                             None if reference is None else reference[period],trace))
        if period==0:
            x,y=world.service
            sat=[float(np.mean(a.predict(x,k)==y[:,k])) if a.stored[k] else 0. for k in range(2)]
            a.feedback=tuple(sat)
            a.needs=tuple(min(1.,max(0.,n+cfg.drift-cfg.relief*s)) for n,s in zip(a.needs,sat))
    return a,tuple(times)


def evaluate(a,test,cfg=Config()):
    """One-shot external evaluation. The reversed case flips all signs on the same 1024 rows."""
    x,y=test
    pred=np.column_stack([a.predict(x,k) for k in range(3)])
    correct=pred==y
    acc=correct.mean(axis=0)
    mask=np.array([r is not None for r in a.stored])
    qualified=mask & (correct.reshape(2,512,3).mean(axis=1)>=cfg.accuracy).all(axis=0)
    return dict(checks=sum(a.accesses),proposals=sum(a.cursor),versions=len(a.versions),
                unlocked=int(mask[0] and mask[1]),joint_saved=int(mask[2]),
                joint_capable=int(qualified[2]),capabilities=int(qualified.sum()),
                acc_s=acc[0],acc_o=acc[1],acc_j=acc[2],accuracy=acc.mean(),
                reversed_accuracy=float(np.mean(pred==-y)))


def scope_event(scope, satisfied, edges, strict=False):
    """Simultaneous need satisfaction + supplied directed positive causal links.
    Values: True/False/None. Missing observations are unknown. No inference from co-occurrence.
    Strict variant demands strong connectivity. Default uses weak connectivity. Edges are
    keyed by (source, target), valued in {-1,0,1,None}. Absent keys mean unknown.
    """
    s = set(scope)
    if len(s)<2 or any(satisfied.get(i) is False for i in s): return False
    if any(satisfied.get(i) is None for i in s): return None
    def connected(include_unknown):
        def possible(i,j):
            e=edges.get((i,j))
            return e==1 or (include_unknown and e is None)
        for root in s:
            todo=[root]; seen={root}
            while todo:
                i=todo.pop()
                for j in s-seen:
                    if possible(i,j) or (not strict and possible(j,i)):
                        seen.add(j);todo.append(j)
            if seen!=s: return False
        return True
    if connected(False): return True
    return None if connected(True) else False
