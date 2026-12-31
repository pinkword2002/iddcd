"""Rebuild the physical history, per-window forecasts, draws and two credits.

The subject is never called by accounting(). This uses the frozen integer
simulator in check218, its separate calendar reconstruction, and the checks in
check223. Full-policy replay is a separate, slower option. Rebuild of nomination
decisions, as opposed to checking the saved probabilities, is separate too.
"""
from argparse import ArgumentParser
from collections import Counter,deque
from concurrent.futures import ProcessPoolExecutor
from itertools import batched
from math import exp,fsum,isclose,prod
from pathlib import Path
from random import Random
from unittest.mock import patch
import json

import bench224 as study
import check223 as old
import duration223
from calibrate221 import calendar
from check218 import require
from data219 import HERE,digest,load_rows,save_json,jsonline

OUT = HERE/"physics224.json"


def same(a,b):
    if isinstance(a,(tuple,list)):
        return isinstance(b,(tuple,list)) and len(a)==len(b) and all(
            same(x,y) for x,y in zip(a,b,strict=True))
    if a is None or type(a) is bool:
        return a is b
    if type(a) in (int,float) and type(b) in (int,float):
        return isclose(a,b,rel_tol=0.,abs_tol=5.e-11)
    return a==b


def expected(loss,h,ps,members,baseline):
    """Integrate the unpooled IPW scores over all feasible assignments."""
    p = {}
    values = {}
    for k in members:
        prob = [(v if k&(1<<i) else 1.-v) for i,v in enumerate(ps)]
        odds = [((int(bool(k&(1<<i)))-v)/(v*(1.-v))) for i,v in enumerate(ps)]
        p[k]=prod(prob)
        values[k]=odds+[prod(odds)]
    total=fsum(p.values())
    average=fsum(loss)/h
    def weighted(i):
        return fsum(p[k]*values[k][i] for k in members)/total*(baseline-average)
    return (average,[weighted(i) for i in range(len(ps))],weighted(-1) if len(ps)==2 else None)


def pressure(d):
    peak,other,*_=sorted(d,reverse=True)
    return (sum(v<=peak for v in (.38,.55,.70)),other>=.4)


def predictions(cost,gaps,starts):
    """Rebuild two pre-draw forecasts from completed intervals only."""
    estimates = {}
    if not starts:
        return estimates
    target=set(x-1 for x in starts)
    for h in (12,48):
        keys={}
        for i in range(max(target)+1):
            if i>=h and not i%4:
                a=pressure(gaps[i-h])
                prior=keys.get(a,(0.,0.))
                keys[a]=(.975*prior[0]+1.,.975*prior[1]+fsum(cost[i-h+1:i+1])/h)
            if i in target:
                n,v=keys.get(pressure(gaps[i]),(0.,0.))
                estimates[i+1,h]=(v+4*cost[i])/(4+n)
    return estimates


def evidence(m,ps,cls,diff,unclear,bits,tags,short,long,series,b,l):
    recorded=sum(1<<j for j,z in enumerate(bits) if z)
    require(len(ps) in (1,2) and cls==sorted(set(cls)) and recorded in cls
            and all(type(v) is int and 0<=v<1<<len(ps) for v in cls),"invalid draw class")
    distinct={j for j in range(1<<len(ps)) if diff & (1<<j)}
    undecided={j for j in range(1<<len(ps)) if unclear & (1<<j)}
    require(type(diff) is int and type(unclear) is int and not diff&unclear and
            sum(1<<j for j in cls)+diff+unclear==(1<<(1<<len(ps)))-1 and
            not (distinct|undecided)&set(cls),"invalid exclusions")
    changed=[]
    for i in range(len(ps)):
        opposite={j^(1<<i) for j in cls}
        changed.append(1 if opposite<=distinct else 0 if opposite<=set(cls) else None)
    require(changed==tags,"reclassified action witness")
    group = [recorded] if m=="raw224" else cls
    require(same(expected(series[:12],12,ps,group,b),short),"bad immediate estimate")
    if long:
        require(same(expected(series,48,ps,group,l),long),"bad delayed estimate")
    return group


def accounting(m,row,stream,cut,gaps):
    n=len(gaps)-1
    windows=row["windows"]
    value=row["value224"]
    require(len(value)==len(windows),"missing estimates")
    summary=row["summary"]
    rand=Random("IDDCD223/rights/"+str(stream))
    slate=Random("IDDCD224/slate/"+str(stream))
    last=cut+1
    stats=Counter()
    cost=[old.burden(x) for x in gaps]
    baselines=predictions(cost,gaps,[entry[0] for entry in windows])
    cell={False:(0.,0.),True:(0.,0.)}
    waiting=deque()
    forecast=[0,0.,0.,0,0.,0.]
    for w,v in zip(windows,value,strict=True):
        k,ids,keys,masks,ps,z,done=w
        origin,near,far,menu,risk,birth,matched,late=v
        require(last<=k<=n and 1<=len(ids)<=2 and len(set(ids))==len(ids) and
                all(type(i) is int and i>0 for i in ids) and
                len(ids)==len(keys)==len(masks)==len(ps)==len(z)==len(birth)==len(risk),
                "window dimensions or overlap")
        require(max(gaps[k-1])<.75 and same(origin,cost[k-1])
                and same((near,far),(baselines[k,12],baselines[k,48])),
                "forecast or frame mismatch",k)
        high=max(gaps[k-1])>=.55
        last=k+12
        while waiting and waiting[0][0]<k:
            _,h,r=waiting.popleft()
            size,total=cell[h]
            cell[h]=.93*size+1.,.93*total+r
        if menu:
            key,pi,u,guard,lead,extra,changed=menu
            size,total=cell[high]
            slope=35*total/(size+12.)
            adapt=.2+.6/(1.+exp(-min(12.,max(-12.,slope))))
            target=.5 if m in ("fixed224","fixedprob224","short224","predict224") else adapt
            require(key==["guard",high] and m!="noveto224" and .2<=pi<=.8 and
                    same(pi,target) and slate.random()==u and (u<pi) is guard and
                    lead!=extra and 0<changed<1<<20,"bad shortlist",m,k,menu)
            stats["veto_considered"]+=1
            stats["veto_chosen"]+=guard
            stats["meta_changed"]+=guard!=(u<.5)
            if guard:
                require(ids==[lead,extra] and not masks[1] and not changed & ~masks[0],
                        "bad reserve")
            if late:
                stats["meta_updates"]+=1
                r=(far-late[0])*((int(guard)-pi)/(pi*(1-pi)))
                waiting.append((k+47,high,r))
        else:
            guard=False
        for j,(p,bit,key,seen,info,flag) in enumerate(zip(
                ps,z,keys,masks,birth,risk,strict=True)):
            require(key[0]=="role" and key[3] is high and key[1:3]==info[:2] and
                    key[2] in (0,1) and 0<=seen<1<<20 and
                    (seen>0 or guard and j==1),"candidate metadata")
            require((m in ("unsafe","norisk224") or flag is None) and
                    flag in ("prediction","return",None),"ignored pre-draw risk")
            require(.15<=p<=.80 and type(bit) is bool and bit is (rand.random()<p)
                    and (m!="fixedprob224" or p==.4),"wrong draw")
        stats["starts"]+=1
        stats["risk_windows"]+=any(risk)
        stats["pairs"]+=len(ids)==2
        stats["slot_trials"]+=len(ids)
        stats["slot_allow"]+=sum(z)
        stats["rejected"]+=len(ids)-sum(z)
        stats["no_decision"]+=not any(z)
        require((done is not None)==(matched is not None)==(k+11<=n)
                and (late is not None)==(k+47<=n),"censored end changed")
        if not done:
            stats["waiting"]+=n-k+1
            continue
        cls,div,unclear,tags=matched
        group=evidence(m,ps,cls,div,unclear,z,tags,done,late,cost[k:k+48],near,far)
        stats["complete"]+=1
        stats["paired_complete"]+=len(ids)==2
        stats["delayed"]+=late is not None
        stats["pending48"]+=late is None
        stats["class_reduced"]+=len(group)>1
        stats["class_all"]+=len(group)==1<<len(ids)
        stats["credited"]+=len(ids)
        stats["verified_diff"]+=tags.count(1)
        stats["certified_same"]+=tags.count(0)
        stats["unknown"]+=tags.count(None)
        if guard:
            stats["rescued"]+=tags[1]==1
            stats["unseen_pair"]+=tags[1] is None
        for j,(pred,target) in enumerate(((near,done),(far,late))):
            if target is not None:
                forecast[3*j]+=1
                forecast[3*j+1]+=(pred-target[0])**2
                forecast[3*j+2]+=(origin-target[0])**2
    fields=("starts","risk_windows","pairs","slot_trials","slot_allow","rejected",
            "no_decision","waiting","complete","paired_complete","delayed","pending48",
            "class_reduced","class_all","credited","verified_diff","certified_same","unknown",
            "veto_chosen","meta_changed","meta_updates","rescued","unseen_pair","veto_considered")
    require(all(stats[f]==summary[f] for f in fields) and same(forecast,summary["control_metrics"]),
            "summary mismatch",m,{f:(stats[f],summary[f]) for f in fields if stats[f]!=summary[f]})
    require(summary["added"]-summary["removals"]==summary["units"]<=20 and
            summary["units"]==row["network"]["present"] and
            0<=summary["cells"]<=row["peak_cells"]<=32 and
            all(0<=x<=lim for x,lim in zip(row["peak224"],(3,40,90,2),strict=True)) and
            len(bytes.fromhex(row["rights"]))==32 and not summary["canceled"] and
            not summary["late_canceled"],"graph size or cancellation")
    return Counter({"224_"+k:v for k,v in stats.items()})


def inspect(spec,r,rerun=False):
    group,seed,c,stream,n,arms=spec
    study.check(spec,r)
    tick_source=duration223.calendar if group=="duration" else calendar
    initial,ticks,opens,clock=tick_source(seed,c,n)
    require(clock==r["calendar"] and n==len(ticks),"changed calendar")
    counts=Counter(rows=1)
    for m in arms:
        row=r["arms"][m]
        cut=0 if group=="transfer" else study.CUTOFF
        if m in study.MODES+study.TRANSFER:
            require("value224" in row,"missing dual schedule")
            def rebuild(arm,s,source,t,d):
                return accounting(m,s,source,t,d)
            with patch.object(old,"accounting",rebuild):
                counts.update(old.single("filtered" if not cut else "adaptive223",
                                         row,initial,ticks,opens,cut,stream))
        else:
            counts.update(old.single(m,row,initial,ticks,opens,cut,stream))
    if rerun:
        trial=study.simulate(spec,r["packets"])
        require(jsonline(dict(trial,lock=r["lock"]))==jsonline(r),"full policy mismatch",spec)
        counts.update(dict(policy_rows=1,policy_steps=n*len(arms),policy_trials=len(arms)))
    return counts


def execute(job):
    spec,row,replay=job
    return inspect(spec,row,replay)


def dev():
    metrics=Counter()
    for name in ("relation","transfer"):
        r,=load_rows(study.FOLDER/("dev-"+name+".gz"))
        spec=tuple(r[f] for f in ("group","seed","case","stream","steps"))+(tuple(r["arms"]),)
        metrics.update(inspect(spec,r))
    print(jsonline(metrics))


def first(spec):
    return spec[1]==study.STUDY[spec[0]][0]


def audit(path,workers,full=False):
    results=Counter()
    jobs=((s,row,full or first(s)) for s,row in study.valid(path))
    with ProcessPoolExecutor(workers) as pool:
        for batch in batched(jobs,24):
            for row in pool.map(execute,batch):
                results.update(row)
            print(results["rows"],results["physical_steps"],flush=True)
    require(results["physical_steps"]==21529600 and results["trajectories"]==8648 and
            results["rows"]==696,"wrong main workload")
    return dict(archive=digest(path),id=study.verify_lock(),results=dict(results))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--dev",action="store_true")
    p.add_argument("--all",action="store_true",help="also recompute every full policy")
    p.add_argument("--write",action="store_true")
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--data",type=Path,default=study.DATA)
    p.add_argument("--out",type=Path,default=OUT)
    args=p.parse_args()
    if args.dev:
        dev()
    else:
        record=audit(args.data,args.workers,args.all)
        if args.write:
            require(not args.out.exists(),"choose a fresh file")
            save_json(args.out,record)
        else:
            require(record==json.loads(args.out.read_bytes()),"independent replay mismatch")
        print(jsonline(record))
