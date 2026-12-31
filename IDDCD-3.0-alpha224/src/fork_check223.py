"""Independent integer-physics replay of the same-history interventions.

The replay sees no learner and reconstructs every loss from the simulated schedule.
For each start it integrates over *all* random authorizations, including no effect.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import product,zip_longest
from math import fsum,prod,sqrt
from pathlib import Path
from statistics import fmean
import json

import fork223 as f
from calibrate221 import calendar
from check218 import physical,require
from check223 import close,burden,single
from data219 import HERE,digest,load_rows,save_json,jsonline
from physical221 import SHORT,decode
from stats220 import paired,resamples

REPORT=HERE/"fork223.json"
H=12
N=f.LENGTH
WARM=1024
BASES=("flat","deny","allow")


def validate_path(ledger,at,state,ticks,raw):
    require(len(ledger)==H,"horizon")
    last=-10
    paths=raw[at-31:at]+[tuple(r[:2]) for r in ledger]
    require(len(paths)==31+H,"incomplete rolling history")
    costs=[]
    history=[]
    for index,(code,flag) in enumerate(paths):
        cmd=code&7
        launch=code>>15
        reads=(code>>12)&7
        event=flag&7
        require(0<=flag<64 and event<=4 and launch==int(event==4) and reads==int(event==3)
                and (not launch or cmd in (1,2,3)) and (not(flag&8) or event in (2,4)),"flags")
        if event in (2,4):
            require(index-last>=6,"probes too close")
            last=index
        history.append((cmd==6,reads,launch))
        if index<31:
            continue
        j=index-31
        i=at+j
        for h,limit in enumerate((2,10,4)):
            require(sum(e[h] for e in history[-32:])<=limit,"branch exceeded budget")
        require(0<=ledger[j][2]<2**20,"mask")
        state,d,high,hit,*_=physical(state,ticks[i],i,cmd,(code>>3)&511)
        require((flag>>4)==(high+2*hit),"bad physical outcome",at,i)
        costs.append(burden(state[1]))
    return fmean(costs)


def validate_branch(q,at,state,ticks,raw):
    mean=validate_path(q["ledger"],at,state,ticks,raw)
    require(close(mean,q["cost"]),"unverified fork loss")
    return mean


def distribution(width,ps):
    require(len(ps)==width and width in (1,2),"bad joint support")
    return {"".join(map(str,z)):prod(p if bit else 1-p for bit,p in zip(z,ps,strict=True))
            for z in product(range(2),repeat=width)}


def actions(ledger):
    return tuple(t[0]&7 for t in ledger)


def masks(ledger):
    return tuple(t[2] for t in ledger)


def estimands(base,ps,costs,chosen,actual):
    """Positive means a decrease in burden. Integrate the conditional assignment law."""
    n=len(ps)
    weights=distribution(n,ps)
    require(set(weights)==set(costs) and all(q>0 for q in weights.values()),"support missing")
    true=[]
    estimates=[]
    for j,p in enumerate(ps):
        others=[(z,r/(1-p)) for z,r in weights.items() if z[j]=="0"]
        direct=fsum(weight*(costs[z]-costs[z[:j]+"1"+z[j+1:]]) for z,weight in others)
        true.append(direct)
        estimates.append({z:(base-v)/(p if z[j]=="1" else p-1) for z,v in costs.items()})
    if n==2:
        true.append(costs["10"]+costs["01"]-costs["11"]-costs["00"])
        estimates.append({z:(base-v)/prod(p if bit=="1" else p-1
                         for p,bit in zip(ps,z,strict=True)) for z,v in costs.items()})
    rows=[]
    for j,(target,values) in enumerate(zip(true,estimates,strict=True)):
        projected=fsum(q*values[z] for z,q in weights.items())
        variance=fsum(q*(values[z]-target)**2 for z,q in weights.items())
        recorded=actual[1][j] if j<n else actual[2]
        require(close(target,projected) and close(recorded,values[chosen]),"credit mismatch")
        rows.append(dict(error=abs(projected-target),truth=target,one_draw=recorded,variance=variance))
    mean=fsum(costs[z]*q for z,q in weights.items())
    flat=fsum(costs[z]*q for z,q in distribution(n,[.30]*n).items())
    return dict(marginal=rows[:n],joint=rows[n:],expected=mean,flat=mean-flat,
                deny=mean-costs["0"*n],allow=mean-costs["1"*n],
                minimum=min(costs.values()),span=max(costs.values())-min(costs.values()))


def inspect(row,spec):
    k,c,stream=spec
    require((row["seed"],row["scene"],row["stream"])==spec,"row identity")
    factual=row["factual"]
    start,ticks,op,_=calendar(k,c,N)
    single("adaptive223",factual,start,ticks,op,WARM,stream)
    raw=list(SHORT.iter_unpack(decode(factual["actions"],N)))
    hidden=decode(factual["masks"],N)
    entries={w[0]:w for w in factual["windows"] if w[-1] is not None}
    # Reconstruct all factual pre-intervention states and the eight sampling strata.
    state=start
    states={}
    seen=set()
    expected={}
    for i,(cmd,_) in enumerate(raw):
        if i+1 in entries:
            states[i+1]=state
            width=len(entries[i+1][1])
            tags=[]
            for tag in ["first"]+(["pair"] if width==2 else []):
                key=(tag,(i-WARM)//152)
                if key not in seen:
                    seen.add(key)
                    tags.append(tag)
            if tags:
                expected[i+1]=tags
        state=physical(state,ticks[i],i,cmd&7,(cmd>>3)&511)[0]
    require(expected=={r["start"]:r["tags"] for r in row["forks"] if r["tags"]},"sampling altered")
    checks=set()
    opportunities=[]
    others=[]
    paths=0
    last=0
    for r in row["forks"]:
        t=r["start"]
        require(t>last,"duplicate or permuted fork")
        last=t
        at=t-1
        _,ids,groups,_,ps,z,settlement=entries[t]
        require(r["slots"]==ids,"different subjects")
        state=states[t]
        cost={}
        ledgers={}
        for code,v in r["branches"].items():
            cost[code]=validate_branch(v,at,state,ticks,raw)
            ledgers[code]=v["ledger"]
            paths+=1
        if r["tags"]:
            bits="".join(str(int(v)) for v in z)
            require(ledgers[bits]==[[*raw[j],int.from_bytes(hidden[3*j:3*j+3],"little")]
                                     for j in range(at,at+H)] and close(cost[bits],settlement[0]),
                    "different realized policy")
            item=estimands(burden(state[1]),ps,cost,bits,settlement)
            item.update(tags=r["tags"],seed=k,scene=c,start=t,
                      changes_action=len({actions(q) for q in ledgers.values()})>1,
                      changes_mask=len({masks(q) for q in ledgers.values()})>1)
            require(item["changes_mask"],"no first-stage shift")
            opportunities.append(item)
        else:
            require(set(cost)=={v["ref"] for v in r["tests"].values()} and cost,"orphan branch")
        for kind,q in r["tests"].items():
            key=(kind,(at-WARM)//608)
            ref=q["ref"]
            require(key not in checks and kind in ("copy","veto") and q["extra"] not in ids and
                    q["lead"] in ids and ref=="".join(str(int(j==q["lead"])) for j in ids),
                    "incorrect alternate branch")
            checks.add(key)
            paths+=1
            value=validate_branch(q["alt"],at,state,ticks,raw)
            left=ledgers[ref]
            right=q["alt"]["ledger"]
            require((left[0][2]==right[0][2])==(kind=="copy"),"incorrect alternate mask")
            others.append(dict(kind=kind,seed=k,scene=c,start=t,
                    changes_action=actions(left)!=actions(right),
                    changes_mask=masks(left)!=masks(right),delta=value-cost[ref]))
    for label in ("copy","veto"):
        require((row["eligible"].get(label,0)>0)==any(v["kind"]==label for v in others),
                "missing exception")
    require(sum(row["recheck_and_fork_routes"].get(u,0) for u in ("normal","direct","familiar"))
              ==N+H*paths,"route ledger length")
    return opportunities,others,paths,len(entries)


def accuracy(v):
    if not v:
        return dict(n=0)
    return dict(n=len(v),expected_rmse=sqrt(fmean(a["variance"] for a in v)),
            empirical_rmse=sqrt(fmean((a["one_draw"]-a["truth"])**2 for a in v)),
            max_expectation_error=max(a["error"] for a in v),
            mean_truth=fmean(a["truth"] for a in v),mean_estimate=fmean(a["one_draw"] for a in v),
            truth_rms=sqrt(fmean(a["truth"]**2 for a in v)),
            positive=sum(a["truth"]>1.e-12 for a in v),negative=sum(a["truth"]<-1.e-12 for a in v),
            unchanged=sum(abs(a["truth"])<=1.e-12 for a in v),
            nonzero_on_null=sum(abs(a["truth"])<=1.e-12 and abs(a["one_draw"])>1.e-12 for a in v))


def sample(rows):
    if not rows:
        return dict(n=0)
    return dict(n=len(rows),worlds=len({r["seed"] for r in rows}),
             paths=len({(r["seed"],r["scene"]) for r in rows}),
             masks_changed=sum(r["changes_mask"] for r in rows),
             actions_changed=sum(r["changes_action"] for r in rows),
             burden_changed=sum(r["span"]>1e-12 for r in rows),
             mean_burden=fmean(r["expected"] for r in rows),
             mean_perfect_information_gap=fmean(r["expected"]-r["minimum"] for r in rows),
             marginal=accuracy([a for r in rows for a in r["marginal"]]),
             interaction=accuracy([a for r in rows for a in r["joint"]]))


def exceptions(items):
    return dict(n=len(items),worlds=len({r["seed"] for r in items}),
          masks_changed=sum(r["changes_mask"] for r in items),
          actions_changed=sum(r["changes_action"] for r in items),
          helped=sum(r["delta"]<-1e-12 for r in items),hurt=sum(r["delta"]>1e-12 for r in items),
          mean_delta=fmean(r["delta"] for r in items) if items else None,
          examples=[r for r in items if abs(r["delta"])>1.e-12][:3])


def calculate(path):
    key=f.check()
    main=[]
    probes=[]
    census=Counter()
    starts=paths=0
    for spec,row in zip_longest(f.specs(),load_rows(path)):
        require(spec and row and row["lock"]==key,"missing or mismatched fork")
        measured,other,n,count=inspect(row,spec)
        main.extend(measured)
        probes.extend(other)
        paths+=n
        starts+=count
        census.update(row["eligible"])
    primary=[r for r in main if "first" in r["tags"]]
    pair=[r for r in main if "pair" in r["tags"]]
    byscene={(k,c):[v for v in primary if (v["seed"],v["scene"])==(k,c)] for k,c,_ in f.specs()}
    effects={}
    for m in BASES:
        values=[]
        for seed in range(f.FIRST,f.FIRST+f.N):
            values.append(fmean(fmean(q[m] for q in byscene[seed,c]) if byscene[seed,c]
                                else 0. for c in f.CASES))
        effects[m]=paired(values,resamples(f.N,32349017),3,strict=True)
    return dict(lock=key,archive=digest(path),checker=digest(HERE/"fork_check223.py"),
            worlds=f.N,trajectories=len(byscene),factual_steps=len(byscene)*N,completed=starts,
            forks=paths,branch_steps=H*paths,unique_probed_starts=len(main),
            census=dict(census),first=sample(primary),pairs=sample(pair),vs=effects,
            extra={k:exceptions([q for q in probes if q["kind"]==k]) for k in ("copy","veto")})


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--data",type=Path,default=f.DATA)
    p.add_argument("--save",type=Path)
    p.add_argument("--test",action="store_true")
    args=p.parse_args()
    if args.test:
        for i in range(2):
            row,=load_rows(HERE/".runtime"/"fork223"/f"dev{i}.gz")
            a,v,n,t=inspect(row,(32300041+i,f.CASES[i],1240+i))
            print(len(a),len(v),n,t,jsonline(sample(a)))
    else:
        result=calculate(args.data)
        if args.save:
            save_json(args.save,result)
        else:
            require(result==json.loads(REPORT.read_bytes()),"fork report mismatched")
        print(jsonline(result))
