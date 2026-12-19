"""One step of the research extension. All state is per agent except frozen
forecast parameters and the meta-prior trained on disjoint classrooms."""
from dataclasses import dataclass
import numpy as np
from dynamics import Process, Rules, sigmoid

EXPERTS = ('delta', 'beta', 'switch', 'direct', 'latent')

@dataclass(frozen=True)
class Policy:
    expectation: str = 'delta'
    bonus: float = 0.
    cost: float = .30
    incentive: str = "information"
    def __post_init__(self):
        if self.expectation not in (*EXPERTS, 'meta', 'uniform', 'history'):
            raise ValueError('unknown expectation')
        if self.incentive not in ('information','flat','count'):raise ValueError('bad incentive')
        if not (0 <= self.bonus <= 1 and 0 <= self.cost <= 1):
            raise ValueError('bonus or cost outside [0,1]')

class Meta:
    """Exponentiated expert scores across previous classrooms, separately per goal."""
    def __init__(self, eta=8.):
        self.eta=eta
        self.logits=np.zeros((len(EXPERTS),2))
    def prior(self):
        p=np.exp(self.logits-self.logits.max(0))
        return p/p.sum(0)
    def finish_task(self, predictions, outcomes):
        # Observed query examples only. No hidden or unanswered labels.
        y=np.asarray(outcomes,float)
        p=np.clip(np.asarray(predictions,float),1.e-6,1-1.e-6)
        if p.shape!=(len(y),len(EXPERTS),2) or not len(y) or y.shape!=(len(y),2):
            raise ValueError('invalid query set')
        ll=(y[:,None,:]*np.log(p)+(1-y[:,None,:])*np.log1p(-p)).mean(0)
        self.logits+=self.eta*ll
        return -ll

class Student:
    """Batch of independent learners. A call to decide precedes one feedback call.
    Two goals, receipt of a reply and giving a correct example. z is separate.
    Observation vector has no future feedback, test score, task key or hidden rate."""
    def __init__(self,warm,policy=Policy(),world=None,prior=None,rules=Rules()):
        warm=np.asarray(warm,float)
        if warm.ndim!=2 or warm.shape[1]!=2 or not np.isfinite(warm).all():
            raise ValueError('warm must be [n,2] containing initial belief and affect')
        if np.any((warm[:,0]<0)|(warm[:,0]>1)):raise ValueError('invalid initial belief')
        self.n=len(warm)
        self.cfg=policy
        self.world=world
        if world is None and policy.expectation not in EXPERTS[:3]:raise ValueError('fit the world model first')
        if prior is None and policy.expectation=='meta':raise ValueError('supply the learned prior')
        self.prior=np.full((5,2),.2) if prior is None or policy.expectation=='uniform' else np.array(prior,copy=True)
        if self.prior.shape!=(5,2) or np.any(self.prior<0) or not np.allclose(self.prior.sum(0),1):raise ValueError('invalid prior')
        self.process=Process(self.n,rules)
        self.need=np.full((self.n,2),.8)
        self.v=np.full_like(self.need,.5)
        self.e=np.zeros_like(self.need)
        self.v[:,0],self.e[:,0]=warm.T
        self.tally=2*self.v.copy()
        self.count=np.zeros((self.n,1))
        self.low=np.clip((.75-self.v)*2,0.,1.)
        self.last=np.zeros_like(self.v)
        self.did=np.zeros((self.n,1))
        self.pending=None
    def observation(self):
        p=self.process
        return np.column_stack((self.need,self.v,self.e,p.stock/(1+p.stock),p.m,p.habit,
                            self.last,self.did,self.count/(8+self.count),self.tally/(2+self.count)))
    def decide(self):
        if self.pending is not None:raise RuntimeError('missing feedback')
        obs=self.observation()
        x=self.process.start(self.need,susceptibility=[1.,.55])
        act=x['act']
        drive=np.maximum(0,.5*x['effort']+.5*np.minimum(1.,act/.10)*self.e)
        beta=self.tally/(2+self.count)
        forecasts=[self.v.copy(),beta,.75-.5*self.low]
        if self.world is not None:
            direct,latent=self.world.conditional(obs)
            forecasts.extend([direct,latent])
        forecasts=np.stack(forecasts,axis=1)
        key=self.cfg.expectation
        if key=='history':expect=self.world.history(obs)
        elif key in ('meta','uniform'):expect=(forecasts*self.prior).sum(1)
        else:expect=forecasts[:,EXPERTS.index(key)]
        # Beta-Bernoulli expected RMS change in posterior mean, scaled to [0,1].
        # No additional observation if silent, so its knowledge bonus is zero.
        learnable=6*np.sqrt(np.maximum(0,beta*(1-beta)))/(self.count+3)
        w=np.array([.7,.3])
        if self.cfg.incentive=='count':learnable=3/(self.count+3)
        if self.cfg.incentive=='flat':learnable=np.ones_like(act)
        intrinsic=self.cfg.bonus*((act*learnable)@w)
        base=(drive*expect)@w-self.cfg.cost
        prob=sigmoid((base+intrinsic)/.10)
        self.pending=dict(obs=obs,act=act,drive=drive,expected=expect,forecasts=forecasts,
                          value=base,intrinsic=intrinsic,p=prob,opening=x['opening'])
        return self.pending
    def feedback(self,spoke,supply,attained):
        if self.pending is None:raise RuntimeError('decision required')
        z=np.broadcast_to(np.asarray(attained,float),(self.n,))
        h=np.asarray(supply,float)
        mask=np.asarray(spoke,bool).reshape(self.n,1)
        if h.shape!=self.need.shape or not np.isin(h,[0,1]).all() or np.any(h[~mask[:,0]]):
            raise ValueError('classroom feedback must be binary and zero when silent')
        a=self.pending
        result=self.process.finish(h,accept_cog=.75,accept_em=.7,attained=z)
        self.e+=.1*((2*h-1)*(.5*a['act']+.5*a['drive'])-self.e)*mask
        self.v+=.3*(h-self.v)*mask
        self.tally+=h
        self.count+=mask
        likelihood=np.where(h>0,.25,.75)
        post=self.low*likelihood/(self.low*likelihood+(1-self.low)*(1-likelihood))
        self.low=np.where(mask,.05+.90*post,self.low)
        self.need=np.minimum(1.,self.need*(1-h)+.30)
        self.last=h.copy()
        self.did=mask.astype(float)
        self.pending=None
        return result
