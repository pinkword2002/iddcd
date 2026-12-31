"""Train two matched competitors. --single and --fit-one never open paired training data."""
from argparse import ArgumentParser
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum
import os
from pathlib import Path
from statistics import fmean

from data219 import HERE, load_rows, save_rows, save_json, digest
from bench216 import check
from develop219 import Sampler219, jobs, step, STEPS, H, FIT
from offer219 import FIELDS, INDEX
from scenes217 import World217
from predict219 import predict_tree

P = .45
CONFIG = dict(n=60, depth=3, leaf=120, eta=.066)
FIRST = FIT[0]


def factual(job):
    (k,s,stream,assign),route=job
    a=Sampler219(stream,assign,route)
    w=World217(k,s)
    history=deque(maxlen=H)
    waiting=deque()
    acts=bytearray()
    events=[]
    for n in range(1,STEPS+1):
        item=step(a,w)
        acts.append(item[0])
        history.append(item[1])
        v=a._choice219
        if v and n+H-1<=STEPS:
            check(v["p"]==P and v["start"]==n,"logging policy")
            waiting.append((n,v["features"],v["chosen"]))
        if waiting and waiting[0][0]+H-1==n:
            number,x,action=waiting.popleft()
            value=x[INDEX["mean_gap"]]-sum(history)/H
            label=a.benefit.last
            check(label["start"]==number and label["chosen"]==action and
                  abs(value-label["reward"])<1.e-12,"actual response")
            events.append([number,x,action,value])
    check(not waiting,"truncated outcome")
    return dict(seed=k,scene=s,stream=stream,assign=assign,actions=sha256(acts).hexdigest(),
                route=route,events=events)


def verify(single,dual):
    """Independent post-fit reconciliation only. Keep the two fitting processes separate."""
    count=taken=0
    for r,d,j in zip(single,dual,jobs(),strict=True):
        for row in (r,d):
            check(tuple(row[key] for key in ("seed","scene","stream","assign"))==j,"training group")
        check(r["actions"]==d["actions"] and r["route"]==d["route"],"single log changed")
        for (n,x,a,y),(t,_,_,b,z,no,yes) in zip(r["events"],d["events"],strict=True):
            check((n,x,a)==(t,z,b) and type(a) is bool and len(x)==len(FIELDS),"observed row")
            check(y==x[INDEX["mean_gap"]]-(yes if a else no)[1],"unseen outcome substituted")
            count+=1
            taken+=a
    return dict(n=count,chosen=taken)


def pseudo(a,r,m):
    return (a-P)*(r-m)/(P*(1.-P))


def inputs(rows,both):
    x=[]; a=[]; y=[]; folds=[]
    for r,job in zip(rows,jobs(),strict=True):
        check(tuple(r[k] for k in ("seed","scene","stream","assign"))==job,"fit order")
        last=-6
        for event in r["events"]:
            if both:
                t,_,_,arm,features,no,yes=event
                label=no[1]-yes[1]
            else:
                t,features,arm,label=event
            check(t-last>=6 and t+H-1<=STEPS and len(features)==len(FIELDS)
                  and type(arm) is bool and abs(label)<=1.,"fit log")
            last=t
            x.append(features)
            y.append(label)
            a.append(arm)
            folds.append((r["seed"]-FIRST)%4)
    return x,a,y,folds


def train(rows,both):
    for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[name]="1"
    import numpy as np
    from sklearn.tree import DecisionTreeRegressor
    x,arms,observed,blocks=inputs(rows,both)
    X=np.asarray(x,dtype="float32")
    y=np.asarray(observed,dtype=float)
    fold=np.asarray(blocks)
    def regress(x0,y0,seed,query=None):
        intercept=fmean(y0)
        current=np.full(len(y0),intercept)
        if query is not None:
            predictions=np.full(len(query),intercept)
        trees=[]
        eta=CONFIG["eta"]
        for b in range(CONFIG["n"]):
            rule=DecisionTreeRegressor(max_depth=CONFIG["depth"],min_samples_leaf=CONFIG["leaf"],
                                       random_state=seed+b)
            rule.fit(x0,y0-current)
            current+=eta*rule.predict(x0)
            if query is not None:
                predictions+=eta*rule.predict(query)
            else:
                tr=rule.tree_
                tree=[]
                for j,(l,r) in enumerate(zip(tr.children_left,tr.children_right,strict=True)):
                    if l<0:
                        tree.append(float(eta*tr.value[j,0,0]))
                    else:
                        tree.append([int(tr.feature[j]),float(tr.threshold[j]),int(l),int(r)])
                trees.append(tree)
        if query is not None:
            return predictions
        head=dict(intercept=intercept,trees=trees)
        for row,p in zip(x0[::29],current[::29],strict=True):
            check(abs(predict_tree(head,row.tolist())-p)<2.e-14,"direct tree export")
        return head

    if not both:
        out=np.full(len(y),np.nan)
        for group in range(4):
            test=fold==group
            check(np.any(test) and np.all(np.isnan(out[test])),"overlap")
            out[test]=regress(X[~test],y[~test],2199800+100*group,X[test])
        check(np.isfinite(out).all(),"missing held-out prediction")
        y=pseudo(np.asarray(arms,dtype=float),y,out)
    model=regress(X,y,2199600)
    return dict(n=len(x),fields=list(FIELDS),head=model,configuration=CONFIG,
                label="paired" if both else "factual",mean=fmean(y),mean_square=fsum(v*v for v in y)/len(y))


def main():
    p=ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    for option in ("single","fit-one","fit-both","check"):
        group.add_argument("--"+option,action="store_true")
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    a=p.parse_args()
    original=a.data/"develop219.jsonl.gz"
    single=a.data/"one219.jsonl.gz"
    if a.single:
        route=json.loads((a.data/"tune_route219.json").read_bytes())["selected"]
        def rows():
            with ProcessPoolExecutor(max_workers=a.jobs) as pool:
                tasks=[(job,route) for job in jobs()]
                for k,r in enumerate(pool.map(factual,tasks),1):
                    if k%20==0:
                        print("factual",k,len(tasks),flush=True)
                    yield r
        save_rows(a.out/"one219.jsonl.gz",rows())
    elif a.check:
        match=verify(load_rows(single),load_rows(original))
        for mode,path in (("one",single),("both",original)):
            v=json.loads((a.data/(mode+"219.json")).read_bytes())
            check(v["source"]==digest(path) and v["n"]==match["n"]==39392 and
                  tuple(v["fields"])==FIELDS and v["configuration"]==CONFIG,"model data")
        print("observed matches paired factual side",match)
    else:
        path=original if a.fit_both else single
        obj=train(load_rows(path),a.fit_both)
        obj["source"]=digest(path)
        dest=a.out/("both219.json" if a.fit_both else "one219.json")
        save_json(dest,obj)
        print(obj["label"],obj["n"],obj["mean"],digest(dest),flush=True)


if __name__=="__main__":
    main()
