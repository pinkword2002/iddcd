"""Numerical second pass for the two follow-ups. No import of either active policy.

The future test uses rational probabilities at each endpoint. For the paired
release test the site calendar and receipt physics come from the audit checker.
The archived action and hold masks are data, not recomputed by this pass.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from fractions import Fraction as F
from math import fsum
from random import Random
import gzip
import json

from forecast_cross225 import must,path,severe,sha,no_duplicates,ROOT
from audit225_check import WIRE,calendar,step

EPS=2e-12
ITERS=50000
LOCK1="5c717af97f3a7c95c6ecfcf14545e43b6c0c038ef849efbf1c69f4a74c8abbb2"
LOCK2="255fb2abcc14e2b246d66a75cee851046b3ee9c6c9e0f0c4b4d12561ff8bb0e5"


def rows(name,seal,first,size):
    with gzip.open(ROOT/(name+"225.jsonl.gz")) as h:
        for i,line in zip(range(first,first+size),h,strict=True):
            q=json.loads(line,object_pairs_hook=no_duplicates)
            must(q["spec"][0]==i and q["seal"]==seal,"mixed assignment",i)
            yield i,q["result"]


def future(record):
    t=record["at"]
    must(1344<=t<=2048 and len(record["groups"])==4,"scope")
    actual=path(record["factual"],t+192)
    tally=Counter()
    f,_,_,_,m=map(F,record["groups"][0]["learn"]["forecast"]["estimates"][0])
    for j,c in enumerate(record["groups"]):
        for name in ("learn","base"):
            g=c[name]
            prob=F(g["event"][2][0])
            costs={}
            for bit in ("0","1"):
                seq=path(g["trials"][bit]["actions"],192,actual[:t])
                if j==0 and name=="learn" and bit==g["event"][3]:
                    must(seq==actual[t:],"missing observed history")
                costs[bit]=F(severe(seq),192)
            tally[name]+=costs["0"]*(1-prob)+costs["1"]*prob
            if name=="learn":
                effect=costs["0"]-costs["1"]
                tally["mse0"]+=effect**2
                tally["mse192"]+=(effect-f)**2
    tally["mseAgree"]=tally["mse192" if f*m>0 else "mse0"]
    tally["agree"]=tally["learn" if f*m>0 else "base"]
    return {k:v/4 for k,v in tally.items()}


def choices(seed,row,cues):
    plant,warm,seq=calendar(seed)
    plant.schedules["rep"]=list(warm)
    def advance(root,at,record,ledger,tag=None):
        data=[]
        active=[]
        for j,(x,*_) in enumerate(WIRE.iter_unpack(b64decode(record["log"],validate=True))):
            site=root[0]
            active.append(at+j-ledger.get(-1,-10000)<12)
            root,purpose,_,_=step(plant,"rep",at+j,root,x%8,(x//8)%512)
            if purpose>=0:
                latest,earlier,stamp=ledger.get(site,(None,None,0))
                if latest!=purpose:
                    if earlier==purpose and at+j+1-stamp<=48:
                        ledger[-1]=at+j+1
                    ledger[site]=(purpose,latest,at+j+1)
            data.append(root[1])
        if tag:
            cues[tag]["any"]+=int(any(active))
            cues[tag]["mid"]+=int(any(active[8:48]))
        return root,data
    history={}
    state,initial=advance(plant.root,0,row["training"],history)
    must(len(initial)==1024,"training")
    total=Counter()
    for j,(episode,setup) in enumerate(zip(row["results"],seq,strict=True)):
        _,u,branches,_=setup
        t=1024+j*112
        plant.schedules["rep"][t:]=u
        state,head=advance(state,t,episode["block"],history)
        must(len(head)==18,"blocked phase")
        nxt=None
        for scene in ("quick16","long16"):
            plant.schedules["rep"][t+18:]=branches[scene]
            for method in ("full","pair","broad","off"):
                q=episode["output"][method]["paths"][scene]
                ledger=history.copy()
                end,g=advance(state,t+18,q,ledger,scene+"."+method)
                must(len(g)==94,"branch size")
                if method=="full" and scene==episode["continue_with"]:
                    nxt=end,ledger
                upper=[max(d) for d in g]
                over=[int(v>=.75) for v in upper]
                excess=upper.count(1.)
                must((sum(over),sum(over[8:48]),excess)==(q["severe"],q["acute"],q["limit"]),
                     "burden",seed,j,scene,method)
                total[scene,method,"S40"]+=F(sum(over[8:48]),400)
                total[scene,method,"S94"]+=F(sum(over),940)
                total[scene,method,"C94"]+=F(excess,940)
                total[scene,method,"D94"]+=fsum(a for b in g for a in b)/4700.
        must(nxt is not None,"parent")
        state,history=nxt
    return total


def pct(v,p):
    i,j=divmod((len(v)-1)*p.numerator,p.denominator)
    return v[i]+(v[i+1]-v[i])*(j/p.denominator)


def compare(ref,worlds,seed,is_release):
    columns={}
    for k,q in ref.items():
        if is_release:
            scene,arms,metric=k.split(".")
            a,b=arms.split("-")
            left,right=(scene,a,metric),(scene,b,metric)
            size=6 if metric=="S40" else 12
        else:
            left,right=k.split("-")
            size=3
        must(q["n"]==len(worlds) and q["family"]==size,"bootstrap unit")
        columns[k]=[float(w[left]-w[right]) for w in worlds]
    rng=Random(seed)
    n=len(worlds)
    stats={k:[] for k in ref}
    for _ in range(ITERS):
        idx=[rng.randrange(n) for j in range(n)]
        for k,col in columns.items():
            stats[k].append(fsum(map(col.__getitem__,idx))/n)
    errors=[]
    for k,q in ref.items():
        v=sorted(stats[k])
        tail=F(1,40*q["family"])
        m=fsum(columns[k])/n
        lo,hi=pct(v,tail),pct(v,1-tail)
        errors.extend([abs(lo-q["interval"][0]),abs(hi-q["interval"][1]),abs(m-q["mean"])])
        guard=is_release and q["family"]==12
        expected=(hi<=q["margin"] if guard else hi<0)
        must(expected==q["passed"] or abs(hi-q["margin"])<EPS,"decision boundary",k)
    must(max(errors)<EPS,"disagreement",max(errors))
    return dict(n=n,tests=len(ref),max_error=max(errors))


def run(name):
    other=name=="reopen"
    summary=ROOT/(name+"_stats225.json")
    result=json.loads(summary.read_bytes(),object_pairs_hook=no_duplicates)
    seal=LOCK2 if other else LOCK1
    must(sha(ROOT/(name+"225.jsonl.gz"))==result["archive"] and result["lock"]==seal,"archive")
    if other:
        cues={s+"."+m:Counter() for s in ("quick16","long16") for m in ("full","off","pair","broad")}
        vals=[choices(seed,o,cues) for seed,o in rows(name,seal,32590000,64)]
        for item,d in cues.items():
            s,m=item.split(".")
            must(d["any"]==result["counts"][s][m]["seen"] and 0<=d["mid"]<=d["any"],"cue timing")
        ref=result["selection"]|result["alternatives"]|result["safety"]
    else:
        vals=[future(o) for _,o in rows(name,seal,32560000,128)]
        ref=result["prediction"]|result["behavior"]
    must(len(ref)==(24 if other else 6),"missing family")
    value=compare(ref,vals,32590903 if other else 32560713,other)
    if other:
        value["trigger_windows"]={k:dict(v) for k,v in cues.items()}
    print(name,value,flush=True)
    return dict(value,stats=sha(summary),archive=result["archive"])


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    p.add_argument("--forecast-only",action="store_true")
    cli=p.parse_args()
    q=run("future")
    if not cli.forecast_only:
        out=ROOT/"supplement_check225.json"
        both=dict(future=q,reopen=run("reopen"),script=sha(ROOT/"supplement_check225.py"))
        if cli.write:
            out.write_text(json.dumps(both,indent=2,sort_keys=True)+"\n")
        must(json.loads(out.read_bytes())==both,"cross-check output")
