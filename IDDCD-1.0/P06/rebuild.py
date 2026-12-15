from outside import *
from revisit import CheckOld
from core import End
from collections import Counter
import time
class Sensory(CheckOld):
    # Every response is a lamp symbol. No judge of success, correct action, or rewards.
    # Same representation-learning routines as P5 but with the free-action data channel.
    def ask(self,w,x):
        k=(w,x)
        if k in self.memory:return self.memory[k]
        if self.trials>=self.limit:raise End
        assert x in range(32)
        y=self.reply(w,x)
        self.memory[k]=y;self.trials+=1
        self.maxlen=max(self.maxlen,len(w));return y

def first_surprise(t):
    tr=trial(t,ALL)[0]
    assert len(tr)==6
    return [j for j,w in enumerate(ACTS) if ENVS[t].terminal(w)==15]
def case(t,j):
    model=ENVS[t]
    y=lambda w,x:model.pred(w,x)
    a=Sensory(y,512,seed=112)
    a.learn()
    assert a.m.n==1 and a.maxlen<=12 and a.trials==512
    assert a.m.O==(14,)
    a.limit=20000
    for i,v in trial(t,ALL)[0]:
        w=ACTS[i];assert v==0 and a.m.pred(w,0)==a.ask(w,0)
    w=ACTS[j];actual=a.ask(w,0)
    assert a.m.pred(w,0)!=actual
    old=a.trials
    a.fork(w,0,actual)
    return (t,j,a.trials-old,a.m.n,minimal(model),exact(model,a.m),a.maxlen)
if __name__=='__main__':
    test=[case(t,first_surprise(t)[0]) for t in range(49,97)]
    print('earliest possible surprising card',len(test),sum(z[5] for z in test),Counter(z[3] for z in test),min(z[2] for z in test),max(z[2] for z in test))
    print(test[:8],test[14:16])
