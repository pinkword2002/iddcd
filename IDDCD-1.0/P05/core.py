"""Temporary synthetic P5. Trainer receives only actions, choices, and success flags."""
from itertools import product, combinations
from dataclasses import dataclass
from functools import lru_cache
from collections import deque, Counter
from random import Random
from statistics import mean,median
from growth import TRAIN, TEST, CUBE, PAIRS, BASIC, PHI, h, Adapt, adapt_step
ALPHA=(0,1,2)
hc=tuple((j,s) for j in range(22) for s in (-1,1))
def y0(j,x):
    i,d=hc[j]
    return d*(BASIC[x]+PHI[x])[i]
Y=tuple(tuple(y0(i,x) for x in TRAIN+TEST) for i in range(44))
# H maps 0,1 to constants, 2..13 to signed singletons and 14..43 to signed pairs.
assert len({r[:32] for r in Y})==44 and len({r[32:] for r in Y})==44
assert all(sum(a!=b for a,b in zip(Y[i][32:],Y[j][32:])) in (16,32) for i in range(44) for j in range(i))
DIFF=tuple(tuple(sum(a!=b for a,b in zip(yk[32:],yj[32:]))/32 for yk in Y) for yj in Y)
@lru_cache(None)
def bestcard(v):
    return min(range(32),key=lambda x:abs(sum(Y[j][x] for j in v)))
@lru_cache(None)
def narrower(v,x,y):
    return tuple(j for j in v if Y[j][x]==y)
@lru_cache(None)
def identifycost(j):
    v=tuple(range(44))
    n=0
    while len(v)>1:
        k=bestcard(v);v=narrower(v,k,Y[j][k]);n+=1
    return n
@dataclass(frozen=True)
class FSM:
    T:tuple
    O:tuple
    R:tuple=()
    def state(self,w):
        i=0
        for a in w:i=self.T[i][a]
        return i
    def terminal(self,w):return self.O[self.state(w)]
    def pred(self,w,x):return Y[self.terminal(w)][x]
    def relabel(self,labels):return FSM(self.T,tuple(labels),self.R)
    @property
    def n(self):return len(self.O)
def static(j):
    return FSM(((0,0,0),),(j,),((),))
def states(m,w):
    i=0
    yield i
    for a in w:
        i=m.T[i][a]
        yield i
class End(Exception):pass
def feedback_for(env,pflip=0,seed=0):
    # No reply contains an answer key, a state or a suggested experiment.
    rng=Random(seed)
    def receive(w,x,guess):
        assert x<32 and x>=0 and guess in (-1,1)
        answer=env.pred(w,x)
        if pflip>0 and rng.random()<pflip:answer=-answer
        return bool(answer==guess)
    return receive
class Agent:
    def __init__(self,receive,limit=512,seed=0,repeat=1,mode='conflict',maxstates=None,bank=None):
        self.reply=receive;self.seed=seed; self.limit=limit; self.repeat=repeat
        self.mode=mode;self.maxstates=maxstates
        self.memory={};self.mechanisms={};self.probes=[];self.R=[()];self.m=None
        self.trials=0;self.maxlen=0;self.published=[]
        self.sought=0;self.challenges=0;self.miss=0;self.mark=None
        self.logs=[];self.fail=None;self.bank=bank
    def ask(self,w,x):
        key=(w,x)
        if key in self.memory:return self.memory[key]
        if self.trials+self.repeat>self.limit:raise End
        pred=1 if self.m is None else self.m.pred(w,x)
        if self.bank is None:
            count=sum(self.reply(w,x,pred) for _ in range(self.repeat))
            y=pred if 2*count>self.repeat else -pred
        else:
            if key not in self.bank:raise KeyError('unsupplied record')
            y=self.bank[key]
        self.trials+=self.repeat;self.maxlen=max(self.maxlen,len(w))
        self.memory[key]=y
        return y
    def classify(self,w):
        if w not in self.mechanisms:
            v=tuple(range(len(Y)))
            while len(v)>1:
                x=bestcard(v)
                y=self.ask(w,x)
                v=narrower(v,x,y)
                assert v
            self.mechanisms[w]=v[0]
        return self.mechanisms[w]
    def sig(self,w):
        return tuple(self.ask(w+s,x) for s,x in self.probes)
    def build(self):
        # Split only with distinguishing continuations, then close under each signal.
        seen={self.sig(w):i for i,w in enumerate(self.R)}
        assert len(seen)==len(self.R)
        edges=[];ops=[];q=0
        while q<len(self.R):
            w=self.R[q]
            ops.append(self.classify(w))
            row=[]
            for a in ALPHA:
                z=w+(a,)
                sig=self.sig(z)
                if sig not in seen:
                    if self.maxstates and len(self.R)>=self.maxstates:
                        self.fail='cap';raise End
                    seen[sig]=len(self.R);self.R.append(z)
                row.append(seen[sig])
            edges.append(tuple(row));q+=1
        obj=FSM(tuple(edges),tuple(ops),tuple(self.R))
        # Check reachability and that each representative is reached as intended.
        assert all(obj.state(w)==k for k,w in enumerate(self.R))
        self.m=obj
        self.published.append((self.trials,obj))
    def fork(self,w,x,actual):
        # Adjacent shifted paths with different answers yield a distinguishing test.
        path=list(states(self.m,w))
        i=0;j=len(w)
        if self.ask(self.R[path[-1]],x)==actual:
            self.fail='inconsistent';raise End
        while j-i>1:
            k=(i+j)//2
            if self.ask(self.R[path[k]]+w[k:],x)==actual:i=k
            else:j=k
        suffix=w[j:]
        test=(suffix,x)
        assert test not in self.probes
        oldn=self.m.n
        self.probes.append(test)
        self.build()
        assert self.m.n>oldn
        self.logs.append((w,x,j,suffix,oldn,self.m.n,self.trials))
    def challenges_iter(self):
        rng=Random(self.seed)
        for length in (1,2,3):
            small=list(product(ALPHA,repeat=length))
            rng.shuffle(small)
            for w in small:yield w,rng.randrange(32)
        while True:
            w=tuple(rng.choices(ALPHA,k=rng.randint(4,12)))
            yield w,rng.randrange(32)
    def learn(self):
        try:
            self.build()
            if self.mode=='fixed':return self.m
            for w,x in self.challenges_iter():
                self.challenges+=1
                actual=self.ask(w,x)
                if actual!=self.m.pred(w,x):
                    self.miss+=1
                    if self.mark is None:self.mark=self.trials
                    self.fork(w,x,actual)
                if self.trials+self.repeat>self.limit:break
        except End:pass
        return self.m
    def budget(self,k):
        return next((m for t,m in reversed(self.published) if t<=k),None)
def fit(env,seed,limit=512,repeat=1,pflip=0,**opts):
    a=Agent(feedback_for(env,pflip,seed+10000000),limit,seed,repeat,**opts)
    a.learn()
    return a
def indistinguishable(p,q):
    # Offline check. Returns None iff all future outputs on all 64 cards match.
    deq=deque([(0,0,())]);reached={(0,0)}
    while deq:
        i,j,w=deq.popleft()
        if p.O[i]!=q.O[j]:
            return w
        for a in ALPHA:
            z=p.T[i][a],q.T[j][a]
            if z not in reached:reached.add(z);deq.append((*z,w+(a,)))
    return None
def exact(p,q):return q is not None and indistinguishable(p,q) is None
def reachable(m):
    seen={0};q=[0]
    for i in q:
        for j in m.T[i]:
            if j not in seen:seen.add(j);q.append(j)
    return len(q)==m.n
def minimal(m):
    # Exact number of output-distinguishable state classes for a finite machine.
    colors=m.O;cnt=len(set(colors))
    while True:
        codes={};new=[]
        for k in range(m.n):
            v=(colors[k],)+tuple(colors[j] for j in m.T[k])
            new.append(codes.setdefault(v,len(codes)))
        if len(codes)==cnt:return cnt
        colors=new;cnt=len(codes)
def make(n,rng,mixed=False,perm=True):
    while True:
        if perm:cols=[rng.sample(range(n),n) for _ in ALPHA]
        else:cols=[rng.choices(range(n),k=n) for _ in ALPHA]
        if not any(i==x for col in cols for i,x in enumerate(col)):continue
        mat=tuple(zip(*cols))
        u=14+2*rng.randrange(15)
        if mixed:out=tuple(rng.choices(range(14,44),k=n))
        else:out=tuple(rng.sample([u]*(n//2)+[u+1]*(n-n//2),n))
        m=FSM(mat,out)
        if not reachable(m) or minimal(m)!=n:continue
        return m
def suite(N=100,seed=540031,ns=(2,4,6,8),mixed=False,perm=True):
    rng=Random(seed)
    cases=[]
    for n in ns:
        seen=set()
        while len(seen)<N:
            m=make(n,rng,mixed,perm)
            if m in seen:continue
            seen.add(m);cases.append((m,rng.randrange(1000000000)))
    return cases
def pairset(m,seed,N=24):
    """Independent balanced tests, two 48-long histories have the same last 12 events."""
    rng=Random(seed+204511459)
    test=[]
    for i in range(N):
        suffix=tuple(rng.choices(ALPHA,k=12))
        left=tuple(rng.choices(ALPHA,k=36))+suffix
        for _ in range(500):
            right=tuple(rng.choices(ALPHA,k=36))+suffix
            if m.terminal(left)!=m.terminal(right):break
        else:raise ValueError('no witnesses')
        assert m.terminal(left)==(m.terminal(right)^1)
        test.extend(((left,m.terminal(left)),(right,m.terminal(right))))
    return test
def natural(m,seed,N=80):
    rng=Random(seed+873211966)
    tests=[]
    for _ in range(N):
        w=tuple(rng.choices(ALPHA,k=rng.randrange(32,65)))
        tests.append((w,m.terminal(w)))
    return tests
def acc(q,ts):
    return 1-sum(DIFF[q.terminal(w)][j] for w,j in ts)/len(ts)
def scorelabel(q,r):return next((x for x,mm in q.published if exact(r,mm)),None)
def trials(m,seed):
    a=fit(m,seed)
    ok=exact(m,a.m)
    ts=pairset(m,seed)
    assert acc(a.published[0][1],ts)==.5
    assert acc(a.m,[(w[-12:],j) for w,j in ts])==.5
    assert max(len(w) for w,x in a.memory)<32
    return [m.n,ok,a.m.n,scorelabel(a,m),acc(a.m,ts),acc(a.m,natural(m,seed)),len(a.probes),a.mark,a.maxlen]+[int(exact(m,a.budget(z))) for z in (16,32,64,128,256,512)]
if __name__=='__main__':
    print('identification costs',Counter(map(identifycost,range(44))))
    for n in [2,4,6,8]:
        cases=suite(ns=[n])
        rows=[trials(m,t) for m,t in cases]
        print('n',n,'n=100', [round(mean(c),4) if None not in c else '-' for c in zip(*rows)])
        print('non-equivalent', [z[:9] for z in rows if not z[1]][:5])
