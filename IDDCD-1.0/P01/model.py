"""IDDCD Psychology, phase 6, P1. Illustrative mechanisms, no participant data.
Only Python's standard library is needed (Python 3.9+).
"""
from dataclasses import dataclass
from math import isfinite, prod
from typing import Optional, Tuple

def nonneg(x):
    if not isfinite(x) or x < 0:
        raise ValueError("expected finite nonnegative value")
    return x

def unit(x):
    if nonneg(x) > 1:
        raise ValueError("expected value in [0, 1]")
    return x

def clamp(x):
    return min(1.,max(0.,x))

def pressure(residual, threshold, inhibited, cognitive_accept, emotional_accept):
    """Residual need at the assessment point. Each need is scored separately."""
    for x in (residual,threshold,inhibited,cognitive_accept,emotional_accept):
        unit(x)
    shortage=max(0.,residual-threshold)
    restricted=residual*inhibited
    return shortage + restricted*(1.-cognitive_accept*emotional_accept)

def readout(d):
    """Fixed probe, calibrated to Q25 on 0..1. Cap probability only, not stock."""
    return min(1.,0.2+0.4*nonneg(d))

@dataclass(frozen=True)
class Event:
    task: str
    growth: float = 0.
    attained: Optional[float] = 0.
    other_loss: float = 0.
    def __post_init__(self):
        if self.task not in ("A","B","-"):
            raise ValueError("unknown task")
        nonneg(self.growth)
        if self.attained is not None:
            unit(self.attained)
        nonneg(self.other_loss)
        if self.task=="-" and (self.growth or self.attained!=0 or self.other_loss):
            raise ValueError("neutral trials have no update")

def move(d,event,rho=.5,rule="proportional"):
    """Release can only draw from opening balance. Independent loss follows.
    'absolute' uses an amount equal to rho in the fixed unit D0=1.
    'rising' is a sensitivity check, not an estimate of actual frequency.
    """
    nonneg(d);unit(rho)
    if event.attained is None:
        raise ValueError("unresolved experience; use bounds() instead")
    b=event.attained
    if rule=="proportional":
        release=rho*d*b
    elif rule=="absolute":
        release=min(d,rho*b)
    elif rule=="rising":
        release=rho*d*b*(d/(d+1.))
    else:
        raise ValueError(rule)
    available=d-release+event.growth
    other=min(event.other_loss,available)
    return dict(start=d,growth=event.growth,release=release,other=other,
                end=available-other)

def bounds(d,event,rho=.5):
    """Two endpoint predictions for one unresolved attainment. Not a CI."""
    bvals=[0.,1.] if event.attained is None else [event.attained]
    vals=[move(d,Event(event.task,event.growth,b,event.other_loss),rho)["end"]
          for b in bvals]
    return min(vals),max(vals)

def sequential(history,rho=.5,d0=1.,rule="proportional"):
    d=nonneg(d0)
    for event in history:
        d=move(d,event,rho,rule)["end"]
    return d

def ordered_memory(history,rho=.5,d0=1.):
    """Direct event-history evaluation. No latent balance carried forward.
    Each growth contribution is weighted by subsequent, not simultaneous, success.
    """
    unit(rho);nonneg(d0)
    if any(e.other_loss or e.attained is None for e in history):
        raise ValueError("requires known attainment, L=0")
    ret=[1-rho*e.attained for e in history]
    return d0*prod(ret)+sum(e.growth*prod(ret[j+1:]) for j,e in enumerate(history))

def unordered(history,rho=.5,d0=1.):
    """Conditional mean of the linear stock over all orders of these events.
    Exclusive growth and binary release cues only. Apply readout afterwards.
    """
    unit(rho);nonneg(d0)
    if any(e.other_loss or e.attained not in (0,1) or
           (e.attained and e.growth) for e in history):
        raise ValueError("restricted to isolated binary events")
    k=sum(int(e.attained) for e in history);q=1-rho
    return d0*q**k + sum(e.growth for e in history)*sum(q**j for j in range(k+1))/(k+1)

def parse(sequence,g=.25):
    """A+ B+ add growth; A* B* are subjectively attained; 0 is neutral."""
    nonneg(g)
    codes={"0":Event("-")}
    for label in "AB":
        codes[label+"+"]=Event(label,g)
        codes[label+"*"]=Event(label,0.,1.)
    return [codes[c] for c in sequence.split()]

def probe(history,rho=.5,target="B"):
    if target not in "AB" or len(target)!=1: raise ValueError("task")
    local=[e for e in history if e.task==target]
    return dict(shared=readout(sequential(history,rho)),
                ordered=readout(ordered_memory(history,rho)),
                unordered=readout(unordered(history,rho)),
                local=readout(sequential(local,rho)),
                absolute=readout(sequential(history,rho,rule='absolute')),
                rising=readout(sequential(history,rho,rule='rising')))

# The closed-loop example. Order of need indices: personal recognition, helping
# a peer choose. Order of actions: propose the split, let the peer choose.
Pair=Tuple[float,float]

@dataclass(frozen=True)
class State:
    needs:Pair=(.90,.40)
    expected:Tuple[Pair,Pair]=((.95,.10),(.10,.95))
    stock:float=1.

@dataclass(frozen=True)
class Response:
    actual:int
    belief:int
    attained:Optional[float]
    satisfaction:Pair
    inhibited:Pair
    cognitive:Pair
    emotional:Pair

@dataclass(frozen=True)
class Scene:
    bias:Pair
    inputs:Pair
    options:Tuple[Response,Response]
    attention:Pair=(1.,1.)
    costs:Pair=(.04,.04)

@dataclass(frozen=True)
class Settings:
    threshold:Pair=(.60,.60)
    effect:Pair=(.35,0.)
    eta:float=.30
    gamma:float=.25
    rho:float=.50

def orient(a):
    s,o=map(unit,a)
    if s+o==0:raise ValueError("no need considered")
    if s==0:return "无我"
    if o==0:return "全我"
    return "超我"

def turn(x,scene,settings=Settings(),mode="shared",past=(),initial=1.):
    if mode not in ("shared","ordered","no_effect"):raise ValueError(mode)
    k=settings
    unit(k.eta);unit(k.rho);nonneg(k.gamma);nonneg(x.stock)
    status=orient(scene.attention)
    if any(len(z)!=2 for z in [x.needs,x.expected,*x.expected,scene.attention,
                               scene.bias,scene.inputs,scene.options,scene.costs,
                               k.threshold,k.effect]):
        raise ValueError("this prototype has two actions and two needs")
    for v in x.needs+scene.inputs+k.threshold+x.expected[0]+x.expected[1]:unit(v)
    for v in scene.costs:nonneg(v)
    if not all(isfinite(v) for v in k.effect+scene.bias):raise ValueError("nonfinite")
    d=ordered_memory(past,k.rho,initial) if mode=='ordered' else x.stock
    eff=0. if mode=="no_effect" else d
    q=tuple(scene.attention[i]*max(0.,x.needs[i]+scene.bias[i]+k.effect[i]*eff)
            if x.needs[i]>0 else 0. for i in range(2))
    scores=tuple(sum(q[i]*x.expected[a][i] for i in range(2))-scene.costs[a]
                 for a in range(2))
    action=0 if scores[0]>=scores[1] else 1
    y=scene.options[action]
    if y.actual not in (0,1) or y.belief not in (0,1):raise ValueError("binary cues")
    for v in y.satisfaction+y.inhibited+y.cognitive+y.emotional:unit(v)
    if action==1 and y.attained!=0:raise ValueError("no own control attempt")
    if y.attained is None:raise ValueError("unresolved attainment: branch first")
    residual=tuple(x.needs[i]*(1-y.satisfaction[i]) for i in range(2))
    ps=tuple(pressure(residual[i],k.threshold[i],y.inhibited[i],
                      y.cognitive[i],y.emotional[i]) for i in range(2))
    new_ev=Event('A' if action==0 else 'B',k.gamma*sum(ps),y.attained)
    updated=move(d,new_ev,k.rho)
    next_d=ordered_memory(tuple(past)+(new_ev,),k.rho,initial) if mode=='ordered' else updated["end"]
    nv=list(x.expected)
    nv[action]=tuple((1-k.eta)*nv[action][i]+k.eta*y.satisfaction[i] for i in range(2))
    needs=tuple(clamp(residual[i]+scene.inputs[i]) for i in range(2))
    result=State(needs,tuple(nv),next_d)
    log=dict(orientation=status,needs=x.needs,expectations=x.expected,bias=scene.bias,
             attention=scene.attention,priority=q,scores=scores,
             action=['propose','defer'][action],actual=y.actual,belief=y.belief,
             experienced=y.attained,satisfaction=y.satisfaction,remaining=residual,
             pressure=ps,**updated,next_needs=result.needs,next_expected=result.expected)
    return result,log,new_ev

def loop(scenes,mode='shared',settings=Settings(),initial=State()):
    state=initial;past=[];trace=[]
    for number,scene in enumerate(scenes,1):
        state,log,item=turn(state,scene,settings,mode,past,initial.stock)
        trace.append(dict(step=number,mode=mode,**log));past.append(item)
    return trace

def additive(history,rho=.5,decay=.8):
    """Additive lag baseline, calibrated to immediate single events."""
    unit(rho);unit(decay)
    if any(e.other_loss or e.attained is None for e in history):
        raise ValueError("this baseline requires L=0 and known B")
    return clamp(.6+.4*sum(decay**j*(e.growth-rho*e.attained)
                          for j,e in enumerate(reversed(history))))

def contrast(rho=.5,g=.25,source='A',decay=.8):
    """Two sequences of interest and five temporal controls. Probe always on B."""
    if source not in ('A','B'):raise ValueError("source")
    p=source+'+'
    codes={'PS':p+' B* 0','SP':'B* '+p+' 0','P0':p+' 0 0','0P':'0 '+p+' 0',
           'S0':'B* 0 0','0S':'0 B* 0','00':'0 0 0'}
    rows={}
    for key,code in codes.items():
        events=parse(code,g)
        rows[key]=probe(events,rho)
        rows[key]['additive']=additive(events,rho,decay)
    stats={}
    for key in rows['00']:
        y={k:rows[k][key] for k in rows}
        first=y['PS']-y['P0']-y['0S']+y['00']
        second=y['SP']-y['S0']-y['0P']+y['00']
        stats[key]=dict(raw=y['SP']-y['PS'],early_pressure=first,
                        late_pressure=second,adjusted=second-first)
    return dict(codes=codes,rows=rows,contrasts=stats)
