"""Supplement to the frozen Song analysis. Public Feng et al. archive.
Reads only past forced scores and choices, duration, and past first decisions.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import gzip
from hashlib import sha1, sha256
import json
from math import comb, fsum, log, tanh
from pathlib import Path

import model238 as m
from assay238 import packed, blob, write_new, digest, check_lock
from source238 import BASE, require

LOCK=BASE/"echo_lock238.json"
DATA=BASE/"echo_data238.json.gz"
OUT=BASE/"echo238.json"
COMMIT="a44e0d6a32781ad4ca4589577ff74dc4d1c992a2"
GIT="ab3d240d8bcab9c0816dac29340ef0526b19efa4"
CLEAN="1d0158c216d46aa20dbffb472a2af6d5870aff92cd567dc281e252b51ad1f729"
SRC=f"https://raw.githubusercontent.com/sffeng/horizon_ddm/{COMMIT}/allHorizonData_cut.csv"
WEIGHTS=(0.,.05,.20,.50)
SCALE=10**9
EFFECT=("info_pilot","info_first","lower_pilot","lower_first")
DIRECTIONS={
    "duration":("ignore","use"),
    "fixed":("personal","old20"),
    "fixed_neighbor":("near20","old20"),
    "adjust":("old20","old_mix"),
    "benefit":("personal","old_mix"),
    "specific":("near_mix","old_mix")}
TESTS=(*EFFECT,*DIRECTIONS)


def plan():
    return dict(files={f:digest(BASE/f) for f in ("lock238.json","echo_plan238.md","echo238.py",
                   "echo_check238.py","test_echo238.py")},commit=COMMIT,blob=GIT,
                   projected_sha256=CLEAN,tests=TESTS,n=60,decisions=19200)


def fetch(path):
    """Optional, in-memory projection. No timestamps/identifiers written."""
    from urllib.request import urlopen
    with urlopen(SRC,timeout=45) as r:
        data=r.read(4210352)
    require(len(data)==4210351 and sha1(b"blob 4210351\0"+data).hexdigest()==GIT,"pinned file")
    lines=data.decode("ascii").splitlines()[1:]
    rows=[]
    for line in lines:
        col=line.split(",")
        require(len(col)==41 and col[0] in ("pilot-v1","repeater-v1"),"CSV layout")
        fields=[str(int(col[0]=="repeater-v1")),col[4],col[5],*col[11:15],*col[21:26],
                str(int(.1<float(col[35])<3))]
        rows.append(",".join(fields))
    proposed=("\n".join(rows)+"\n").encode("ascii")
    require(sha256(proposed).hexdigest()==CLEAN,"public projection")
    path.parent.mkdir(parents=True,exist_ok=True)
    write_new(path,proposed)


def groups(path):
    require(digest(path)==CLEAN,"input")
    data=[tuple(map(int,line.split(","))) for line in path.read_text().splitlines()]
    require(len(data)==19200,"length")
    for i in range(60):
        obs=[]
        test=i>=31
        visits=Counter()
        for seq,(tag,t,d,*cols) in enumerate(data[i*320:(i+1)*320],1):
            visible=tuple([d]+cols[:8])
            y,flag=cols[8:]
            require(seq==t and tag==int(test) and y in (1,2) and flag in (0,1),"ordered rows")
            state(visible)
            obs.append((visible,int(y==1),flag))
            visits[visible]+=1
        require(set(visits.values())=={1+int(test)},"exact repetition")
        yield test,obs


def state(visible):
    d,*v=visible
    a=v[4:]
    s=v[:4]
    require(d in (5,10) and len(a)==4 and set(a)=={1,2}
            and all(1<=x<=99 for x in s),"forced history")
    n=a.count(1)
    # Six times the observed mean difference is an integer.
    left=sum(x for x,k in zip(s,a) if k==1)
    delta=6*left//n-6*(sum(s)-left)//(4-n)
    return (1 if d==10 else -1),delta,2-n,(1 if a[-1]==1 else -1)


def features(st):
    h,delta,q,last=st
    x=tanh(delta/120.)
    f=(1.,x,float(q),float(last),x*q*q,x*x*x,x*q,float(q*q))
    return f+tuple(h*y for y in f)


def train_summary(pilot):
    counts=Counter()
    positive=Counter()
    for subject in pilot:
        for visible,y,_ in subject:
            idx=state(visible)
            counts[idx]+=1
            positive[idx]+=y
    return [[*idx,n,positive[idx]] for idx,n in sorted(counts.items())]


def fit(rows,dim):
    terms=[(features(tuple(st))[:dim],n,y) for *st,n,y in rows]
    require(sum(n for _,n,_ in terms)==9920 and all(0<=y<=n for _,n,y in terms),"training rows")
    runs=[(x,n) for x,n,y in terms]
    z=[fsum(x[j]*y for x,_,y in terms) for j in range(dim)]
    beta=[0.]*dim
    for _ in range(50):
        grad,hess=m.derivatives(runs,z,beta)
        step=m.solve(hess,grad)
        if max(map(abs,grad))<1e-7:
            return beta
        prev=m.likelihood(runs,z,beta)
        for j in range(24):
            nxt=[x-2.**(-j)*d for x,d in zip(beta,step)]
            if m.likelihood(runs,z,nxt)<=prev+1e-9:
                break
        else:
            raise ArithmeticError("descent")
        beta=nxt
    raise ArithmeticError("ridge fit")


def loss(p,y):
    require(0<p<1,"probability")
    return -log(p if y else 1.-p)


class Mixture:
    def __init__(self):
        self.totals=[0.]*4
        self.used=[]
        self.coefficients=[]

    def predict(self,p,r):
        logweights=[-x for x in self.totals]
        z=m.logsum(logweights)
        weights=[m.exp(x-z) for x in logweights]
        options=[p+(r-p)*w for w in WEIGHTS]
        self.coefficients.append(m.dot(weights,WEIGHTS))
        return m.dot(weights,options),options

    def update(self,pair,y):
        p,options=pair
        self.used.append(loss(p,y))
        self.totals=[old+loss(op,y) for old,op in zip(self.totals,options)]

    def check(self):
        v=fsum(self.used)
        require(abs(v-(log(4.)-m.logsum([-t for t in self.totals])))<1e-9
                and v-min(self.totals)<=log(4.)+1e-9,"mixture bound")
        return fsum(self.coefficients)/len(self.used)


def choose_near(st,history,key,fallback):
    h,delta,q,_=st
    candidates=[(round(abs(tanh(g[1]/120.)-tanh(delta/120.)),12),-index,y)
                for k,(g,index,y) in history.items()
                if k!=key and (g[0],g[2])==(h,q)]
    return (min(candidates)[2],True) if candidates else (fallback,False)


def episode(subject,params):
    """One participant, one causal pass. Cannot use any future outcome."""
    small,full=params
    profile=[0.]*16
    history={}
    direct=Mixture()
    neighbor=Mixture()
    trace=[]
    hits=0
    for i,(key,y,valid) in enumerate(subject):
        st=state(key)
        x=features(st)
        fixed=m.dot(full,x)
        p=m.sigmoid(fixed+m.dot(profile,x))
        if key not in history:
            probs=dict(ignore=m.sigmoid(m.dot(small,x[:8])),use=m.sigmoid(fixed),personal_first=p)
            history[key]=(st,i,y)
            profile=[.995*u+.03*(y-p)*z for u,z in zip(profile,x)]
            first=True
        else:
            past=history[key][-1]
            nearby,hit=choose_near(st,history,key,p)
            hits+=int(hit)
            a=direct.predict(p,past)
            b=neighbor.predict(p,nearby)
            probs=dict(personal=p,old20=a[1][2],near20=b[1][2],old_mix=a[0],near_mix=b[0])
            direct.update(a,y)
            neighbor.update(b,y)
            first=False
        trace.append((st,first,y,valid,probs))
    return trace,[hits,direct.check(),neighbor.check()]


def measure(trial,pilot,restrict):
    action=defaultdict(list)
    costs=defaultdict(list)
    for (h,delta,q,last),first,y,valid,probs in trial:
        if restrict and not valid:
            continue
        if first:
            if q!=0:
                action["info",h].append(float((q>0)==bool(y)))
            elif delta:
                action["lower",h].append(float((delta<0)==bool(y)))
        for k,p in probs.items():
            costs[k].append(loss(p,y))
    changes={}
    label="_pilot" if pilot else "_first"
    for event in ("info","lower"):
        a,b=action[event,1],action[event,-1]
        if a and b:
            changes[event+label]=sum(a)/len(a)-sum(b)/len(b)
    if pilot:
        return changes,{}
    risks={key:fsum(v)/len(v) for key,v in costs.items()}
    for k,(left,right) in DIRECTIONS.items():
        if left in risks and right in risks:
            changes[k]=risks[left]-risks[right]
    return changes,risks


def build(path):
    observed=list(groups(path))
    training=train_summary([v for t,v in observed if not t])
    params=[fit(training,dim) for dim in (8,16)]
    diff=defaultdict(list)
    cut=defaultdict(list)
    risks=defaultdict(list)
    rt_valid=0
    weights=[]
    for test,user in observed:
        rt_valid+=sum(v for _,_,v in user)
        if not test:
            trace=[(state(key),True,y,ok,{}) for key,y,ok in user]
        else:
            trace,summ=episode(user,params)
            weights.append(summ)
        for limited,dest in ((False,diff),(True,cut)):
            output,losses=measure(trace,not test,limited)
            for k,v in output.items():
                dest[k].append(round(v*SCALE))
            if not limited:
                for k,v in losses.items():
                    risks[k].append(v)
    archived=dict(training=training,deltas={k:sorted(v) for k,v in diff.items()},
                  sensitivity={k:sorted(v) for k,v in cut.items()},valid_rt=rt_valid,
                  losses={k:fsum(v)/29 for k,v in risks.items()},
                  nearby=sum(v[0] for v in weights),
                  avg_old_weight=fsum(v[1] for v in weights)/29,
                  avg_near_weight=fsum(v[2] for v in weights)/29)
    return archived


def rank(values,size):
    n=len(values)
    require(values==sorted(values) and all(type(i) is int for i in values)
            and n<=size,"paired values")
    k=0
    while k<n and 400*sum(comb(n,j) for j in range(k+1))<=2**n:
        k+=1
    interval=[(values[k-1]-.5)/SCALE,(values[-k]+.5)/SCALE] if k else [None,None]
    avg=sum(values)/(SCALE*n) if n else None
    how="uncertain"
    if k and n*2>=size:
        if interval[0]>0 and avg>.5/SCALE:
            how="support"
        elif interval[1]<0 and avg<-.5/SCALE:
            how="opposite"
    return dict(n=n,total=size,mean=avg,interval=interval,rank=k,verdict=how)


def derive(archive):
    require(set(archive["deltas"])==set(archive["sensitivity"])==set(TESTS),"family")
    stats={}
    for k in TESTS:
        n=31 if k.endswith("_pilot") else 29
        stats[k]=rank(archive["deltas"][k],n)
        temp=archive["sensitivity"][k]
        stats[k]["rt_sensitivity"]=dict(n=len(temp),mean=sum(temp)/(SCALE*len(temp)) if temp else None)
        if k in DIRECTIONS:
            l,r=DIRECTIONS[k]
            require(stats[k]["n"]==29 and
                    abs(stats[k]["mean"]-archive["losses"][l]+archive["losses"][r])<.501/SCALE,
                    "paired score conservation")
    return dict(plan=digest(LOCK),input=digest(DATA),comparisons=stats,
                params=[fit(archive["training"],dim) for dim in (8,16)],
                support=all(stats[k]["verdict"]=="support" for k in ("benefit","specific")),
                **{k:v for k,v in archive.items() if k not in ("training","deltas","sensitivity")})


def main():
    cli=ArgumentParser(description=__doc__)
    g=cli.add_mutually_exclusive_group(required=True)
    g.add_argument("--seal",action="store_true")
    g.add_argument("--verify",action="store_true")
    g.add_argument("--raw",type=Path)
    g.add_argument("--fetch",type=Path)
    cli.add_argument("--write",action="store_true")
    opt=cli.parse_args()
    require(not opt.write or opt.raw,"--raw required")
    check_lock()
    if opt.seal:
        write_new(LOCK,blob(plan()))
        print("Supplement",digest(LOCK))
        return
    require(LOCK.read_bytes()==blob(plan()),"supplement protocol")
    if opt.fetch:
        fetch(opt.fetch)
        return
    if opt.raw:
        arch=build(opt.raw)
        if opt.write:
            write_new(DATA,packed(arch))
    stored=json.loads(gzip.decompress(DATA.read_bytes()))
    if opt.raw:
        require(stored==arch,"archive mismatch")
    report=derive(stored)
    if opt.write:
        write_new(OUT,blob(report))
    require(report==json.loads(OUT.read_bytes()),"result mismatch")
    print("Feng supplement",digest(OUT),"support",report["support"])


if __name__=="__main__":
    main()
