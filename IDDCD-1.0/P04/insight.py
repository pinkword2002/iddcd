"""Information and apparent insight. Never consult held-out labels when selecting an example."""
from itertools import combinations,product
from math import prod,comb
from statistics import mean
from growth import TRAIN,TEST
TRIPLES=tuple(combinations(range(6),3))
WORDS=tuple(a for n in range(4) for a in combinations(range(6),n))
RULES=tuple((a,s) for a in WORDS for s in (-1,1))
def predict(rule,x):
    return rule[1]*prod(x[j] for j in rule[0])
def matching(candidates,sample):
    return tuple(r for r in candidates if all(predict(r,x)==y for x,y in sample))
def disagreement(rules,x):
    # Count how many pairs of hypotheses give different predictions.
    plus=sum(predict(r,x)>0 for r in rules)
    return plus*(len(rules)-plus)
def query(rules,pool):
    if not rules:raise ValueError('all hypotheses excluded')
    return max(pool,key=lambda x:disagreement(rules,x))
def accuracy(rule,true_rule,probe):
    return sum(predict(rule,x)==predict(true_rule,x) for x in probe)/len(probe)
def readout(rule):
    return ('+' if rule[1]==1 else '-')+(''.join('x'+str(i+1) for i in rule[0]) or '1')
def trial(true_rule,rotation=0,n=31):
    if not 0<=n<=31:raise ValueError('unavailable length')
    # Two unlabelled examples from the same 64 combinations, reserved before fitting.
    v=rotation%32
    even=TRAIN[v];odd=TEST[v]
    probe=tuple(x for x in TEST if x!=odd)
    history=tuple((x,predict(true_rule,x)) for x in (TRAIN[v+1:]+TRAIN[:v])[:n])
    kept=matching(RULES,history)
    # Alternate the order of candidates. Test labels never enter the selection policy.
    pool=(odd,even) if v%2 else (even,odd)
    chosen=query(kept,pool)
    result=dict(rule=readout(true_rule),rotation=v,n=n,prior=len(kept),
                candidates='|'.join(readout(r) for r in kept) if len(kept)<=4 else 'many',
                chosen='odd' if chosen==odd else 'even',prior_acc=accuracy(kept[0],true_rule,probe))
    for kind,x,sign in [('even',even,1),('odd',odd,1),('chosen',chosen,1),('bad',odd,-1)]:
        filtered=matching(kept,[(x,sign*predict(true_rule,x))])
        result[kind+'_n']=len(filtered)
        result[kind+'_acc']=accuracy(filtered[0],true_rule,probe) if filtered else None
        result[kind+'_unique_right']=int(len(filtered)==1 and filtered[0]==true_rule)
    return result
def decisive():
    rows=[trial((a,s),i) for i,a,s in product(range(32),TRIPLES,(-1,1))]
    return rows
def accumulation():
    # Aggregate both possible signs and all twenty triples, varying the held-out order.
    # A feature set is consistent iff its predictions match those of truth up to an overall sign.
    result=[]
    for n in (0,1,2,4,8,12,16,24,31):
        counts=[]
        for i,a in product(range(32),TRIPLES):
            # Both target signs leave the same number of possibilities by symmetry.
            train=TRAIN[i+1:]+TRAIN[:i]
            from growth import h
            train=sorted(train,key=lambda x:h('prior/%d/%s'%(i,x)))
            xs=train[:n]+[TEST[i]]
            labels=[predict((a,1),x) for x in xs]
            counts.append(len(matching(RULES,list(zip(xs,labels)))))
        result.append(dict(prior_n=n,n_designs=len(counts),mean_consistent=mean(counts),
                      identified=sum(nk==1 for nk in counts),share_unique=mean(nk==1 for nk in counts)))
    return result
def redundancy():
    # Past labels remain correct. After the 31 observations there are exactly two alternatives.
    rows=[]
    for p,k in product((0.,.05,.1,.2,.4,.5),(1,3,5)):
        right=sum(comb(k,i)*p**i*(1-p)**(k-i) for i in range(k//2+1))
        rows.append(dict(error=p,questions=k,expected_score=right))
    return rows

def verify_examples():
    """Five distinct binary feedback samples, then 27 held-out examples.
    Compare five informative samples with independent errors versus one common flip.
    """
    # Reserve the first five odd cases before fitting. Retain 27 odd inputs for the test.
    rows=[]
    for true in product(TRIPLES,(-1,1)):
        c=matching(RULES,[(x,predict(true,x)) for x in TRAIN[:-1]])
        if len(c)!=2:raise AssertionError('ambiguous pair')
        pool=TEST[:5]
        test=TEST[5:]
        for bits in product((0,1),repeat=5):
            # Both candidates make opposite predictions on each of these five examples.
            lab=[predict(true,x)*(-1 if f else 1) for x,f in zip(pool,bits)]
            match=lambda r:sum(predict(r,x)==y for x,y in zip(pool,lab))
            selected=max(c,key=match)
            rows.append(dict(rule=readout(true),flips=''.join(map(str,bits)),errors=sum(bits),
                        score=accuracy(selected,true,test)))
    return rows
