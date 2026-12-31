"""Fit only on the locked development pairs. Pure-Python deployed tree interpreter."""
from argparse import ArgumentParser
from pathlib import Path
import os
for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"

import json
from statistics import fmean
from data219 import HERE,digest,save_json,load_rows
from develop219 import validate,H
from offer219 import FIELDS,INDEX
from predict219 import predict_tree
from bench216 import check

# One table of fixed, shallow regressions per quantity. No test-driven stopping.
CONFIG={"change":(72,3,90,.09),"gap":(60,3,120,.066),
        "severe":(52,3,120,.055),"focus":(52,3,120,.055),"mid":(72,3,100,.08)}

def training(rows):
    matrix=[]
    labels={k:[] for k in CONFIG}
    for r in rows:
        for _,_,_,_,x,no,yes in r["events"]:
            matrix.append(x)
            labels["change"].append(float(no[0][1:]!=yes[0][1:]))
            labels["gap"].append(no[1]-yes[1])
            labels["focus"].append(no[3]-yes[3])
            labels["severe"].append((no[2]-yes[2])/H)
            labels["mid"].append(x[INDEX["mean_gap"]]-(no[1]+yes[1])/2)
    return matrix,labels

def fit(rows):
    import numpy as np
    from sklearn.tree import DecisionTreeRegressor
    x,y=training(rows)
    X=np.array(x,dtype="float32")
    c=np.asarray(y["change"],dtype=bool)
    route=X[:,INDEX["same_destination"]].astype(bool)
    stable={}
    heads={}
    for n,(name,(steps,depth,leaf,eta)) in enumerate(CONFIG.items()):
        target=np.asarray(y[name],dtype=float)
        if name not in ("mid","change"):
            stable[name]=fmean(target[~c])
            x1,t=X[c],target[c]
        else:
            x1,t=X,target
        b=fmean(t)
        fitted=np.full(len(t),b)
        trees=[]
        for it in range(steps):
            rule=DecisionTreeRegressor(max_depth=depth,min_samples_leaf=leaf,
                        random_state=2197100+n*100+it)
            rule.fit(x1,t-fitted)
            fitted+=eta*rule.predict(x1)
            q=rule.tree_
            tree=[]
            for i,(l,r) in enumerate(zip(q.children_left,q.children_right,strict=True)):
                if l<0:
                    tree.append(float(eta*q.value[i,0,0]))
                else:
                    tree.append([int(q.feature[i]),float(q.threshold[i]),int(l),int(r)])
            trees.append(tree)
        head=heads[name]=dict(intercept=b,trees=trees)
        # The deployed interpreter must reproduce training-library predictions.
        for v,w in zip(x1[::23],fitted[::23],strict=True):
            check(abs(predict_tree(head,v.tolist())-w)<2.e-14,"fit export",name)
    return dict(fields=list(FIELDS),config=CONFIG,heads=heads,stable=stable,
                n=len(x),changed=int(sum(c)),constant=fmean(y["change"]),
                same=[fmean(c[~route]),fmean(c[route])])

def main():
    p=ArgumentParser()
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    path=args.data/"develop219.jsonl.gz"
    route=json.loads((args.data/"tune_route219.json").read_bytes())["selected"]
    rows=list(load_rows(path))
    validate(rows,route)
    model=fit(rows)
    model.update(source=digest(path),route=route)
    save_json(args.out/"prior219.json",model)
    print("trained",model["n"],model["changed"],model["constant"],model["same"])

if __name__=="__main__":
    main()
