from core import *
from run import group, show
from stress import confirm
class Early(Agent):
    # Fixed majority of K, stop once the majority cannot be overturned.
    def ask(self,w,x):
        key=(w,x)
        if key in self.memory:return self.memory[key]
        pred=1 if self.m is None else self.m.pred(w,x)
        yes=no=0
        while max(yes,no)<=(self.repeat//2):
            if self.trials>=self.limit:raise End
            flag=self.reply(w,x,pred)
            yes+=flag;no+=not flag
            self.trials+=1;self.maxlen=max(self.maxlen,len(w))
        y=pred if yes>no else -pred
        self.memory[key]=y
        return y
def post(m,t,s,alter):
    rng=Random(s+324809)
    old=set(j//2 for j in m.O)
    out=tuple(2*k+rng.randrange(2) for k in rng.sample(sorted(set(range(7,22))-old),m.n))
    T=tuple((r[1],r[2],r[0]) for r in m.T) if alter else m.T
    return FSM(T,out)
def gate(m,t,s,alter,which=0,limit=64):
    target=post(m,t,s,alter)
    a=Agent(feedback_for(target),limit,s+439000)
    rng=Random(s+133719)
    # Gate variant 0 relabel then assess. Variant 1 first tests current state equivalence.
    rejected=False
    if which==0:
        candidate=t.relabel([a.classify(w) for w in t.R])
        for _ in range(16):
            w=tuple(rng.choices(ALPHA,k=rng.randrange(13,21)))
            x=rng.randrange(32)
            if candidate.pred(w,x)!=a.ask(w,x):
                rejected=True;break
    else:
        tests=[(r+(letter,),t.R[t.T[i][letter]]) for i,r in enumerate(t.R) for letter in ALPHA if r+(letter,)!=t.R[t.T[i][letter]]]
        seq=tests[:]
        while len(seq)<8:seq.extend(tests)
        rng.shuffle(seq)
        for w,z in seq[:8]:
            x=rng.randrange(32)
            if a.ask(w,x)!=a.ask(z,x):
                rejected=True;break
        if not rejected:
            candidate=t.relabel([a.classify(w) for w in t.R])
    used=a.trials
    if rejected:
        # Learning from scratch with the remaining budget and feedback already acquired in this episode.
        rebuilt=Agent(feedback_for(target),limit,s+439000)
        rebuilt.trials=used;rebuilt.memory=a.memory.copy()
        candidate=rebuilt.learn() or static(0)
        assert rebuilt.trials<=limit
    assert a.trials<=limit
    return dict(n=m.n,alter=alter,used=used,reject=int(rejected),eq=exact(target,candidate),acc=acc(candidate,natural(target,s+201003,80)))
def earlynoise(m,s,p,k):
    a=Early(feedback_for(m,p,s+10000000),448,s,k)
    a.learn()
    sel=confirm(a,m,s,p)
    tests=natural(m,s,32)
    assert a.trials<=448 and a.maxlen<32
    return dict(n=m.n,k=k,p=p,built=a.m.n>1,unstable=a.fail=='inconsistent',t=a.trials,
        exact=exact(m,a.m),acc=acc(a.m,tests),passed=sel.n>1,check=exact(m,sel),val=acc(sel,tests))
def main():
    cases=suite()
    samples=[(m,fit(m,s).m,s) for m,s in cases]
    for k in (0,1):
        for alter in (0,1):
            for budget in ([64] if not alter else [64,128]):
                rows=[gate(m,t,s,alter,k,budget) for m,t,s in samples]
                show(str((k,alter,budget)),rows)
    for p in (.05,.01):
        for k in (3,5):
            rows=[earlynoise(m,s,p,k) for m,s in cases]
            show('majority early',rows)
if __name__=='__main__':main()
