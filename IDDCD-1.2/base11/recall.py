"""Revalidation experiment on new tasks, after finding stale memory in the pilot."""
import numpy as np
from learner import Student, Policy
from study import save,DEST,BONUS
from world import World
from structures import Search,Catalog,lesson,test_accuracy,challenge,subset,use

class Guard:
    """Let recall compete with sign reversal and a fallback learning from scratch.
    The old cue identity comes from a saved rule, never the task generator."""
    def __init__(self,n,archive,context):
        self.n=n
        self.fresh=Search(n)
        old=Search(n)
        self.has=archive.restore(context,old)
        self.key=old.rule.copy()
        self.sign=old.sign.copy()
        self.logp=np.tile(np.log([.85,.05,.10]),(n,1))
    def active_rule(self):
        k,s=self.fresh.active_rule()
        p=np.exp(self.logp-self.logp.max(1,keepdims=True))
        p/=p.sum(1,keepdims=True)
        best=np.argmax(p[:,:2],axis=1)
        use_old=self.has&(np.max(p[:,:2],axis=1)>=.8)&(self.fresh.rule<0)
        return np.where(use_old,self.key,k),np.where(use_old,(1-2*best)*self.sign,s)
    def attempt(self,x):
        return use(x,*self.active_rule())
    def observe(self,x,pred,correct,spoke):
        observed=np.where(correct,pred,-pred)
        hit=(use(x,np.maximum(0,self.key),self.sign)==observed)
        ids=self.has&spoke
        prob=np.where(hit[ids],.9,.1)
        self.logp[ids]+=np.log(np.column_stack([prob,1-prob,np.full(len(prob),.5)]))
        # Binary feedback identifies the observed label for the local search.
        local=self.fresh.attempt(x)
        self.fresh.observe(x,local,spoke&(observed==local),spoke)

def run(w,prior,n=768):
    rng=np.random.default_rng(815310)
    st=Student(np.tile([.5,0.],(n,1)),Policy('meta',BONUS),w,prior)
    key,sign=challenge(rng,n,2)
    b,bs=challenge(rng,n,3)
    new,ns=challenge(rng,n,2)
    new=np.where(new==key,9+(new+1-9)%28,new)
    bank=Catalog()
    m=Search(n)
    lesson(st,m,key,sign,8902)
    bank.remember('A',m)
    m2=Search(n)
    lesson(st,m2,b,bs,8903)
    bank.remember('B',m2)
    rows=[]
    for kind,k,s in [('same',key,sign),('reversed',key,-sign),('different',new,ns)]:
        for error in (0.,.15):
            for option in ('reset','rigid','guard'):
                cur=subset(st,np.ones(n,bool))
                curmodel=Search(n)
                if option=='rigid':bank.restore('A',curmodel)
                if option=='guard':curmodel=Guard(n,bank,'A')
                row=dict(condition=kind,flip=error,model=option,n=n,before=test_accuracy(curmodel,k,s).mean())
                # Sample the same 24 examples without replacement for every treatment.
                local=np.random.default_rng(8904)
                from structures import TRAIN
                ids=np.argsort(local.random((n,len(TRAIN))),axis=1)[:,:24]
                noises=local.random((n,24))<error
                reply=local.random((n,24))<.75
                for j in range(24):
                    cur.decide()
                    x=TRAIN[ids[:,j]]
                    action=curmodel.attempt(x)
                    y=use(x,k,s)*np.where(noises[:,j],-1,1)
                    observed=action==y
                    take=np.ones(n,bool)
                    curmodel.observe(x,action,observed,take)
                    cur.feedback(take,np.column_stack([reply[:,j],observed]),reply[:,j].astype(float))
                    if j+1 in (1,4,8,24):row['after'+str(j+1)]=test_accuracy(curmodel,k,s).mean()
                rows.append(row)
    save('recall',rows)
if __name__=='__main__':run(World.load(DEST/'world.npz'),np.loadtxt(DEST/'prior.csv',delimiter=',',skiprows=1))
