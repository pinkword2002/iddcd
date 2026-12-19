"""Recovery under known truth. No participant records or parameter estimates."""
from pathlib import Path
import numpy as np
from .study import save_csv

ROUTES=('via','mixed','direct')

def cells(span):
    widths={'fixed':0.,'narrow':.05,'wide':.4}
    n=.5+widths[span]*np.array([-1.,0.,1.])
    return np.array(np.meshgrid(n,[0.,.5,1.],[.15,.30,.60],indexing='ij')).reshape(3,-1)

def modifier(n,kind):
    # Effective gain standardized at n=.5 in all candidate families.
    if kind=='hidden_via':
        actual_activation=(1+n)/2
        return actual_activation/.75
    if kind=='via':return n/.5
    if kind=='mixed':return (.5+.5*n)/.75
    if kind=='direct':return np.ones_like(n)
    raise ValueError(kind)

def probability(x,b,q,kind):
    n,u,c=x
    v=b*n+q*u*modifier(n,kind)
    return .03+.97*v/(v+c)

def candidates(x,route):
    b,q=np.meshgrid(np.arange(6,37)/50,np.arange(51)/100)
    grid=probability(x,b.reshape(-1,1),q.reshape(-1,1),route)
    return np.log(grid)-np.log1p(-grid),np.log1p(-grid).sum(1)

def likelihood(hypotheses,nt,train,test):
    """Refit each model on training counts, then score fixed parameters on test."""
    scores=[]
    for logits,offset in hypotheses:
        j=(train@logits.T+nt*offset).argmax(1)
        scores.append(-((logits[j]*test).sum(1)+nt*offset[j])/(nt*test.shape[1]))
    return np.stack(scores,axis=1)

def run(out,reps=1000):
    out=Path(out)
    rng=np.random.default_rng(20261219)
    rows=[]
    for span in ('fixed','narrow','wide'):
        x=cells(span)
        family=[candidates(x,r) for r in ROUTES]
        for q in (.03,.30):
            np.testing.assert_array_equal(probability(x,.32,q,'mixed'),probability(x,.32,q,'hidden_via'))
            for nt in (16,40,80):
                for i,truth in enumerate(ROUTES):
                    prob=probability(x,.32,q,truth)
                    train,test=rng.binomial(nt,prob,(2,reps,len(prob)))
                    s=likelihood(family,nt,train,test)
                    win=np.isclose(s,s.min(1,keepdims=True),rtol=0,atol=1.e-11)
                    tie=win.sum(1)>1
                    counts=(win&~tie[:,None]).sum(0)
                    assert int(counts.sum()+tie.sum())==reps
                    if span=='fixed':assert tie.all()
                    row=dict(span=span,mid_gain=q,train=nt,test=nt,generator=truth,
                         repetitions=reps,selected_via=int(counts[0]),selected_mixed=int(counts[1]),
                         selected_direct=int(counts[2]),tied=int(tie.sum()),correct=int(counts[i]))
                    rows.append(row)
                    if truth=='mixed':
                        # Exactly the same law, same random sample, different latent mechanism.
                        rows.append(dict(row,generator='hidden_via',correct=int(counts[0])))
    save_csv(out/'recovery.csv',rows)
    return rows
