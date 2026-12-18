"""IDDCD P3. Research hypotheses; no participant data. Pure Python >=3.9.
Each row is one interval, with inputs fixed until the next boundary.
The short-lived state s models the expression of a change, not a full personality.
"""
from dataclasses import dataclass, field, replace
from math import exp, expm1, isfinite, log, prod, fsum
from typing import Optional, Tuple, Dict

def positive(x):
    if not isfinite(x) or x < 0:
        raise ValueError('expected finite nonnegative input')
    return x

def one(x):
    if positive(x)>1:raise ValueError('expected input in [0,1]')
    return x

@dataclass(frozen=True)
class Need:
    residual:float=.0
    threshold:float=.60
    restricted:float=.0
    acceptance:float=.0
    emotional:float=.0
    link:float=.0
    def __post_init__(self):
        for x in vars(self).values():one(x)

@dataclass(frozen=True)
class Config:
    amp:float=1.
    kappa:float=.8
    rho:float=.5
    gamma:float=40.
    rate:float=-log(.7)
    recall:float=.5
    rule:str='both'
    timing:str='continuous'
    def __post_init__(self):
        for x in self.kappa,self.rho,self.recall:one(x)
        for x in self.amp,self.gamma,self.rate:positive(x)
        if self.rule not in ('both','amp','path','base','direct','saturating'):
            raise ValueError('unknown pressure rule')
        if self.timing not in ('continuous','end'):raise ValueError('unknown timing')

@dataclass(frozen=True)
class Frame:
    needs:Tuple[Need,...]=()
    gap:float=0.
    kind:str='quiet'
    event:str=''
    psychological:Optional[bool]=None
    permission:Optional[bool]=None
    actual:Optional[bool]=None
    belief:Optional[bool]=None
    channels:Tuple[float,...]=(0.,0.,0.,0.)
    loss:float=0.
    duration:float=1.
    def __post_init__(self):
        one(self.gap);positive(self.loss)
        if positive(self.duration)==0:raise ValueError('duration')
        if len(self.channels)!=4:raise ValueError('four channels')
        for x in self.channels:one(x)
        for b in (self.actual,self.belief,self.psychological,self.permission):
            if b is not None and type(b) is not bool:raise ValueError('unknown flag')
        if self.kind not in ('quiet','goal','maintain','recall'):raise ValueError('kind')
        if (self.kind=='quiet')!= (self.event==''):raise ValueError('event label')
        if self.kind!='goal' and self.psychological is not None:raise ValueError('use goal for a new satisfaction')
        if self.kind!='recall' and self.permission is not None:raise ValueError('permission applies only to recall')

@dataclass(frozen=True)
class State:
    stock:float=100.
    trace:float=0.
    memories:Dict[str,int]=field(default_factory=dict)
    active:str=''
    scale:float=0.
    def __post_init__(self):
        positive(self.stock);one(self.trace);one(self.scale)
        if self.active and self.active not in self.memories:raise ValueError('no recorded satisfaction')
        if any(type(v) is not int or v<0 for v in self.memories.values()):raise ValueError('recall count')

def pressure(needs,gap,trace,c=Config()):
    """P1 residual need terms, with distinct direct amplification and mediated obstruction."""
    one(gap);one(trace)
    base=indirect=0.
    detail=[]
    for u in needs:
        raw=max(0.,u.residual-u.threshold)
        f=u.residual*(1-u.acceptance*u.emotional)
        b=raw+f*u.restricted
        effective=u.restricted+(1-u.restricted)*c.kappa*trace*u.link
        add=f*(effective-u.restricted)
        base+=b;indirect+=add
        detail.append((b,add,effective))
    mediated=indirect if c.rule in ('both','path') else 0.
    p=base+mediated
    if c.rule in ('amp','both'):extra=c.amp*gap*p
    elif c.rule=='direct':extra=c.amp*gap*.5
    elif c.rule=='saturating':extra=c.amp*gap*min(2*p,.5)
    else:extra=0.
    return {'base':base,'mediated':mediated,'amplified':extra,'pressure':p+extra,
            'need_detail':detail}

def integrate(d,production,rate,dt=1.,loss=0.,timing='continuous'):
    """Exact solution when input rates are constant. 'end' settles all growth at end as in P1."""
    for x in d,production,rate,dt,loss:positive(x)
    if timing not in ('continuous','end'):raise ValueError('timing')
    x=rate*dt
    if not isfinite(x) or not isfinite(production*dt):raise ValueError('input overflow')
    # Fraction of within-interval growth retained, using a stable small-rate computation.
    phi=1. if x==0 or timing=='end' else -expm1(-x)/x
    retention=exp(-x)
    g=production*dt
    new=d*retention+g*phi
    if not isfinite(new):raise ValueError('stock overflow')
    r=d*(-expm1(-x))+g*max(0.,1-phi)
    other=min(new,loss)
    return dict(start=d,growth=g,release=r,other=other,end=new-other,
                retained=retention,retained_growth=g*phi)

def gate(state,frame,c):
    """Goal, uninterrupted maintenance and a new recall episode are distinct.
    No implication from objective outcome or reported belief to psychological satisfaction.
    """
    mem=state.memories.copy()
    name=frame.event
    scale=0.
    if frame.kind=='goal':
        if frame.psychological is None:raise ValueError('unknown psychological satisfaction; compare both branches')
        if name in mem:raise ValueError('use a fresh label for each new event')
        if frame.psychological:
            mem[name]=0;scale=1.
    elif frame.kind=='maintain':
        if name==state.active:scale=state.scale
    elif frame.kind=='recall':
        if frame.permission is None:raise ValueError('recall eligibility unresolved; compare both branches')
        if name==state.active:raise ValueError('use maintain for an uninterrupted episode')
        if frame.permission and name in mem and max(frame.channels)>0:
            mem[name]+=1
            scale=c.recall**mem[name]
    if max(frame.channels)==0:scale=0.
    return mem,scale

def tick(s,f,c=Config()):
    p=pressure(f.needs,f.gap,s.trace,c)
    mem,scale=gate(s,f,c)
    activation=max(f.channels)
    v=c.rate*activation*scale
    out=integrate(s.stock,c.gamma*p['pressure'],v,f.duration,f.loss,c.timing)
    # Gap updates the next interval; expression decays without destroying the memory record.
    retention=c.rho**f.duration
    t1=min(1.,max(0.,retention*s.trace+(1-retention)*f.gap))
    after=State(out['end'],t1,mem,f.event if scale>0 else '',scale)
    log=dict(kind=f.kind,event=f.event,gap=f.gap,duration=f.duration,pre_trace=s.trace,
             post_trace=t1,actual=f.actual,belief=f.belief,psychological=f.psychological,
             activation=activation,scale=scale,rate=v,**p,**out)
    return after,log

def run(frames,c=Config(),initial=None):
    s=initial if initial is not None else State()
    out=[]
    for i,f in enumerate(frames):
        s,record=tick(s,f,c);out.append(dict(t=i,**record))
    return out

def replay(log,initial=100.):
    """Expansion in ordered events. L is the actual other loss, not the requested loss."""
    mult=[x['retained'] for x in log]
    return initial*prod(mult)+fsum((row['retained_growth']-row['other'])*prod(mult[j+1:])
                                    for j,row in enumerate(log))

def legacy_probe(d):
    """P1 illustrative link with stock unit multiplied by 100, no fitting."""
    return min(1.,.2+.4*positive(d)/100)
