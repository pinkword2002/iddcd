"""IDDCD 1.1-B. Batched causal step, one row per episode, one column per goal.
These equations are hypotheses. No data from people are used.
"""
from dataclasses import dataclass
import numpy as np


def clip(x):
    return np.clip(x, 0., 1.)


def sigmoid(x):
    return 1/(1+np.exp(np.clip(-x, -600, 600)))


@dataclass(frozen=True)
class Rules:
    mode: str = 'stock'       # stock, off, trace or replay
    gain: float = .85
    production: float = .55
    release: float = .65
    memory: float = .76
    threshold: float = .08    # minimum influence for waking an otherwise inactive goal
    mutation: float = .14
    floor: float = .08
    cross: float = .18        # signed link to the other goal
    def __post_init__(self):
        if self.mode not in ('stock','off','trace','replay'):
            raise ValueError('unknown mode')
        for k,v in vars(self).items():
            if k!='mode' and not (-1. if k=='cross' else 0.) <= v <= 1.:
                raise ValueError(k)


class Process:
    """Inputs except 'attained' and 'loss' are scalars or broadcast to [n,2].
    Call start before observing outcomes, then finish exactly once.
    'awareness' only controls readout. A==0 is distinct from missing report.
    """
    def __init__(self,n,rules=Rules()):
        if not isinstance(n,int) or n<1:
            raise ValueError('n')
        self.r = rules
        self.n = n
        self.stock = np.zeros(n)
        self.m = np.zeros((n,2))   # learned shift of satisfaction standard
        self.habit = np.zeros_like(self.m)
        self.history = []
        self.pending = None

    def _u(self,x,scalar=False):
        a = np.broadcast_to(np.asarray(x,float),(self.n,) if scalar else self.m.shape)
        if not np.all((a>=0)&(a<=1)):
            raise ValueError('input outside [0,1] or unknown')
        return a

    def level(self):
        if self.r.mode!='replay':
            return self.stock.copy()
        # Direct sum of event contributions. No running balance in replay mode.
        total, keep = np.zeros(self.n), np.ones(self.n)
        for g,ret in reversed(self.history):
            total += keep*g
            keep *= ret
        return total

    def start(self,cue,*,susceptibility=1.,regulation=0.,awareness=1.):
        if self.pending is not None:
            raise RuntimeError('previous round incomplete')
        r=self.r
        base=self._u(cue)
        susceptibility=self._u(susceptibility)
        reg=self._u(regulation)
        aware=self._u(awareness)
        level=self.level()
        # Transfer is not normalized across targets. Zero susceptibility permits latency.
        direct=r.gain*susceptibility*(level/(1+level))[:,None]
        influence=clip(direct*(1+r.cross*self.m[:,::-1]))
        wake=np.maximum(0.,influence-r.threshold)
        act=clip(base+(1-base)*wake)
        demand=1+.8*self.m
        # A habit changes the route pursued only when that goal has been activated.
        effort=act*(1+.45*self.m+.25*self.habit)*(1-.65*reg)
        state=dict(opening=level,act=act,reported=np.where(aware>0,act,np.nan),
                   effort=effort,standard=demand,influence=influence,
                   mutation=self.m.copy(),habit=self.habit.copy())
        self.pending=state
        return state

    def finish(self,supply,*,accept_cog=0.,accept_em=0.,accept_act=1.,
               restraint=0.,denial=0.,attained=0.,loss=0.,floor=None):
        """attained = experienced attainment of the designated target, not generic reward.
        Supply is in units of pre-change demand (0..1.8). Loss is a bounded external amount.
        """
        if self.pending is None:
            raise RuntimeError('call start before finish')
        r,x=self.r,self.pending
        s=np.broadcast_to(np.asarray(supply,float),self.m.shape)
        if not np.all((s>=0)&(s<=1.8)):
            raise ValueError('supply')
        ac,ae,aa,b,v,k=[self._u(a) for a in (accept_cog,accept_em,accept_act,
                            restraint,denial,r.floor if floor is None else floor)]
        z=self._u(attained,True)
        loss=np.broadcast_to(np.asarray(loss,float),(self.n,))
        if np.any(~np.isfinite(loss)) or np.any(loss<0) or (r.mode=='replay' and np.any(loss)):
            raise ValueError('loss requires nonnegative amounts and recursive mode')
        active=x['act']>0
        sat=clip(s/x['standard'])
        # Non-overlapping acceptance of state vs chosen restraint; saturation through product.
        unaccepted=k+.70*(1-k)*(1-ac*ae)
        conflict=1-(1-.55*b*(1-aa))*(1-.65*v*(1-ae))
        pressure=x['act']*(1-sat)*(unaccepted+(1-unaccepted)*conflict)
        # Repeated achievement reinforces a strategy. Do not equate any success with release.
        g=r.production*pressure.sum(axis=1)
        d=x['opening']
        rel=r.release*d*z
        if r.mode=='off':
            g=np.zeros_like(g)
        if r.mode=='trace':
            # Alternative: leaky memory of pressure with no target-specific release.
            rel=np.zeros_like(d)
            loss=(1-r.memory)*d
        other=np.minimum(loss,d-rel+g)
        if r.mode=='replay':
            self.history.append((g.copy(),1-r.release*z))
        else:
            self.stock=np.maximum(0,d-rel+g-other)
        self.m=clip(self.m+r.mutation*x['influence']*(x['act']>0)*(1-self.m))
        self.habit=clip(self.habit+.18*z[:,None]*x['act']*(1-self.habit))
        self.pending=None
        return dict(**x,satisfaction=np.where(active,sat,np.nan),pressure=pressure,
                    growth=g,release=rel,other=other,closing=self.level(),
                    next_mutation=self.m.copy(),next_habit=self.habit.copy())
