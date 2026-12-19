"""Five positions, distinct goal evidence, separate initiative, allocation and lapse."""
from dataclasses import dataclass
import numpy as np


def clip(x):
    return np.clip(x,0.,1.)


def unit(x,shape):
    a=np.broadcast_to(np.asarray(x,float),shape)
    if not np.all((0<=a)&(a<=1)):
        raise ValueError('expected finite values in [0,1]')
    return a


def initiate(base, activation, novelty, *, direct=.5, gain=.40, cost=.30, lapse=0.):
    """Probability of paying a cost. No sigmoid tail for an unmotivated action.
    direct=0, 1, .5: need-gated, direct, mixed. gain=0: matched no bonus.
    """
    base,n,u=np.broadcast_arrays(np.asarray(base,float),activation,novelty)
    args=(direct,gain,lapse)
    if not all(0<=v<=1 for v in args) or not np.isfinite(cost) or cost<=0:
        raise ValueError('invalid policy')
    if not np.all((0<=base)&np.isfinite(base)&(0<=n)&(n<=1)&(0<=u)&(u<=1)):
        raise ValueError('invalid state')
    drive=base+gain*u*(direct+(1.-direct)*n)
    p=drive/(drive+cost)
    return p+(1.-p)*lapse,p


def orientation(self_weight,other_weight):
    """Consideration is defined before outcomes. Missing/zero evidence is unknown."""
    if self_weight is None or other_weight is None:
        return None
    if not all(np.isfinite(w) and w>=0 for w in (self_weight,other_weight)):
        raise ValueError('negative/nonfinite weight')
    if self_weight+other_weight==0:
        return None
    if other_weight==0:return '全我'
    if self_weight==0:return '无我'
    return '超我'


def mutual(active_a,active_b,met_a,met_b,link_ab,link_ba):
    """Simultaneous, scoped necessary conditions. None preserves non-identification."""
    items=[active_a,active_b,met_a,met_b,link_ab,link_ba]
    if any(v is not None and not bool(v) for v in items):return False
    if any(v is None for v in items):return None
    return True


@dataclass(frozen=True)
class Parameters:
    direct: float=.5
    bonus: float=.4
    cost: float=.30
    lapse: float=.0
    stock: str='balance'
    other: float=.45
    def __post_init__(self):
        if self.stock not in ('balance','trace','off'):
            raise ValueError('stock')
        if not 0<=self.other<=1:raise ValueError('orientation weight')
        initiate(0.,0.,0.,direct=self.direct,gain=self.bonus,cost=self.cost,lapse=self.lapse)


class Person:
    # First four positions concern the individual; the fifth is their need to help.
    names=('生理','安全','认可','尊重','满足他人')
    def __init__(self,n,params=Parameters()):
        self.n,self.cfg=n,params
        shape=(n,5)
        self.need=np.broadcast_to([.15,.22,.68,.38,.72],shape).copy()
        self.value=np.broadcast_to([0.,.65,.55,.5,.5],shape).copy()
        self.affect=np.zeros(shape)
        self.habit=np.zeros(shape)
        self.adapt=np.zeros(shape)
        self.standard=np.zeros(shape)
        self.stock=np.zeros(n)
        self.pending=None

    def begin(self,cue=0.,susceptibility=1.,restraint=0.,accept_action=1.):
        if self.pending is not None:raise RuntimeError('missing outcome')
        shape=self.need.shape
        cue=unit(cue,shape)
        r=unit(restraint,shape)
        b=1-(1-self.need)*(1-cue)
        back=.85*unit(susceptibility,shape)*(self.stock/(1+self.stock))[:,None]
        cross=(self.standard.sum(1,keepdims=True)-self.standard)/4
        influence=clip(back*(1+.18*cross))
        act=clip(b+(1-b)*np.maximum(0.,influence-.08))
        effort=act*(1+.45*self.standard+.25*self.habit)*(1-.65*r)
        w=np.array([.15,.2,.4,.25,0])*(1-self.cfg.other)
        w[4]=self.cfg.other
        base=(effort*clip(self.value+.22*self.affect))@w
        self.pending=dict(act=act,base=base,n=clip(act@w),restraint=r,
                          accept_action=unit(accept_action,shape),influence=influence,
                          threshold=1+.8*self.standard,opening=self.stock.copy())
        return self.pending

    def finish(self,supply,*,experience,accept_cog=.75,accept_em=.7,
               replenish=(.045,.06,.12,.08,.14),observe=True):
        """Actual supply, designated release experience and observed feedback differ."""
        p=self.pending
        if p is None:raise RuntimeError('call begin first')
        shape=self.need.shape
        supply=unit(supply,shape)
        z=unit(experience,(self.n,))
        c,e=unit(accept_cog,shape),unit(accept_em,shape)
        replenish=unit(replenish,shape)
        seen=unit(observe,shape)
        a=p['act']
        sat=clip(supply/p['threshold'])
        raw=a*(1-sat)
        rejection=.08+.70*.92*(1-c*e)
        conflict=.55*p['restraint']*(1-p['accept_action'])
        pressure=np.maximum(0,raw-self.adapt)*(rejection+(1-rejection)*conflict)
        self.adapt=.86*self.adapt+.14*np.minimum(raw,.16)
        gen=.55*pressure.sum(1)
        rel=.65*z*self.stock
        loss=np.zeros(self.n)
        if self.cfg.stock=='trace':
            loss=.24*self.stock
            rel[:]=0
        if self.cfg.stock=='off':
            gen[:]=0
            rel[:]=0
            loss=self.stock.copy()
        self.stock=np.maximum(0,self.stock+gen-rel-loss)
        self.standard=clip(self.standard+.14*p['influence']*(a>0)*(1-self.standard)-.025*sat*self.standard)
        self.habit=clip(.985*self.habit+.18*z[:,None]*a*(1-self.habit))
        # Prediction and affect have different time scales. No reply is not a wrong answer.
        surprise=sat-self.value
        self.value+=seen*.30*surprise
        self.affect+=seen*.08*(np.tanh(2.5*surprise)-self.affect)
        self.need=clip(self.need*(1-sat)+replenish)
        self.pending=None
        return dict(**p,sat=np.where(a>0,sat,np.nan),pressure=pressure,generation=gen,
                    release=rel,loss=loss,closing=self.stock.copy())
