"""P4. Constructed learning and adaptation experiments. Python 3.9+, no dependencies."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations,product
from math import prod, inf
from .p3 import Need,pressure,integrate,one

@dataclass(frozen=True)
class Adapt:
    cognitive:float=.4
    emotional:float=.1
    target:float=1.
    residual:float=.5
    theta:float=.6
    restriction:float=1.
    def __post_init__(self):
        for v in vars(self).values():one(v)

def adapt_step(a,c,e,d):
    # Restriction now, updates only affect the next event.
    n=Need(a.residual,a.theta,a.restriction,one(c),one(e))
    p=pressure((n,),0.,0.)['pressure']
    flow=integrate(d,40*p,0.)
    return dict(c=c,e=e,pressure=p,growth=flow['growth'],stock=flow['end'],
        next_c=c+a.cognitive*(a.target-c),next_e=e+a.emotional*(a.target-e))

def track(n,a=Adapt(),d=100.,c=0.,e=0.):
    for i in range(n):
        z=adapt_step(a,c,e,d)
        yield dict(event=i+1,**z)
        c,e,d=z['next_c'],z['next_e'],z['stock']

def harmonic(n):
    """An alternative trajectory for acceptance; its increments form a harmonic series."""
    d=100.
    for j in range(1,n+1):
        c=(1-1/j)**.5
        z=adapt_step(Adapt(),c,c,d)
        d=z['stock']
        yield dict(event=j,c=c,e=c,pressure=z['pressure'],growth=z['growth'],stock=d)

def sum_geometric(r,n):
    return n if r==1 else (1-r**n)/(1-r)

def analytic(a,n,initial=100.):
    """Exact finite sum for the constant-target, zero-acceptance start."""
    x=1-a.cognitive;y=1-a.emotional
    factor=n*(1-a.target**2)+a.target**2*(sum_geometric(x,n)+sum_geometric(y,n)-sum_geometric(x*y,n))
    return initial+40*(n*max(0,a.residual-a.theta)+a.residual*a.restriction*factor)

def limit(a,initial=100.):
    if a.residual>a.theta:return inf
    if a.residual*a.restriction==0:return initial
    if min(a.cognitive,a.emotional)==0 or a.target<1:return inf
    x,y=a.cognitive,a.emotional
    return initial+40*a.residual*a.restriction*(1/x+1/y-1/(x+y-x*y))

# Six binary cues; half the input space is sealed for transfer.
PAIRS=tuple(combinations(range(6),2))
CUBE=tuple(product((-1,1),repeat=6))
TRAIN=tuple(x for x in CUBE if prod(x)==1)
TEST=tuple(x for x in CUBE if prod(x)==-1)
def features(x):
    return tuple(x[i]*x[j] for i,j in PAIRS)
PHI={x:features(x) for x in CUBE}  # Used by task generation / scoring only.
BASIC={x:(1,)+x for x in CUBE}
def h(s):
    return int.from_bytes(sha256(s.encode('ascii')).digest()[:8],'big')
def order(seed):
    return tuple(sorted(TRAIN,key=lambda x:h('order/%d/%s'%(seed,x))))
def choice(z):
    return 1 if z>=0 else -1
def dot(a,b):
    return sum(x*y for x,y in zip(a,b))
def k2(a,b):
    return (dot(a,b)**2-6)//2
def label(x,key,sign):
    return PHI[x][key]*sign

@dataclass(frozen=True)
class Case:
    key:int=0
    sign:int=1
    seed:int=0
    noise:float=0.
    def __post_init__(self):
        if self.key not in range(15) or self.sign not in (-1,1):raise ValueError('invalid task')
        one(self.noise)
    def history(self):
        seq=order(self.seed)
        # Exogenous flips are fixed for each task, true rule direction, order and item.
        return tuple((x,label(x,self.key,self.sign)*(-1 if h('flip/%s/%s/%s/%s'%(self.key,self.sign,self.seed,x))<self.noise*(2**64) else 1)) for x in seq)

@dataclass(frozen=True)
class Policy:
    trigger:str='failures'
    budget:float=4.
    adaptation:Adapt=Adapt()
    hold:int=4
    errors_allowed:int=0
    minimum:int=6
    cached:bool=False
    reset_after:int=0
    def __post_init__(self):
        if self.trigger not in ('failures','pressure','always','never'):raise ValueError('gate')
        if not (0<=self.budget<1e8 and self.hold>=1 and 0<=self.errors_allowed<self.hold and self.minimum>0 and self.reset_after>=0):raise ValueError('policy settings')

def update(scores,features,y):
    for i,z in enumerate(features):scores[i]+=y*z

def best(scores):
    i=max(range(len(scores)),key=lambda j:abs(scores[j]))
    return (i,choice(scores[i]))

def pick_pair(scores,basic,n):
    """No knowledge of the true pair. Require unique leader, >=75% fit, better than any single."""
    j,sgn=best(scores);u=abs(scores[j])
    if 2*u<n or u<=max(map(abs,basic)) or sum(abs(v)==u for v in scores)>1:return None
    return j,sgn

def pair_score(history):
    scores=[0]*15
    for x,y in history:update(scores,features(x),y)
    return scores

def apply(rule,x,pair=True):
    if not pair:return BASIC[x][rule[0]]*rule[1]
    i,j=PAIRS[rule[0]]
    return rule[1]*x[i]*x[j]

def render_rule(rule):
    if rule is None:return '-'
    i,j=PAIRS[rule[0]]
    return ('+' if rule[1]==1 else '-')+'x%d*x%d'%(i+1,j+1)

def policy_score(rule,key,s):
    if rule is None or rule[0]!=key:return .5
    return float(rule[1]==s)

class Learner:
    """No true key, sign, test labels or future observations are available to this class."""
    def __init__(self,policy=Policy()):
        self.policy=policy
        self.c=self.e=0.;self.stock=100.;self.misses=0;self.time=0
        self.opens=[];self.promotions=[];self.resets=[];self.rejections=0
        self.work=0;self.miss_base=0;self.d_base=100.
        self.clear()
    def clear(self):
        self.basic=[0]*7
        self.cached=[0]*15 if self.policy.cached else None
        self.history=[];self.rule=self.candidate=None
        self.checked=self.bad=self.streak=0;self.opened=False
    def act(self,x):
        if self.rule is not None:return apply(self.rule,x)
        return apply(best(self.basic),x,False)
    def ready(self):
        p=self.policy
        if p.trigger=='failures':return self.misses-self.miss_base>=p.budget
        if p.trigger=='pressure':return (self.stock-self.d_base)/20.>=p.budget-1e-12
        return p.trigger=='always'
    def observe(self,x,action,correct):
        # Learner sees its binary choice and yes/no feedback only.
        p=self.policy
        if x not in BASIC or action not in (-1,1) or type(correct) is not bool:raise ValueError('observation')
        self.time+=1
        y=action if correct else -action
        if not correct:
            self.misses+=1
            z=adapt_step(p.adaptation,self.c,self.e,self.stock)
            self.c,self.e,self.stock=z['next_c'],z['next_e'],z['stock']
        if self.rule is not None:
            self.streak=0 if correct else self.streak+1
            if p.reset_after and self.streak>=p.reset_after:
                self.resets.append(self.time)
                self.clear();self.miss_base=self.misses;self.d_base=self.stock
                return 'reset'
            return 'active'
        self.history.append((x,y));update(self.basic,BASIC[x],y)
        if p.cached:
            update(self.cached,features(x),y);self.work+=15
        if not self.opened and self.ready():
            self.opened=True;self.opens.append(self.time)
        if self.candidate is not None:
            self.checked+=1
            self.bad+=int(apply(self.candidate,x)!=y)
            if self.checked==p.hold:
                if self.bad<=p.errors_allowed:
                    self.rule=self.candidate;self.candidate=None
                    self.promotions.append(self.time)
                    return 'promote'
                self.candidate=None;self.rejections+=1
                return 'reject'
            return 'check'
        if self.opened and len(self.history)>=p.minimum:
            if p.cached:scores=self.cached
            else:
                scores=pair_score(self.history);self.work+=15*len(self.history)
            self.candidate=pick_pair(scores,self.basic,len(self.history))
            if self.candidate is not None:
                self.checked=self.bad=0
                return 'propose'
            return 'search'
        return 'collect'

def fit(history,policy=Policy(),log=False,learner=None):
    model=learner if learner is not None else Learner(policy)
    rows=[]
    for x,y in history:
        action=model.act(x)
        status=model.observe(x,action,bool(action==y))
        if log:rows.append(dict(t=model.time,x=''.join('+' if v>0 else '-' for v in x),action=action,
            feedback=int(action==y),observed_label=y,phase=status,misses=model.misses,
            stock=model.stock,proposal=render_rule(model.candidate),active=render_rule(model.rule),
            checked=model.checked,work=model.work))
    return model,rows

def evaluate(model,case,domain=TEST):
    return sum(model.act(x)==label(x,case.key,case.sign) for x in domain)/len(domain)
def full_accuracy(scores,case,domain=TEST):
    return sum(choice(dot(scores,PHI[x]))==label(x,case.key,case.sign) for x in domain)/len(domain)
