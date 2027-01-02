"""Conditional forecasts and normative values for the Song task.

Only past evidence enters state. Units of m and realized ratings are tenths.
Responses are never inferred from future points. Pure Python 3.12.
"""
from collections import Counter
from functools import cache
from math import exp, expm1, erfc, fsum, log, log1p, sqrt

from source238 import require

SUPPORT=range(10,51)
HORIZONS=range(5,11)


def distribution():
    prev=0.
    for x in SUPPORT:
        c=1. if x==50 else .5*erfc((30-x-.5)/(6*sqrt(2)))
        yield x,c-prev
        prev=c


LAW=tuple(distribution())


@cache
def options(m,n):
    require(10<=m<=50 and 1<=n<=9,"Bellman support")
    if n==1:
        return m/10,3.
    keep=m/10+max(options(m,n-1))
    search=3.+fsum(p*max(options(max(x,m),n-1)) for x,p in LAW)
    return keep,search


def start(total,first):
    return total,total-1,first,0,0,0,0


def advance(state,action,score):
    d,n,m,j,_,_,_=state
    require(n>0 and 10<=score<=50 and action in (0,1) and
            (action or m==score),"illegal outcome")
    return d,n-1,max(m,score),j+action,2*action-1,int(action and score>m),int(action and score>=m)


def stepwise(trial):
    require(trial[0][0]==1 and len(trial) in HORIZONS,"required first day")
    state=start(len(trial),trial[0][1])
    for a,r in trial[1:]:
        yield state, a
        state=advance(state,a,r)
    require(state[1]==0,"incomplete city")


# F: flexible present, horizon and pressure. H: behavioral inertia and history.
F="one c u v e second c2 c3 u2 v2 cu cv uv".split()
H=F+"l lc lv q qc qv".split()
B=["bonus","lb"]
Z=["strict","sv"]
W=["tie","wv"]
ALL=tuple(H+B+Z+W+["adv"])
MODELS={
    "constant":["one"],
    "now":["one","c"],
    "number":["one","c","u"],
    "proportion":["one","c","v"],
    "bellman":["one","adv"],
    "separate":["one","c","bonus"],
    "flex":F,
    "static":F+["bonus"],
    "habit":H,
    "no_bonus":H+Z,
    "no_record":H+B,
    "weak":H+B+W,
    "candidate":H+B+Z,
}
TESTED=("static","habit","no_bonus","no_record","weak","latent")
INDICES={key:tuple(ALL.index(x) for x in cols) for key,cols in MODELS.items()}
MIX=tuple((k,w/16) for k,w in zip(range(-2,3),[1,4,6,4,1]))
GRID=tuple((a,s) for a in (1.,1.25,1.5,2.,3.) for s in (0.,.5,1.,2.,3.,4.,6.))


@cache
def terms(state):
    d,n,m,j,l,z,w=state
    t=d-n+1
    require(d in HORIZONS and 2<=t<=d and 0<=j<=t-2 and 10<=m<=50 and
            l in (-1,0,1) and (l==0)==(t==2) and
            0<=z<=w<=1 and (l>0 or not w) and (l<=0 or j>0)
            and (l>=0 or j<t-2),"invalid feature state")
    c=(30-m)/6
    u=(n-5)/4
    v=2*n/d-1
    e=(d-7.5)/2.5
    q=(2*j-t+2)/t
    keep,search=options(m,n)
    advantage=(search-keep)/.6
    b=advantage-c
    return (1.,c,u,v,e,float(t==2),c*c,c*c*c,u*u,v*v,c*u,c*v,u*v,
            float(l),l*c,l*v,q,q*c,q*v,b,l*b,float(z),z*v,float(w),w*v,advantage)


def project(x,indices):
    return tuple(x[i] for i in indices)


def dot(x,b):
    return fsum(a*z for a,z in zip(x,b,strict=True))


def sigmoid(x):
    e=exp(-abs(x))
    return 1/(1+e) if x>=0 else e/(1+e)


def softplus(x):
    return max(0.,x)+log1p(exp(-abs(x)))


def logsum(x):
    high=max(x)
    return high+log(fsum(exp(y-high) for y in x))


def linear(beta,key,state):
    return dot(project(terms(state),INDICES[key]),beta[key])


def design(keys,counts,positive):
    ix=INDICES[keys]
    bag=Counter()
    for st,n in sorted(counts.items()):
        bag[project(terms(st),ix)]+=n
    return list(sorted(bag.items())),project(positive,ix)


def likelihood(rows,z,beta,ridge=True):
    loss=fsum(n*softplus(dot(x,beta)) for x,n in rows)-dot(z,beta)
    return loss + (.5*dot(beta[1:],beta[1:]) if ridge else 0.)


def derivatives(rows,z,beta):
    p=len(beta)
    grad=[(beta[j] if j else 0.)-z[j] for j in range(p)]
    hess=[[0.]*(i+1) for i in range(p)]
    for j in range(1,p):
        hess[j][j]=1.
    for x,n in rows:
        phat=sigmoid(dot(x,beta))
        expected=n*phat
        var=expected*(1-phat)
        for i,xi in enumerate(x):
            if not xi:
                continue
            grad[i]+=expected*xi
            weight=var*xi
            row=hess[i]
            for j in range(i+1):
                row[j]+=weight*x[j]
    return grad,hess


def solve(matrix,rhs):
    """Cholesky factor and two triangular solves."""
    n=len(rhs)
    r=[[0.]*(j+1) for j in range(n)]
    for i in range(n):
        for j in range(i+1):
            x=matrix[i][j]-dot(r[i][:j],r[j][:j])
            if i==j:
                require(x>0.,"non-positive Hessian")
                r[i][i]=sqrt(x)
            else:
                r[i][j]=x/r[j][j]
    y=[]
    for i in range(n):
        y.append((rhs[i]-dot(r[i][:i],y))/r[i][i])
    for i in range(n-1,-1,-1):
        y[i]=(y[i]-fsum(r[j][i]*y[j] for j in range(i+1,n)))/r[i][i]
    return y


def fit(data,key):
    rows,z=design(key,data["counts"],data["positive"])
    b=[0.]*len(z)
    for i in range(50):
        g,h=derivatives(rows,z,b)
        delta=solve(h,g)
        old=likelihood(rows,z,b)
        peak=max(abs(x) for x in g)
        if peak<1.e-6:
            return b,dict(max_gradient=peak,descent_steps=i,objective=old)
        for j in range(30):
            scale=2.**(-j)
            proposal=[x-scale*y for x,y in zip(b,delta,strict=True)]
            if likelihood(rows,z,proposal)<=old-1.e-4*scale*dot(delta,g)+1.e-9:
                break
        else:
            raise ArithmeticError("line search failed")
        b=proposal
    raise ArithmeticError("training failed to converge")


def static_key(d,n,m):
    # Static F+B deliberately ignores j,l,z,w. A legal dummy prefix suffices.
    return d,n,m,0,0 if n==d-1 else -1,0,0


def mix_loss(design_counts,static_term,beta,a,s):
    """Cumulative held-out prequential loss without releasing ordered labels.

    For one city, sum_t y_t*(a*L_t+k*s) is linear in sum y_t and sum y_t*L_t.
    The remaining conditional normalizers depend on the observed running
    maxima and time only, not on the particular sequence of actions.
    """
    @cache
    def prices(d,n,m):
        r=a*linear(beta,"static",static_key(d,n,m))
        return tuple(softplus(r+k*s) for k,_ in MIX)
    base=[log(w) for _,w in MIX]
    def subtotal(values,num):
        d=len(values)+1
        norms=[prices(d,d-1-j,m) for j,m in enumerate(values)]
        v=[l+(i-2)*s*num-fsum(point[i] for point in norms) for i,l in enumerate(base)]
        return logsum(v)
    return -a*dot(project(static_term,INDICES["static"]),beta["static"])-fsum(
        count*subtotal(values,num) for (values,num),count in sorted(design_counts.items()))


def fit_all(train):
    beta,diagnostics={},{}
    for model in MODELS:
        beta[model],diagnostics[model]=fit(train,model)
    grid=[(mix_loss(train["sequences"],train["positive"],beta,a,s),a,s) for a,s in GRID]
    loss,a,s=min(grid)
    beta["latent"]=[a,s]
    diagnostics["latent"]=dict(grid=grid,objective=loss)
    return beta,diagnostics


def mixed_predict(static_logit,weights,a,s):
    q=[sigmoid(a*static_logit+k*s) for k,_ in MIX]
    out=dot(weights,q)
    return out,q


def update_mix(q,weights,y):
    factors=[w*(p if y else 1-p) for p,w in zip(q,weights,strict=True)]
    total=fsum(factors)
    require(total>0,"mixture support")
    return [f/total for f in factors]


def loss_summary(data,beta):
    size=sum(data["counts"].values())
    result={}
    for key in MODELS:
        rows,z=design(key,data["counts"],data["positive"])
        result[key]=likelihood(rows,z,beta[key],False)/size
    result["latent"]=mix_loss(data["sequences"],data["positive"],beta,*beta["latent"])/size
    return result


def reward(beta,key):
    """Policy evaluation over all remaining days, never samples rewards."""
    @cache
    def pi(st):
        if key=="myopic":
            return float(st[2]<30)
        if key=="explore":
            return 1.
        if key=="return":
            return 0.
        if key=="optimal":
            keep,search=options(st[2],st[1])
            return float(search>keep)
        if key=="latent":
            a,s=beta["latent"]
            z=a*linear(beta,"static",st)
            return tuple(sigmoid(z+k*s) for k,_ in MIX)
        return sigmoid(linear(beta,key,st))

    @cache
    def value(st,k):
        _,n,m,j,_,_,_=st
        qp=pi(st)
        p=qp[k] if key=="latent" else qp
        # If searching now, the distribution of the next state ignores the
        # previous last action, so share that calculation across states.
        keep=m/10+(value(advance(st,0,m),k) if n>1 else 0.)
        search=3.+(future(st[0],n,m,j,k) if n>1 else 0.)
        return p*search+(1-p)*keep

    @cache
    def future(d,n,m,j,k):
        return fsum(weight*value((d,n-1,max(m,x),j+1,1,int(x>m),int(x>=m)),k)
                    for x,weight in LAW)

    mix=tuple(enumerate(w for _,w in MIX)) if key=="latent" else ((0,1.),)
    each=[3.+fsum(prob*weight*value(start(d,m),k)
                 for m,prob in LAW for k,weight in mix) for d in HORIZONS]
    return dict(mean=fsum(each)/len(each),by_duration=each)


def reward_summary(beta):
    result={key:reward(beta,key) for key in
            (*MODELS,"latent","myopic","optimal","explore","return")}
    for i,d in enumerate(HORIZONS):
        top=3.+fsum(p*max(options(m,d-1)) for m,p in LAW)
        require(abs(result["optimal"]["by_duration"][i]-top)<1.e-10,"Bellman check")
        for key,r in result.items():
            require(r["by_duration"][i]<=top+1.e-10,"policy exceeds oracle")
            if key in ("explore","return"):
                require(abs(r["by_duration"][i]-3*d)<1.e-10,"unconditional mean")
    return result
