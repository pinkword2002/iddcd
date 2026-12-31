"""Follow-up: isolate two steps of inference on new, controlled histories."""
from argparse import ArgumentParser
from math import isclose
from random import Random
from statistics import fmean
from pathlib import Path
import json
from belief221 import Field221,prob
from data219 import HERE,load_rows,save_rows,save_json,digest,jsonline
from source221 import frozen,SOURCES,lockinfo,CANDIDATE
from check218 import require
from stats220 import paired,resamples


START,N,ITERATIONS,DRAW=32170300,96,160,32170999
STAGES=("prior","pooled","complete","unconditional","conditional","neutral")
TASKS=(*SOURCES,"offset","rare")


def condition(name,t,a):
    if name in SOURCES:
        x=int(a<.5)
        q=SOURCES[name][t//80]
        return x,q if x else 1.-q
    if name=="offset":
        return int(a<.8),.65
    if name=="rare":
        x=int(a<.1)
        return x,.1 if x else .75
    raise ValueError("unknown condition")


class Rates:
    def __init__(self):
        self.n=[0.,0.]
        self.y=[0.,0.]

    def predict(self,x):
        return (1.+sum(self.y))/(2.+sum(self.n)),(1.+self.y[x])/(2.+self.n[x])

    def update(self,x,y):
        for k in (0,1):
            self.n[k]=self.n[k]*.96+(x==k)
            self.y[k]=self.y[k]*.96+(y if x==k else 0)


def before(f,x):
    f.misses={6:(90,0),7:(92,1)}
    f.contacts={1:[2,None,None],2:[1,None,None]}
    ledger={s:(j,.46,31+s*3,1) for s,j in enumerate((0,0,1,1,0,1,0,1))}
    ledger[0]=(1,.46,99,2)
    f.observe(100,0,0,1,ledger,CANDIDATE)
    ep=f.occasion
    m=ep.members[2]
    p0=prob(ep.forecast(104),m)
    ledger[1]=(x,.47,101,2)
    f.observe(102,1,0,x,ledger,CANDIDATE)
    require(ep is f.occasion and ep.near[2]==(1.,1),"event mismatch")
    w=ep.forecast(104)
    p1=prob(w,m)
    p2=prob(w,ep.members[2])
    rho=f.dependence()
    require(isclose(p2,(1.-rho)*p1+rho*x*sum(w),abs_tol=2e-15,rel_tol=0.),
            "wrong decomposition")
    return (p0,p1,p2),ledger


def sample(k):
    rand=Random(k)
    u=[(rand.random(),rand.random()) for _ in range(ITERATIONS)]
    outcomes={}
    for task in TASKS:
        f,rates=Field221(),Rates()
        records=[]
        for t,(a,b) in enumerate(u):
            x,g=condition(task,t,a)
            pred,ledger=before(f,x)
            values=(*pred,*rates.predict(x),.5)
            y=int(b<g)
            records.append((x,y,g,values))
            ledger[2]=(1-y,.44,103,2)
            f.observe(104,2,1,1-y,ledger,CANDIDATE)
            f.finish(CANDIDATE)
            f.last=0
            rates.update(x,y)
        outcomes[task]=records
    return dict(seed=k,values=outcomes)


def cell(records):
    expected=[fmean((p[j]-g)**2 for x,y,g,p in records) for j in range(len(STAGES))]
    real=[fmean((p[j]-y)**2 for x,y,g,p in records) for j in range(len(STAGES))]
    a,b,c,d,e,_=expected
    require(isclose(a+(b-a)+(c-b),c,rel_tol=0,abs_tol=1e-14),"risk composition")
    return dict(excess=expected,observed=real,irreducible=fmean(g*(1-g) for x,y,g,p in records),
                delta=(b-a,c-b,e-c,e-d))


def evaluate(data):
    draws=resamples(N,DRAW,100_000)
    require([x["seed"] for x in data]==list(range(START,START+N)),"subjects")
    out={}
    for task in TASKS:
        seq=[z["values"][task] for z in data]
        require(all(len(row)==ITERATIONS for row in seq),"short record")
        cells=[cell(row[80:]) for row in seq]
        parts={}
        for i,label in enumerate(("pooled-prior","complete-pooled",
                                  "conditional-complete","conditional-unconditional")):
            result=paired([row["delta"][i] for row in cells],draws,28,strict=True)
            parts[label]=result
        distribution={}
        for k in (0,1):
            values=[(x,y,g,p) for r in seq for x,y,g,p in r[80:] if x==k]
            distribution[str(k)]=dict(n=len(values),g=fmean(q[2] for q in values),
                 estimates={name:fmean(v[3][i] for v in values) for i,name in enumerate(STAGES)})
        out[task]=dict(test=parts,by_input=distribution,
                expected_excess={name:fmean(q["excess"][i] for q in cells) for i,name in enumerate(STAGES)},
                observed={name:fmean(q["observed"][i] for q in cells) for i,name in enumerate(STAGES)},
                irreducible=fmean(q["irreducible"] for q in cells))
    return dict(components=out,n=N,events=N*len(TASKS)*ITERATIONS,reps=100000,draw=DRAW)


def seal():
    require(json.loads((HERE/"source_lock221.json").read_bytes())==lockinfo(),"source trial changed")
    return dict(main=frozen(),code=digest(__file__),source=digest(HERE/"source_lock221.json"),
                 plan=digest(HERE/"decompose_plan221.md"))


if __name__=="__main__":
    arg=ArgumentParser()
    g=arg.add_mutually_exclusive_group()
    g.add_argument("--freeze",action="store_true")
    g.add_argument("--check",action="store_true")
    g.add_argument("--demo",action="store_true")
    arg.add_argument("--out",type=Path,default=HERE)
    args=arg.parse_args()
    lock=HERE/"decompose_lock221.json"
    if args.freeze:
        require(not lock.exists(),"already frozen")
        save_json(lock,seal())
    elif args.demo:
        print(cell(sample(32100091)["values"]["flat"]))
    else:
        require(json.loads(lock.read_bytes())==seal(),"revised sources")
        path=args.out/"decompose221.jsonl.gz"
        value=args.out/"decompose221.json"
        if not args.check:
            save_rows(path,(sample(k) for k in range(START,START+N)))
        stats=evaluate(list(load_rows(path)))
        stats.update(lock=digest(lock),raw=digest(path))
        if args.check:
            require(jsonline(json.loads(value.read_bytes()))==jsonline(stats),"different results")
        else:
            save_json(value,stats)
        for task,row in stats["components"].items():
            print(task,[round(q["mean"],6) for q in row["test"].values()])

