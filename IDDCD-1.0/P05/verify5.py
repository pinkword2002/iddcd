from core import *
from adaptive import gate,post
from run import transfer
def proof(m,t):
    # independent verification via mapping rep history to ground-truth state.
    def walk(q,w):
        z=0
        for a in w:z=q.T[z][a]
        return z
    assert m.n==t.n==minimal(m)==minimal(t)
    q=[walk(m,w) for w in t.R]
    assert len(set(q))==m.n
    for i in range(t.n):
        assert all(y0(t.O[i],c)==y0(m.O[q[i]],c) for c in CUBE)
        assert all(m.T[q[i]][a]==q[t.T[i][a]] for a in ALPHA)
    assert q[0]==0
class Immediate(Agent):
    def fork(self,w,x,actual):
        # Only separate histories with different current responses. No future probes.
        if ((),x) not in self.probes:
            self.probes.append(((),x))
            self.build()
        if self.m.pred(w,x)!=actual:
            # In the homogeneous sign environments any card provides the same 2-way partition.
            raise End

def threshold(k=13,hidx=16,letter=0):
    # k repetitions of the same signal, then a change, reset on any other signal
    return FSM(tuple(tuple(min(i+1,k) if a==letter else 0 for a in ALPHA) for i in range(k+1)),(hidx,)*k+(hidx^1,))
class Repeated(Agent):
    def challenges_iter(self):
        for k in range(1,21):
            for a in ALPHA:yield (a,)*k,k%32
        yield from super().challenges_iter()
def hard():
    env=threshold()
    q=fit(env,33)
    c=fit(static(16),33)
    assert len(q.memory)==512 and q.memory==c.memory and q.published==c.published and q.maxlen==12
    assert len(indistinguishable(env,q.m))==13
    assert all(q.m.pred((0,)*13,k)!=env.pred((0,)*13,k) for k in range(32,64))
    print('rare conditions',q.m.n,'max query',q.maxlen,'first error length',len(indistinguishable(env,q.m)))
    for budget in [512,1024,1536,2048]:
        b=Repeated(feedback_for(env),budget,33)
        b.learn()
        print('targeted',budget,b.m.n,'first mismatch',b.mark,'equiv after',scorelabel(b,env), 'maxlen',b.maxlen)
        if exact(env,b.m):
            proof(env,b.m)
            break
    seed=112223
    for n in ([2,4,6,8],[10,12],[14,16]):
        cs=suite(N=50,ns=n,seed=seed+sum(n),perm=False,mixed=True)
        seq=[]
        for m,s in cs:
            a=fit(m,s)
            eq=exact(m,a.m)
            if eq:proof(m,a.m)
            seq.append((m.n,eq,acc(a.m,natural(m,s)),a.maxlen))
        print('General transitions and multiple pairs',n,len(cs),'exact',sum(z[1] for z in seq),'acc',mean(z[2] for z in seq),'maxlen',max(z[3] for z in seq))
def verify():
    total=0;eq_mask=0;near=0;live=0
    checks=Counter()
    for i,(m,s) in enumerate(suite()):
        a=fit(m,s)
        # ground-truth isomorphism & independent proof, then an algorithm with current answer alone
        proof(m,a.m);total+=1
        agreement=Immediate(feedback_for(m),512,s); agreement.learn()
        if agreement.m.n==2:
            assert all(l==() for l,_ in agreement.probes)
        eq_mask+=exact(m,agreement.m)
        assert exact(m,a.m)
        # Exhaustive binary feedback assertions and no access to new cards.
        assert all(y0(m.terminal(w),TRAIN[x])==v for (w,x),v in a.memory.items())
        assert all(x<32 and len(w)<32 for w,x in a.memory)
        # Replay each successful learner from its feedback transcript; no environment access.
        auto=Agent(None,limit=512,seed=s,bank=a.memory)
        assert auto.learn()==a.m and auto.published==a.published
        if i%10==0:
            for k in (32,64,128,256):
                ac=fit(m,s,limit=k)
                assert ac.m==a.budget(k)
                assert (indistinguishable(m,ac.m)==None)==exact(m,ac.m)
            sample=pairset(m,s,3)
            assert all(set(TEST).isdisjoint(TRAIN) for w,_ in sample)
            for w,j in sample:
                assert qdirect(m,w,j)
                assert all(a.m.pred(w,k)==y0(j,TEST[k-32]) for k in range(32,64))
        for alt in [False,True]:
            tr=transfer(m,a.m,s,alt)
            n=post(m,a.m,s,alt)
            cold=fit(n,s+439000,64)
            assert acc(cold.m,natural(n,s+201003,80))==tr['cold_acc']
            assert m.T==n.T or alt
            assert set(z//2 for z in m.O).isdisjoint(set(z//2 for z in n.O))
            if not alt:assert tr['tr_eq'] and tr['tr_acc']==1
            else:
                g=gate(m,a.m,s,alt)
                assert g['reject']==tr['reject']
                checks['rejected']+=g['reject']
                checks['correct']+=round(g['acc']*80*32)
                checks['frozen']+=round(tr['tr_acc']*80*32)
            checks['cold'+str(int(alt))]+=round(tr['cold_acc']*80*32)
    print('Verified',total,'worlds, exact only when current output available',eq_mask,'transferred',checks)
def qdirect(m,w,j):
    return all(y0(j,x)==y0(m.terminal(w),x) for x in TEST)
if __name__=='__main__':
    hard();verify()
