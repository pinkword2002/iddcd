"""Online competition. Scores see only results collected AFTER a proposal."""
from collections import deque
from random import Random


def clip(x, lo=0., hi=1.):
    return min(hi, max(lo, x))


class Adapt216:
    """One completed service opportunity supplies one common comparison label.

    A first miss with a pending retry supplies no such label yet. A canceled
    opportunity has no imputed outcome. No scene, switch calendar or habitat.
    """
    def __init__(self, seed):
        self.rng = Random("read-216/"+str(seed))
        self.costs = deque()
        self.total_turns = self.switches = self.closed = 0
        self.pending = None
        self.policy = "economy"
        self.adv = [0.] * 4  # temporal, and three conditional risk partitions
        self.age = self.barrier = 0
        self.feature = None
        self.switch_log = deque(maxlen=16)
        self.groups = {}   # one conditional count per observed (axis,value)
        self.pool = (.30,5.)
        self.fast = .06
        self.keys = {}
        self.mem = {}      # active strategy -> held-out squared score gains
        self.tests = self.denied = self.blocks = self.crossings = 0
        self.score_count = self.scored_keys = self.saved_reads = 0
        self.cue_decision = None
        self.active = None
        self.loss_gain = 0.
        self.loss_raw = self.loss_prior = 0.
        self.no_service = 0
        self.evaluations = 0
        self.by_strategy = dict(economy=0,common=0,contrast=0)

    def probs(self,site):
        p=self.pool[0]/self.pool[1]
        predictions=[p,self.fast]
        for i,v in enumerate(site):
            count,mass,at=self.groups.get((i,v),(0.,0.,self.closed))
            decay=.951**(self.closed-at)
            predictions.append((count*decay+2.5*p)/(mass*decay+2.5))
        return tuple(predictions)

    def finish(self,t,site,forecasts,miss,fixed=False):
        if type(miss) is not bool:
            raise ValueError("unobserved outcome")
        self.closed+=1
        y=int(miss)
        self.no_service+=y
        for i,v in enumerate(site):
            count,mass,at=self.groups.get((i,v),(0.,0.,self.closed))
            decay=.951**(self.closed-at)
            self.groups[i,v]=(count*decay+y, mass*decay+1., self.closed)
        self.pool=(.957*self.pool[0]+y,.957*self.pool[1]+1.)
        self.fast=.65*self.fast+.35*y
        ref=(forecasts[0]-y)**2
        self.adv=[.949*a+ref-(p-y)**2 for a,p in zip(self.adv,forecasts[1:])]
        self.age+=1
        if fixed or self.closed<8:
            return
        # A more complex incumbent pays a higher burden of proof on entry.
        scores=[0.]+[s-(.15 if k==0 else .27) for k,s in enumerate(self.adv)]
        incumbent=(1 if self.policy=="common" else
                   2+self.feature if self.policy=="contrast" else 0)
        best=max(range(len(scores)),key=scores.__getitem__)
        if best!=incumbent and self.age>=4 and scores[best]>scores[incumbent]+.11:
            old=self.policy
            self.policy="economy" if best==0 else "common" if best==1 else "contrast"
            self.feature=best-2 if best>=2 else None
            self.barrier=t
            self.age=0
            self.switches+=1
            self.switch_log.append((t,old,self.policy,self.feature))

    def reliability(self,mode):
        mass,sumsq=self.mem.get(mode,(0.,0.))
        return sumsq/(2.+mass),mass

    def grade_memory(self,context,p,q,failed):
        y=int(failed)
        old,new=(p-y)**2,(q-y)**2
        mass,sumsq=self.mem.get(context,(0.,0.))
        self.mem[context]=(.92*mass+1.,.92*sumsq+old-new)
        self.score_count+=1
        self.loss_gain+=old-new
        self.loss_prior+=old
        self.loss_raw+=new

    def can_reuse(self,age,q):
        bucket=0 if age<=18 else 1 if age<=45 else 2 if age<=90 else 3
        ok,n=self.keys.get(bucket,(0.,0.))
        return bucket,(ok+4.*q)/(4.+n),n

    def grade_key(self,bucket,same):
        ok,n=self.keys.get(bucket,(0.,0.))
        self.keys[bucket]=(.94*ok+int(same),.94*n+1.)
        self.scored_keys+=1


class Config216:
    """Development constants. No dependence on the world, identity or duration."""
    pressure=.08
    reserve=1.20
    local=1.13
    delay=.72
    common_hold=0
    local_hold=7
    short_hold=0
    urgency=.47
    min_read=.010
    cue=.82
    recall_scale=.16
    roam=.12
    lottery=.08
    depart=.18
    threshold=.54
    appeal=.48
