"""One student, partner, and classroom per independent simulation row.
Separate recognition, protection, respect, help and actual need relief.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from .dynamics import Parameters,Person,initiate,clip
from .rules import Environment,Pathway,RuleBank
from .state import Feedback


@dataclass(frozen=True)
class Design:
    seed:int=121921
    degree:int=2
    noise:float=.05
    response:float=.72
    slots:int=2
    adaptation:bool=True
    context_change:bool=False
    def __post_init__(self):
        if not (0<=self.response<=1 and self.degree in (2,3) and self.slots in (0,1,2,3)):
            raise ValueError('design')


class Community:
    """No historical log is an input. Tracing is optional and external."""
    def __init__(self,n,design=Design(),params=Parameters(),path=None):
        self.spec=design
        self.agent=Person(n,params)
        self.n=n
        self.env=Environment(n,design.seed,design.degree,design.noise)
        self.path=path or Pathway(slots=design.slots)
        self.rules=RuleBank(n,self.path)
        self.context=np.full(n,design.response)
        self.partner=np.full(n,.75)
        self.feedback=Feedback(n,1)
        self.t=0
        # Separate streams for learner, external responses and protocol.
        val=np.random.default_rng(design.seed+200000).random((3,32,n))
        self.select,self.response,self.lapses=val
        self.working=np.zeros(n)
        self.orientation=np.full(n,params.other)
        self.effort=np.zeros(n,int)
        self.joint=np.zeros(n,int)
        self.last=np.zeros(n,bool)

    def advance(self,*,force=None,freeze=False):
        if self.t>=32:raise ValueError('32 opportunities')
        a,w,b,t=self.agent,self.env,self.rules,self.t
        c=a.cfg
        # Fixed basal sharing weight, with selective modulation by the partner's need.
        stim=np.zeros_like(a.need)
        stim[:,4]=.35*self.partner
        stim[:,2]=.12*(1-self.context)
        p=a.begin(stim,restraint=.18,accept_action=.87)
        fb=self.feedback.signals()
        shake=fb['trace'][:,0]
        u=clip(fb['uncertainty'][:,0]+.20*fb['variation'][:,0]+.20*fb['gap'][:,0])
        base=np.maximum(0.,p['base']*(1-.18*shake)+.04*fb['affect'][:,0]*p['n'])
        prob,intent=initiate(base,p['n'],u,direct=c.direct,gain=c.bonus,
                             cost=c.cost,lapse=c.lapse)
        deliberate=self.select[t]<intent
        spontaneous=(~deliberate)&(self.lapses[t]<c.lapse)
        go=deliberate|spontaneous
        if force is not None:go=np.broadcast_to(np.asarray(force,bool),go.shape)
        # Capacity per phase. A rest replenishes the physiological component.
        capacity=np.maximum(0,self.path.slots-(a.need[:,0]>.80).astype(int))
        distractions=clip(.2+.40*p['act'][:,2]+.16*shake)
        ix=b.choose(w.offer(b.seen),capacity*go)
        pred=b.predict(ix)
        right=go&w.evaluate(b.seen,ix,pred)
        reply=go&(self.response[t]<self.context)
        useful=right&(self.partner>0)
        # Without speaking there would be no reply; without the partner's
        # request no relevant help can be delivered. A pair-level proxy only.
        pair=useful&reply&(p['act'][:,2]>0)&(p['act'][:,4]>0)
        self.joint+=pair
        self.effort+=b.last_query_cost*go
        if not freeze:
            b.update(ix,pred,right,go,capacity,distraction=distractions)
            self.feedback.update(np.where(go,0,-1),right)
        supply=np.column_stack([~go,np.where(go,.45+.55*reply,.85),
                                reply,right&reply,useful]).astype(float)
        # Experience proxy is explicit. It can be switched independently in Person.
        outcome=a.finish(supply,experience=(reply&right).astype(float),
                         observe=np.broadcast_to(go[:,None],a.need.shape))
        self.partner=clip(self.partner*(~useful)+.14)
        if self.spec.adaptation:
            self.context=clip(.8*self.context+.16*self.spec.response+.04*right)
        if self.spec.context_change and t==15:
            self.context=1-self.context
        self.t+=1
        self.last=go.copy()
        return dict(round=t+1,willing=prob,intent=intent,go=go,lapse=spontaneous if force is None else np.zeros(self.n,bool),
            recognition=p['act'][:,2],help=p['act'][:,4],novelty=u,
            response=reply,correct=right,partner_met=useful,pair=pair,distraction=distractions,
            opening=p['opening'],growth=outcome['generation'],release=outcome['release'],
            balance=outcome['closing'],resource=capacity,post_response=self.context.copy(),
            practiced=b.seen.copy(),compiled=b.first>0,reported=b.first_report>0,
            acquired=b.licensed.copy(),trace=shake,affect=fb['affect'][:,0],
            rule=b.current.copy())

    def run(self,rounds=32,trace=False):
        events=[]
        for _ in range(rounds):
            d=self.advance()
            if trace:
                events.append({k:float(v[0]) if isinstance(v,np.ndarray) else v for k,v in d.items()})
        return events
