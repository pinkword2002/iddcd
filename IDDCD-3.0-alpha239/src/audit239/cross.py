
"""Second arithmetic check. No controller, production mask checker or primary inference called.

Re-tally risks with contiguous run groups, enumerate all 16 signal outcomes, and
bound every corrected resampling rank via downward-rounded polynomial products.
"""
from base64 import b64decode
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import groupby
from math import fsum
from struct import iter_unpack

from audit_check221 import step
from data219 import load_rows
from mass227 import ranks
from .design import (CASES, CHANGES, DATA, LEAD, PARENTS, REPORT, ROOT, SEEDS,
                     checked, guard, key, read, seal, store)
from .replay import calendar


def longest(values):
    return max((sum(1 for _ in run) for flag,run in groupby(values) if flag),default=0)


def evaluate(history,arm,seed,data):
    plant,training,plans=data
    scored=defaultdict(list)
    rows=[]
    count=0

    def measure(state,t,laws,raw):
        nonlocal count
        plant.schedules[1]=[None]*t+laws
        line=[]
        for (code,),day in zip(iter_unpack("<I16x",b64decode(raw["log"],validate=True)),
                               range(t,t+len(laws)),strict=True):
            state,_,_,_=step(plant,1,day,state,code%8,code//8%512)
            line.append(state[1])
        count+=len(line)
        guard(sum(max(x)>=.75 for x in line)==raw["severe"] and
              sum(max(x)==1. for x in line)==raw["cap"],"changed severe count",arm,seed)
        return state,line

    state,_=measure(plant.root,0,training,history["prefix"])
    full=[]
    for j,(record,(level,carry,blocked,paths,common)) in enumerate(
            zip(history["episodes"],plans,strict=True)):
        t=1024+120*j
        state,run=measure(state,t,blocked,record["gap"])
        full.extend(run)
        panel=record["branches"]
        copied=dict()
        for mode in ("native","all","once") if arm==LEAD else ("native",):
            kind=arm if mode=="native" else mode
            copied[mode]=[]
            for f,path in paths.items():
                if mode not in panel:
                    guard(mode=="once" and not record["trigger"],"imputed triggered case")
                    line=scored[arm,level+"."+f][-1]
                else:
                    raw=panel[mode]["paths"][f]
                    out,line=measure(state,t+20,path,raw)
                    if mode=="native" and carry==f:
                        full.extend(line)
                        next_state=out
                    if arm==LEAD and mode=="native":
                        changed=next((i for i,(a,b) in enumerate(iter_unpack(
                            "<4xI4xI4x",b64decode(raw["log"])),1) if a!=b and i<=common),0)
                        guard(changed==record["trigger"],"trigger mismatch",seed,j)
                scored[kind,level+"."+f].append(line)
                copied[mode].append(sum(max(x)>=.75 for x in line))
        state=next_state
        if arm==LEAD:
            rows.append((copied,bool(record["trigger"])))
    guard(len(full)==1200,"unequal continuation")
    scored[arm,"continuous"]=[full]
    compact={}
    for (who,case),windows in scored.items():
        s=c=0
        d=[]
        l=y=0
        for window in windows:
            peaks=list(map(max,window))
            s+=sum(x>=.75 for x in peaks)
            c+=peaks.count(1.)
            d.append(fsum(map(fsum,window)))
            l=max(l,longest(x>=.75 for x in peaks))
            y=max(y,*(longest(val>=.75 for val in column) for column in zip(*window,strict=True)))
        compact[who,case]=dict(S=s,C=c,D=fsum(d),L=l,Y=y)
    for who in ({arm,*CHANGES} if arm==LEAD else {arm}):
        compact[who,"overall"]={"S":sum(compact[who,c]["S"] for c in CASES)}
    return count,compact,rows


def enumerate_gate(a,b):
    """Integer losses on the product of four equiprobable labels and four tosses."""
    scores=Counter()
    possible=([0,0],[0,1],[1,0],[1,1])
    rules=(a,b)
    for name,success in (("50",2),("75",3),("100",4)):
        subtotal=Counter()
        for label in (0,0,1,2):
            for draw in range(4):
                bit=int((label==0)==(draw<success))
                for i,table in enumerate(possible):
                    subtotal[i]+=rules[table[bit]][label]
                if success==2:
                    scores["label_min"]+=min(a[label],b[label])
        scores["native"]=subtotal[0]
        scores["fallback"]=subtotal[3]
        scores["gate"+name]=subtotal[1]
        scores["reverse"+name]=subtotal[2]
        scores["table"+name]=min(subtotal.values())
    scores["blind_min"]=min(scores["native"],scores["fallback"])
    return scores


def paired(raw,seed,stamp):
    guard(raw["seed"]==seed and raw["key"]==key(seed) and raw["lock"]==stamp,"wrong raw row")
    costs={k:Counter() for k in CHANGES}
    active=Counter()
    data=calendar(seed)
    tally={}
    steps=0
    for arm in PARENTS:
        n,amounts,windows=evaluate(raw["history"][arm],arm,seed,data)
        steps+=n
        tally.update(amounts)
        for sample,trigger in windows:
            for k in CHANGES:
                event=enumerate_gate(sample["native"],sample[k])
                costs[k].update(event)
                active[k]+=(k=="all" or trigger)
    return steps,tally,costs,active


def targets():
    for ref in (*PARENTS[1:],*CHANGES):
        local=ref in CHANGES
        yield "local" if local else "overall","overall/"+ref+"/S"
        for case in list(CASES)+([] if local else ["continuous"]):
            yield "local" if local else "condition",case+"/"+ref+"/S"
            for m in "SCDLY":
                yield "safety",case+"/"+ref+"/"+m
        for p in ("relief.","persist."):
            yield "mutation",p+"stable-"+p+"relapse/"+ref+"/S"
            yield "mutation",p+"relapse-"+p+"third/"+ref+"/S"
        for f in ("stable","relapse","third"):
            yield "mutation","persist."+f+"-relief."+f+"/"+ref+"/S"
        if local:
            for z in ("native","fallback","independent"):
                yield "signal",ref+"/gate75-"+z


def individual(case,group,rows):
    if group=="signal":
        alt,code=case.split("/")
        ref=code.split("-")[-1]
        if ref=="independent":
            ref="gate50"
        return [x[2][alt]["gate75"]-x[2][alt][ref] for x in rows],16000
    pair,ref,measure=case.split("/")
    target,*extra=pair.split("-")
    series=[]
    for _,tally,_,_ in rows:
        x=tally[LEAD,target][measure]-tally[ref,target][measure]
        if extra:
            x-=tally[LEAD,extra[0]][measure]-tally[ref,extra[0]][measure]
        series.append(x)
    base={"continuous":1200,"overall":3000}.get(target,500)
    return series,(1 if measure in "LY" else base*(5 if measure=="D" else 1))


def certify(readout,group,code,rows,size):
    data,unit=individual(code,group,rows)
    guard(readout["mean"]==fsum(data)/(unit*len(rows)) and
          [readout[k] for k in ("lower","same","higher")]==
          [sum(x<0 for x in data),sum(x==0 for x in data),sum(x>0 for x in data)],
          "paired arithmetic disagreement",group,code)
    measure=code.split("/")[-1]
    tolerance=dict(S=.01,C=.005,D=.005,L=25,Y=12).get(measure)
    q=readout.get("resolution")
    pad=Fraction(0)
    guard((q is not None)==(measure=="D"),"unexpected rounding")
    if q:
        guard(q in (4000,40000),"changed precision")
        data=[round(x*q/unit) for x in data]
        pad=Fraction(1,2*q)+Fraction(1,10**12)
        guard(readout["padding"]==float(pad),"lost error bound")
    proof=ranks(data,size)
    left,right=proof["order"]
    denominator=len(rows)*(q or unit)
    lo=Fraction(left,denominator)-pad
    hi=Fraction(right,denominator)+pad
    guard([left,right]==readout["order"] and denominator==readout["denominator"] and
          [float(lo),float(hi)]==readout["interval"] and readout["improved"]==(hi<0)
          and readout["worse"]==(lo>0),"rank or interval disagreement",group,code)
    if group=="safety":
        margin=Fraction(str(tolerance))
        guard(readout["margin"]==tolerance and readout["passed"]==(hi<=margin)
              and readout["excessive"]==(lo>margin),"changed protection",code)
    return proof["places"]


def check(report,rows):
    guard(report["steps"]==sum(x[0] for x in rows) and report["worlds"]==len(rows),"wrong totals")
    for alt in CHANGES:
        states=Counter()
        for _,_,costs,_ in rows:
            states.update(costs[alt])
        n=sum(x[3][alt] for x in rows)
        info=report["mechanisms"][alt]
        guard(dict(states)==info["numerators"] and info["denominator"]==160*len(rows) and
              info["counts"]["active"]==n,"signal table mismatch")
    shape=dict(condition=56,overall=8,safety=340,local=14,mutation=70,signal=6)
    guard(report["families"]==shape==dict(Counter(g for g,_ in targets())) and
          {k:len(v) for k,v in report["tests"].items()}==shape,
          "family changed")
    resolution=Counter()
    for group,code in targets():
        p=certify(report["tests"][group][code],group,code,rows,shape[group])
        resolution[str(p)]+=1
    tests=report["tests"]
    approval=dict(overall=all(t["improved"] for t in tests["overall"].values()),
                  all=tests["local"]["overall/all/S"]["improved"],
                  no_harm=not any(t["worse"] for k in ("condition","local") for t in tests[k].values()),
                  safety=all(t["passed"] for t in tests["safety"].values()))
    guard(approval==report["gates"] and report["supported"]==all(approval.values()),
          "gate disagrees")
    return dict(confirmed=sum(resolution.values()),rank_precision=dict(resolution),
                choices_repriced=len(rows)*10*2,worlds=len(rows),steps=report["steps"])


def main():
    stamp=checked()
    report=read(REPORT)
    guard(report["seal"]==stamp and report["data"]==seal(DATA),"wrong signed data")
    rows=[paired(w,s,stamp) for s,w in zip(SEEDS,load_rows(DATA),strict=True)]
    out=check(report,rows)
    store(ROOT/"cross.json",dict(data=seal(DATA),report=seal(REPORT),**out))
    print(out)


if __name__=="__main__":
    main()
