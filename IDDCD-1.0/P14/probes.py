"""Additional controls: independent belief vs value and scope; skill test reproducing P4's hidden relation family."""
from paths import *
from math import prod
from transfer import g
import p3
def inference():
    E,L=ROWS.values()
    m=levels()[1]
    # type information is about method only; no extra reward. Given same first failure, prior odds unchanged.
    for reliability in (Q(1,2), Q(4,5), Q(9,10), Q(1)):
        for cue in (0,1):
            e= (reliability if cue else 1-reliability)
            l=1-e
            # count after filtering by identical, failed first submission
            pmass=e*sum(E[1:])+l*sum(L[1:])
            post=e*sum(E[1:])/pmass
            assert post==e
            p=(e*E[1]+l*L[1])/pmass
            print('early prior after cue',float(post),'p',float(p),'net',float(m*p-COST),'alone',p*m>COST,'with alternate',p>Q(3,5))
    print('threshold',float((COST/m-Q(1,10))/Q(3,5)))
    for count in range(49):
        # first 40 and last 12 fixed. vary where the remaining successes fall
        row=(40,count,48-count,12)
        for alt in [None,Q(0),Q(3,5)]:
            for H in (1,2):
                for key in models:
                    v=levels(key)[1:]
                    verify(row,v,H,alt,COST)
    print('bruteforce equivalence checked',49*3*2*4)
    for k in models:
        v=levels(k)[1:]
        for H in (1,2):
            active=[i for i in range(49) if solve((40,i,48-i,12),v,H)[0]>0]
            assert active==list(range(min(active),49))
            print('first of 49 frequency thresholds',k,H,min(active))
def localization():
    m=levels()
    tests=list(product([True,False],repeat=2))
    for x,scope in [('specific',lambda t,w:t and w),('teacher',lambda t,w:t),('task',lambda t,w:w),('general',lambda t,w:True)]:
        # All new tasks have same 40% chance, cost .3. Only emotional generalization is changed.
        # Same behavioral predictions can be obtained by keeping the value intact and adjusting the beliefs.
        decline=[scope(t,w) for t,w in tests]
        follow=[m[int(d)]*Q(2,5) for d in decline]
        identical=[m[0]*(Q(2,5)*m[int(d)]/m[0]) for d in decline]
        assert follow==identical
        print(x,[int(y>COST) for y in follow])
    print('unchanged motive requires changing p from .4 to',float(Q(2,5)*m[1]/m[0]))
def transfer():
    assert not set(g.TRAIN)&set(g.TEST)
    out=Counter()
    for k,sgn in product(range(15),(-1,1)):
        case=g.Case(k,sgn)
        data=case.history()
        history=dict(data)
        # Before the change, remember labeled examples, otherwise use the best singleton or constant.
        learner,_=g.fit(data,policy=g.Policy(trigger='failures',budget=1000))
        assert learner.rule is None
        def memorized(x):return history[x] if x in history else learner.act(x)
        rule=g.pick_pair(g.pair_score(learner.history),learner.basic,len(learner.history))
        assert rule
        def learned(x):return g.apply(rule,x)
        # These two plausible environment types coincide on every observation, diverge on all held-out items.
        def truth(x,four):
            if four:return sgn*prod(a for i,a in enumerate(x) if i not in g.PAIRS[k])
            return g.label(x,k,sgn)
        for x in g.TRAIN: assert truth(x,False)==truth(x,True)==learned(x)==memorized(x)
        for x in g.TEST: assert truth(x,False)==-truth(x,True)
        for which,env in [('2cue',0),('4cue',1)]:
            for task,batch in [('seen',g.TRAIN),('unseen',g.TEST)]:
                for name,f in [('memorized',memorized),('paired',learned)]:
                    score=sum(f(x)==truth(x,env) for x in batch)
                    if task=='unseen' and name=='memorized':assert score==16
                    out[which,task,name]+=score
    print('P4 transfer by world and strategy / 960',out)
def relief():
    # Illustrative, known (in)sincerity and satisfaction is explicitly stipulated; no inferred actual value.
    for k,remaining in [('original',.8),('fulfilled-elsewhere',0.),('known-show',.8),('unsubstitutable-source',.8)]:
        pressure=p3.pressure([p3.Need(residual=remaining)],gap=0,trace=0)['pressure']
        print('P3',k,pressure)
    assert all(m*0-cost<0 for m,cost in product(range(1001),[Q(1,100),Q(3,10)]))
if __name__=='__main__':inference();localization();transfer();relief()
