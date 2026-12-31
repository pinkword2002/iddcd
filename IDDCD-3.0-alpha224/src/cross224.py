"""Independent interval checks for two supplementary studies. Does not import either study.

Warning: use step flags for the outcome, and rank the score against all adverse/nonadverse
pairs (ties count half). Child: integrate every archived branch with exact rational
probability, and rebuild squared errors before any world-level pooling.
"""
from argparse import ArgumentParser
from base64 import b64decode
from bisect import bisect_left, bisect_right
from collections import Counter,defaultdict
from fractions import Fraction as Q
from math import isclose,lcm,prod
from random import Random
import json
import zlib

from check218 import require
from data219 import HERE,digest,load_rows


def close(x,y):
    if x is None or y is None:
        return x is y
    return isclose(float(x),float(y),rel_tol=0.,abs_tol=2e-14)


def compare(x,y):
    if x is None or y is None:
        return x is y
    return all(close(i,j) for i,j in zip(x,y,strict=True))


def draws(seed,size):
    rng=Random(seed)
    return [bytes(rng.randrange(size) for j in range(size)) for i in range(50000)]


def bounds(nums):
    order=sorted(nums)
    if len(order)<160:
        return None
    def percentile(top):
        i,rem=divmod((len(order)-1)*top,160)
        value=(160-rem)*order[i]+rem*order[i+1]
        return Q(value,160) if isinstance(value,int) else value/160
    return (percentile(1),percentile(159))


def match(values,samples,test):
    n=len(values)
    scale=lcm(*(x.denominator for x in values))
    units=[int(v*scale) for v in values]
    endpoints=bounds(sum(map(units.__getitem__,d)) for d in samples)
    ends=[x/(scale*n) for x in endpoints]
    require(compare(test["interval"],ends) and close(sum(values)/n,test["mean"])
            and test["passed"]==(endpoints[1]<0) and test["worse"]==(endpoints[0]>0),
            "interval mismatch",test["interval"],ends)
    if "by_world" in test:
        require(compare(values,test["by_world"]),"world differences")
    require(test["lower"]==sum(x<0 for x in units) and test["equal"]==units.count(0) and
            test["higher"]==sum(x>0 for x in units),"direction")


def inputs(stem):
    report=json.loads((HERE/(stem+".json")).read_bytes())
    raw=HERE/(stem+".jsonl.gz")
    require(report["archive"]==digest(raw) and report["lock"]==digest(HERE/(stem+"_lock.json")),
            "study provenance",stem)
    return report, load_rows(raw)


def area(scores,cases,index):
    # Direct pair concordance with half credit for a tie, via two binary searches.
    a=sorted(scores[i] for i in index if not cases[i])
    b=[scores[i] for i in index if cases[i]]
    if a and b:
        return sum(bisect_left(a,v)+bisect_right(a,v) for v in b)/(2*len(a)*len(b))


def warning():
    report,rows=inputs("prospect224")
    truth,ratios,totals=[],[],[]
    confusion=Counter()
    for j,(row,held) in enumerate(zip(rows,report["per_pair"],strict=True)):
        seed=32442000+j
        require(row["spec"][1]==held["seed"]==seed and row["lock"]==report["lock"],"alert seed")
        exposure=zlib.decompress(b64decode(row["exposure"],validate=True))
        n,y=sum(exposure[::2]),sum(exposure[1::2])
        score=Q(y,n or 1)
        alarm=n>=12 and score>=Q(1,4)
        require(len(exposure)==768 and (n,y,alarm)==(held["n"],held["failures"],held["alarm"]),
                "different exposure")
        raw={k:zlib.decompress(b64decode(v["actions"],validate=True)) for k,v in row["arms"].items()}
        require({len(v) for v in raw.values()}=={6720} and len({x[:2304] for x in raw.values()})==1
                and raw["gate"]==raw["silent" if alarm else "allow"],"gate changed history")
        high={k:sum(bool(b&16) for b in v[2306::3]) for k,v in raw.items()}
        require(all(held[k]==v for k,v in high.items()),"incorrect adverse counts")
        bad=high["allow"]>=high["silent"]+15
        confusion[("tp" if bad else "fp") if alarm else ("fn" if bad else "tn")]+=1
        truth.append(bad)
        ratios.append(score)
        totals.append(high)
    require(len(truth)==96 and Counter(report["confusion"])==confusion and
            sum(truth)==report["positives"],"confusion counts")
    ranks=[sorted(set(ratios)).index(x) for x in ratios]
    indexes=draws(32449123,96)
    scores=[area(ranks,truth,d) for d in indexes]
    usable=[s for s in scores if s is not None]
    ends=bounds(usable)
    require(close(area(ranks,truth,range(96)),report["auc"]) and compare(ends,report["interval"])
            and scores.count(None)==report["unusable"] and
            bool(ends and ends[0]>.5 and len(usable)>=49500)==report["informative"],"AUC")
    for a,b in (("gate","allow"),("gate","silent"),("adaptive","allow")):
        match([Q(v[a]-v[b],1472) for v in totals],indexes,report["tests"][a+"-"+b])
    print("96 paired warnings, exact confusion table, concordance and three intervals verified")


def marginal(paths,j,probs,horizon):
    # Difference of conditional expected costs. A permitted candidate is the second term.
    require(set(paths)==({"0","1"} if len(probs)==1 else {"00","01","10","11"}),"missing branch")
    total=Q()
    for key,path in paths.items():
        mass=prod(Q(p) if bit=="1" else 1-Q(p) for bit,p in zip(key,probs,strict=True))
        signed=mass/(1-Q(probs[j])) if key[j]=="0" else -mass/Q(probs[j])
        total+=signed*Q(path["means"][1 if horizon=="48" else 2])
    return total


def children():
    report,rows=inputs("birth224")
    worlds=[]
    count=0
    for i,(row,(seed,scene)) in enumerate(zip(rows,
            ((x,s) for x in range(32470000,32470064) for s in ("pair","relay")),strict=True)):
        require((row["seed"],row["scene"])==(seed,scene) and row["lock"]==report["lock"],"seed")
        events={e[0]:e for e in row["path"]["events"]}
        nodes={q[0]:q for q in row["births"]}
        first={}
        for t,o in events.items():
            if t<=2048:
                for uid in o[1]:
                    if uid in nodes:
                        first.setdefault(uid,t)
        forks={x["at"]:x for x in row["forks"]}
        summary=report["items"][str(seed)][i%2]
        saved={j["id"]:j for j in summary}
        require(len(summary)==len(saved) and set(saved)==set(first),"wrong child sample")
        charges=[(t+48,v) for t,info in row["settled"] for uid,v in
                 zip(events[t][1],info["credit"],strict=True) if uid in nodes]
        results=defaultdict(list)
        for uid,t in first.items():
            q=saved[uid]
            e=events[t]
            node=nodes[uid]
            completed=[Q(v) for issued,v in charges if issued<node[1]]
            w=[Q(.93)**b for b in reversed(range(len(completed)))]
            pooled=sum(k*v for k,v in zip(w,completed,strict=True))/(10+sum(w))
            require(q["born"]==node[1] and close(q["pooled"],pooled) and q["family"]==node[-1]
                    and q["step"]==t+1 and q["zero"]==0.,"forecast inputs")
            for horizon in ("48","192"):
                value=marginal(forks[t]["paths"],e[1].index(uid),e[2],horizon)
                require(close(value,q["effects"][horizon]),"reversed marginal")
                # Use the controller's rounded forecast as deployed.
                for ref in ("zero","pooled"):
                    d=(Q(q["family"])-value)**2-(Q(q[ref])-value)**2
                    results[horizon+"-"+ref].append(d)
            count+=1
        worlds.append({k:sum(results[k],start=Q())/max(len(first),1) for k in report["tests"]})
    require(len(worlds)==128 and count==report["coverage"]["tested"],"coverage")
    indexes=draws(32470993,64)
    for k in ("48-zero","48-pooled","192-zero","192-pooled"):
        pairs=[(w[k]+u[k])/2 for w,u in zip(worlds[::2],worlds[1::2],strict=True)]
        match(pairs,indexes,report["tests"][k])
    print(count,"child marginal pairs and four forecast intervals verified")


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("part",nargs="?",choices=("birth","warning","both"),default="both")
    args=p.parse_args()
    if args.part!="birth":
        warning()
    if args.part!="warning":
        children()
