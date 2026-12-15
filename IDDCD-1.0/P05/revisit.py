from core import *
from verify5 import *
class CheckOld(Agent):
    def fork(self,w,x,actual):
        super().fork(w,x,actual)
        while True:
            conflict=next(((w1,x1,r1) for (w1,x1),r1 in self.memory.items() if self.m.pred(w1,x1)!=r1),None)
            if conflict is None:return
            super().fork(*conflict)
def extend(m,s,algo,lim=1600):
    b=algo(feedback_for(m),512,s)
    b.learn()
    assert b.trials==512 and b.m.n==1
    old=b.m
    b.limit=lim
    w=(0,)*13;x=0
    assert b.ask(w,x)!=b.m.pred(w,x)
    assert b.trials==513
    try:b.fork(w,x,b.memory[w,x])
    except End:pass
    return b
if __name__=='__main__':
    env=threshold()
    for method in [Agent,CheckOld]:
        x=extend(env,33,method)
        print(method.__name__,x.trials,x.m.n,exact(env,x.m),x.maxlen,x.fail)
        print([(t,y.n) for t,y in x.published])
        if exact(env,x.m):proof(env,x.m)
    b=CheckOld(feedback_for(env),512,33)
    b.learn()
    for k in range(1,20):
        if k==13:
            b.limit=3000
            for i in range(3):
                w=(i,)*k;x=k%32
                if (v:=b.ask(w,x))!=b.m.pred(w,x):
                    b.fork(w,x,v)
            break
    print(b.trials,b.m.n,exact(env,b.m),b.maxlen)
    for n in ([2,4,6,8],[14,16]):
        cs=suite(N=50,ns=n,seed=112223+sum(n),perm=False,mixed=True)
        seq=[]
        for m,s in cs:
            a=CheckOld(feedback_for(m),512,s);a.learn()
            eq=exact(m,a.m)
            if eq:proof(m,a.m)
            seq.append((m.n,eq,acc(a.m,natural(m,s)),a.maxlen))
        print('Revisit',n,len(cs),'exact',sum(z[1] for z in seq),'acc',mean(z[2] for z in seq),'maxlen',max(z[3] for z in seq))
