"""Separate, single-trajectory evaluation. estimate() has no fork or simulator API."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from math import fsum,isclose
from pathlib import Path
from random import Random
from statistics import fmean
import json

from data219 import HERE,save_json,save_rows,load_rows
from bench219 import draws,bounds
from bench217 import check,check_cost,static_checks
from mind219 import Individual219
from scenes217 import SCENES,World217
from gate219 import rate

N,H=1536,12
SEEDS=tuple(range(2198600,2198728))

def jobs():
    src=Random(2198951)
    return [(k,s,src.getrandbits(64)) for k in SEEDS for s in SCENES]

def single(task):
    k,s,stream=task
    world=World217(k,s)
    agent=Individual219(714,stream=stream)
    records=[]
    D=[sum(world.gaps)/5]
    for t in range(1,N+1):
        o,d,rates,old=world.public,world.gaps,world.rates,agent.provisional
        cmd=agent.decide(o,d)
        static_checks(agent,agent.last,cmd,o,old)
        v=agent._choice219
        if v:
            records.append({x:v[x] for x in ("start","p","p0","chosen","gain",
                                                "legacy_prior","raw","m1","m0")})
        tokens=agent.last["tokens"]
        receipt=world.step(cmd,tokens)
        check_cost(o,d,rates,cmd,tokens,receipt)
        agent.receive(receipt)
        D.append(sum(receipt.gaps)/5)
    q=agent.progress219()
    return dict(seed=k,scene=s,stream=stream,observed=D,offers=records,count=q["completed"],
                aipw=q["aipw"],predicted=q["predicted"],mean_return=q["observed_return"])

def contrast(f,g,score):
    return 2.*(f-g)*score+g*g-f*f

def estimate(D,offers,rate):
    """Only outcomes on the realized path, choices, propensities and predictions."""
    prev=-6
    settled=[]
    for v in offers:
        n,p,take=v["start"],v["p"],v["chosen"]
        check(n-prev>=6 and 1<=n<len(D) and .1<=p<=.9 and type(take) is bool,"invalid allocation")
        prev=n
        if n+H>len(D):
            continue
        reward=D[n-1]-sum(D[n:n+H])/H
        a,b=v["m1"],v["m0"]
        # An algebraic form independent of the controller's implementation.
        score=(int(take)-p)*(reward-(1.-p)*a-p*b)/(p*(1.-p))
        f=v["gain"]
        out=dict(gain=score,null=contrast(f,0.,score),
                 time=contrast(f,v["legacy_prior"],score),
                 offline=contrast(f,v["raw"],score),rate=(p-rate)*score,learn=(p-v["p0"])*score)
        settled.append((take,reward,f,1./(p if take else 1.-p),out))
    return settled

def summarize(rows):
    ref=rate()
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"wrong sample")
    by={k:[] for k in SEEDS}
    count=0
    for r in rows:
        check(len(r["observed"])==N+1 and all(0<=d<=1 for d in r["observed"]),"invalid observation")
        group=estimate(r["observed"],r["offers"],ref)
        check(len(group)==r["count"],"missing outcomes")
        count+=len(r["offers"])
        if group:
            for k,fn in (("aipw",lambda x:x[-1]["gain"]),("predicted",lambda x:x[2]),
                         ("mean_return",lambda x:x[1])):
                check(isclose(fmean(fn(x) for x in group),r[k],rel_tol=0.,abs_tol=1.e-12),k)
        by[r["seed"]].extend(group)
    pooled=[x for g in by.values() for x in g]
    arms={}
    for arm in (0,1):
        side=[r for r in pooled if r[0]==arm]
        w=[r[3] for r in side]
        arms[str(arm)]=dict(n=len(side),max_weight=max(w),mean_weight=fmean(w),
          effective=fsum(w)**2/fsum(x*x for x in w),unadjusted=fmean(r[1] for r in side),
          realized_prediction=fmean(r[2] for r in side))
    sample=draws(len(SEEDS),2198952)
    n=[len(g) for g in by.values()]
    den=[sum(n[i] for i in s) for s in sample]
    check(min(den)>0,"undefined bootstrap")
    results={}
    for key in pooled[0][-1]:
        v=[fsum(x[-1][key] for x in g) for g in by.values()]
        ci=bounds(v,sample,6,den)
        results[key]=dict(mean=fsum(v)/sum(n),interval=ci,passed=ci[0]>0)
    return dict(rate=ref,n=len(pooled),censored=count-len(pooled),worlds=len(rows),
                steps=N*len(rows),arms=arms,tests=results,forecast=fmean(x[2] for x in pooled),
                naive=arms["1"]["unadjusted"]-arms["0"]["unadjusted"])

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=args.out/"factual219.jsonl.gz"; out=args.out/"factual219.json"
    if args.check:
        result=summarize(list(load_rows(data)))
        check(result==json.loads(out.read_bytes()),"single-history results changed")
    else:
        rows=[]
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            for i,row in enumerate(pool.map(single,jobs()),1):
                rows.append(row)
                if i%20==0:
                    print(i,len(jobs()),flush=True)
        save_rows(data,rows)
        result=summarize(rows)
        save_json(out,result)
    print(result)
