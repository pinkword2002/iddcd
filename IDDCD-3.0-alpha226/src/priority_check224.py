"""Recompute the equal-budget priority contrasts without the policy or its scorer."""
from fractions import Fraction as Q
from math import isclose,lcm
from random import Random
import json

from check218 import require
from data219 import HERE,load_rows,digest


def approximate(a,b):
    return isclose(float(a),float(b),rel_tol=0.,abs_tol=2e-14)


def exact(p,q,burden):
    x,y=Q(p),Q(q)
    # Marginalize each possible intervention over the two permutations of
    # its assigned vote vector. 00 and 11 never change under this reference.
    prob={"00":(1-x)*(1-y),"01":(1-x)*y,"10":x*(1-y),"11":x*y}
    require(sum(prob.values())==1,"lost probability")
    return sum(prob[z]*(Q(burden[z[::-1]])-Q(burden[z]))/2 for z in prob)


def interval(delta,draws):
    common=lcm(*(x.denominator for x in delta))
    weights=[int(common*x) for x in delta]
    values=sorted(sum(map(weights.__getitem__,idx)) for idx in draws)
    def point(q):
        at=49999*q
        i=int(at)
        return (values[i]+(at-i)*(values[i+1]-values[i]))/(common*48)
    return [point(Q(1,120)),point(Q(119,120))]


def check():
    raw=HERE/"priority224.jsonl.gz"
    report=json.loads((HERE/"priority224.json").read_bytes())
    require(digest(raw)==report["archive"] and digest(HERE/"priority224_lock.json")==report["lock"],
            "wrong priority data")
    order=[(i,c) for i in range(32460000,32460048) for c in ("pair","relay")]
    totals=[[Q(0) for j in range(3)] for i in range(48)]
    windows=0
    for i,((world,scene),row) in enumerate(zip(order,load_rows(raw),strict=True)):
        require((row["seed"],row["scene"])==(world,scene) and row["lock"]==report["lock"],"roster")
        events=row["path"]["events"]
        trials={f["at"]:f for f in row["forks"]}
        for start,stop in ((1024,1536),(1536,2049)):
            chosen=next((e for e in events if start<=e[0]<stop and len(e[1])==2),None)
            if chosen is None:
                continue
            windows+=1
            at,ids,(p,q),_,_=chosen
            trial=trials[at]
            require("pair" in trial["tags"] and len(trial["paths"])==4,"unsupported claim")
            for j,m in enumerate((12,48,192)):
                costs={z:x["means"][j] for z,x in trial["paths"].items()}
                value=exact(p,q,costs)
                saved,=[v for v in report["windows"][str(world)]
                        if v["step"]==at+1 and v["horizon"]==m and v["scene"]==scene]
                require(saved["ids"]==ids and approximate(value,saved["advantage"]),
                        "swapped orientation",world,at,m)
                totals[i//2][j]+=value/4
    require(windows==report["coverage"]["paired"],"paired window count")
    rng=Random(32460951)
    draws=[bytes(rng.randrange(48) for _ in range(48)) for _ in range(50000)]
    for j,n in enumerate((12,48,192)):
        actual=report["results"][str(n)]
        delta=[v[j] for v in totals]
        require(all(approximate(x,y) for x,y in zip(actual["per_world"],delta,strict=True))
            and approximate(actual["mean"],sum(delta)/48),"world mean",n)
        ci=interval(delta,draws)
        require(all(approximate(x,y) for x,y in zip(ci,actual["interval"],strict=True))
            and actual["passed"]==(ci[0]>0),"interval",n)
    print(windows,"paired windows confirmed, three matched intervals")


if __name__=="__main__":
    check()
