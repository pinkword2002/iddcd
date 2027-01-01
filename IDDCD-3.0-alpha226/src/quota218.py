"""Matched one-slot intervention, separate from the published Alpha 218 policy.

A launches. C skips. B skips like C and only after the same first receipt
occupies a single rolling slot. No other charge, label or launch is imputed.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from math import fsum, exp, log
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

from audit217 import DEFINITIONS, require
from check218 import calendar, physical
from mind218 import Individual218
from scenes217 import World217, SCENES
from state215 import encode_state
from value218 import observe

HERE = Path(__file__).resolve().parent
PLAN = "5f0a2531abf06ecbf1bcd4132b94b0248af5609539b6bafb2ef33729c739131f"
SEEDS = tuple(range(2188700,2188732))
STEPS, WINDOW, LOCK, SLOTS = 1024, 32, 6, 4
STREAM, DRAW, REPS = 2188890, 2188891, 20000
TIMES = (12,32)
ARMS = ("A","B","C")
TESTS = tuple(f"{key}{h}" for h in TIMES for key in ("BC","BA","CA"))+("MSE12",)


def sources():
    for file,expected in {**DEFINITIONS,"quota_plan218.md":PLAN}.items():
        require(sha256((HERE/file).read_bytes()).hexdigest()==expected,"changed source",file)


def jobs(seeds=SEEDS):
    r=Random(STREAM)
    return [(k,s,r.getrandbits(64)) for k in seeds for s in SCENES]


def same(x,y):
    require(abs(x-y)<=2.e-13,"arithmetic mismatch",x,y)


def clone(a,w):
    return deepcopy((a,w),{id(a.port.bank):a.port.bank})


def step(a,w,force=None):
    """The controller receives only local input and its own receipt."""
    n=a.t+1
    before=tuple(t for t in a.benefit.cross_ticks if t>n-WINDOW)
    price=a.timing218.credit_price
    prior=a.timing218.until
    x=observe(a,w,force)
    z=x["timing"]
    offer=x["trial"]
    require(bool(z)==(x["offer"]=="cross") and
            x["reads"]==int(x["offer"]=="recall" and offer["chosen"]) and
            len(a.refs)<=4 and a.t==w.t==n,"permission",n)
    if z:
        k=len(before)
        require(k<SLOTS and prior<n and z["start"]==n and z["p"]==offer["p"] and
                a.timing218.until==n+LOCK-1 and z["chosen"]==offer["chosen"],"eligibility")
        same(z["reserve"],price*k/(SLOTS-k))
        if z["chosen"]:
            require(1<=x["cmd"]<=3,"no movement")
            before+=(n,)
    require(tuple(a.benefit.cross_ticks)==before and len(before)<=SLOTS,"rolling quota")
    # This evaluator-only field permits physical random-stream equality checks.
    x["exogenous"]=w.draw
    return x


def occupy(c,w,n):
    """B and C share the first receipt exactly. B only loses a temporary slot."""
    require(c.t==n and c.pending is None and c.timing218.until==n+LOCK-1 and
            c._choice218 and c._choice218["chosen"] is False and
            c._choice218["start"]==n,"a declined fresh cross-check is required")
    b,z=clone(c,w)
    q=b.benefit.cross_ticks
    require(len(q)<SLOTS and n not in q and q is not c.benefit.cross_ticks,
            "not enough room or shared quota")
    q.append(n)
    require(tuple(q)==tuple(c.benefit.cross_ticks)+(n,) and
            c.benefit.starts==b.benefit.starts and
            b.timing218.report()==c.timing218.report(),"virtual slot triggered a real call")
    return b,z


def trace(path):
    q=[]
    r=[]
    for i,x in enumerate(path):
        if x["offer"]=="cross":
            z=x["timing"]
            q.append([i,z["p"],z["chosen"],z["net"],z["reserve"]])
        elif x["offer"]=="recall":
            u=x["trial"]
            r.append([i,u["p"],u["chosen"]])
    return dict(actions="".join(str(x["cmd"]) for x in path),
                tokens=[x["tokens"] for x in path],cross=q,recall=r,
                D=[fmean(e["loss"] for e in path[:h]) for h in TIMES])


def fork(a,w,truth):
    """Run all three paths. No outcome ever crosses the copy boundary."""
    n=a.t+1
    invited=truth[0]
    require(len(truth)==WINDOW and invited["offer"]=="cross","incomplete invitation")
    states={name:clone(a,w) for name in ("A","C")}
    paths={}
    for name,launch in (("A",True),("C",False)):
        first=step(*states[name],launch)
        require(first["trial"]==dict(invited["trial"],chosen=launch) and
                first["timing"]==dict(invited["timing"],chosen=launch),
                "assignment altered the initial bid")
        paths[name]=[first]
    states["B"]=occupy(*states["C"],n)
    paths["B"]=[paths["C"][0]]
    require(states["A"][0].benefit.cross_ticks==states["B"][0].benefit.cross_ticks,
            "slot consumption is not matched")
    for name in ARMS:
        agent,world=states[name]
        events=paths[name]
        for i in range(1,WINDOW):
            event=step(agent,world)
            if i<LOCK:
                require(event["offer"]!="cross","early rechecking")
            events.append(event)
            if i==LOCK-1:
                arrival=agent.timing218.arrival
                first=next((j for j,x in enumerate(events,1) if x["closed"] and
                            x["site"]!=events[0]["site"]),None)
                require(achievement(arrival,n,name,first),"natural evidence mislabeled")
            if i==11:
                credit=agent.benefit.last
                require(credit and credit["start"]==n and credit["kind"]=="cross" and
                        credit["chosen"]==(name=="A"),"credit is not physical")
                same(credit["total"],fsum(x["loss"] for x in events))
        require((n in agent.benefit.cross_ticks)==(name!="C"),"premature slot expiry")
        if (name=="A" and invited["timing"]["chosen"]) or (name=="C" and not invited["timing"]["chosen"]):
            require(events==truth,"factual branch drift",n)
        require(all(x["exogenous"]==y["exogenous"] for x,y in zip(events,truth,strict=True)),
                "different world random clock")
    return dict(start=n,**{m:trace(paths[m]) for m in ARMS})


def achievement(arrival,n,name,first):
    return bool(arrival and arrival["start"]==n and arrival["chosen"]==(name=="A")
                and arrival["first"]==first)


def run(job,steps=STEPS):
    seed,scene,stream=job
    def start():
        return Individual218(714,stream=stream),World217(seed,scene)
    a,w=start()
    events=[step(a,w) for _ in range(steps)]
    end=encode_state((a,w))
    a,w=start()
    rows=[]
    for i,event in enumerate(events):
        if event["timing"] and i+WINDOW<=steps:
            rows.append(fork(a,w,events[i:i+WINDOW]))
        require(step(a,w)==event,"main history contaminated",i+1)
    require(encode_state((a,w))==end,"nonidentical main history")
    return dict(seed=seed,scene=scene,stream=stream,history=trace(events),
                final_sha256=sha256(end).hexdigest(),cases=rows)


def journal(path):
    raw=path["cross"]+path["recall"]
    by_tick={e[0]:e for e in raw}
    require(len(by_tick)==len(raw) and all(0<=i<len(path["actions"]) for i in by_tick),
            "overlapping calls")
    require(all(len(e)==5 for e in path["cross"]) and all(len(e)==3 for e in path["recall"]),
            "wrong call type")
    return by_tick


def shifted(path,index):
    """A factual slice, rebasing its invitation indices within the 32-step path."""
    result={key:path[key][index:index+WINDOW] for key in ("actions","tokens")}
    for kind in ("cross","recall"):
        result[kind]=[[i-index,*v] for i,*v in path[kind] if index<=i<index+WINDOW]
    return result


def reconstruct(path,clock,coins,start,initial,arm=None):
    """Check the experiment from only seeds, actions, tokens and logged offers.

    Independent world rules come from check218. Every quota, including B's
    virtual reservation, is reconstructed on the absolute physical clock.
    """
    state,j,account,last,paid,lookups,slots,failed=initial
    calls=journal(path)
    action=path["actions"]
    tokens=path["tokens"]
    before={}
    losses=[]
    require(len(tokens)==len(action)==(WINDOW if arm else len(clock)),"wrong duration")
    for i,c in enumerate(action):
        t=start+i
        n=int(c)
        slots=tuple(k for k in slots if k>t-WINDOW)
        paid=tuple(k for k in paid if k>t-WINDOW)
        lookups=tuple(k for k in lookups if k>t-WINDOW)
        offer=calls.get(i)
        if offer:
            _,p,chosen,*fields=offer
            require(.10<=p<=.90 and type(chosen) is bool,"invalid probability")
            if arm and i==0:
                require(chosen==(arm=="A") and fields,"wrong intervention")
            else:
                require(chosen==(coins[j]<p),"unreproducible allocation")
            if fields:
                require(t-last>=LOCK and len(slots)<SLOTS and failed,"cross ineligible")
                if not arm:
                    before[i]=(state,j,account,last,paid,lookups,slots,failed)
                net,reserve=fields
                same(reserve,account*len(slots)/(SLOTS-len(slots)))
                same(p,min(.9,max(.1,1/(1+exp(-log(.24/.76)-min(4.,max(-4.,60*net)))))))
                account=.92*account+.08*max(0.,net)
                last=t
                if chosen:
                    require(1<=n<=3,"no movement")
                    slots+=(t,)
            elif chosen:
                lookups+=(t,)
            j+=1
        if n==6:
            paid+=(t,)
        state,gap,_,hit,closed,_,_,_=physical(state,clock[t],t,n,tokens[i])
        failed=closed and not hit
        if arm=="B" and i==0:
            slots+=(t,)
        require(len(slots)<=SLOTS and len(paid)<=2 and len(lookups)<=10,"allowance changed")
        losses.append(gap)
    for k,h in enumerate(TIMES):
        same(fmean(losses[:h]),path["D"][k])
    return before


def validate(row,steps=STEPS):
    state,clock=calendar(row["seed"],row["scene"],steps)
    rng=Random("IDDCD217/benefit/"+str(row["stream"]))
    coins=[rng.random() for _ in range(steps)]
    h=row["history"]
    before=reconstruct(h,clock,coins,0,(state,0,0.,-LOCK,(),(),(),False))
    require([r["start"] for r in row["cases"]]==[i+1 for i in before if i+WINDOW<=steps],
            "selective exclusion or censoring")
    for record in row["cases"]:
        i=record["start"]-1
        base=before[i]
        first=next(v for v in h["cross"] if v[0]==i)
        target="A" if first[2] else "C"
        require(all(record[target][k]==v for k,v in shifted(h,i).items()),
                "branch disagrees with the factual path")
        for name in ARMS:
            x=record[name]
            require(x["cross"] and x["cross"][0]==[0,first[1],name=="A",*first[3:]],
                    "bad initial proposal")
            reconstruct(x,clock,coins,i,base,name)
        b,c=record["B"],record["C"]
        require(b["actions"][0]==c["actions"][0] and b["tokens"][0]==c["tokens"][0],
                "different skip behavior")
        for j in range(2):
            a,u,v=(record[name]["D"][j] for name in ARMS)
            same(v-a,(u-a)-(u-v))
    return len(before)-len(row["cases"])


def difference(case):
    a,b,c=(case[name] for name in ARMS)
    out={}
    for i,h in enumerate(TIMES):
        x,y,z=a["D"][i],b["D"][i],c["D"][i]
        out["BC"+str(h)]=y-z
        out["BA"+str(h)]=y-x
        out["CA"+str(h)]=z-x
        same(z-x,(y-x)-(y-z))
        for key,v in zip(ARMS,(x,y,z),strict=True):
            out[key+str(h)]=v
    reserve=b["cross"][0][4]
    realized=out["BC12"]
    base=realized**2
    model=(realized-reserve)**2
    out.update(reserve=reserve,realized=realized,zero_mse=base,price_mse=model,
               MSE12=base-model)
    return out


def future(batch):
    stats=Counter()
    for x in batch:
        b,c=x["B"],x["C"]
        qb,qc=({z[0]:z[1] for z in y["cross"][1:]} for y in (b,c))
        lb,lc=({z[0] for z in y["cross"][1:] if z[2]} for y in (b,c))
        stats.update(
            any_future=bool(qb or qc),offer_times=qb.keys()!=qc.keys(),
            probability=any(qb[i]!=qc[i] for i in qb.keys() & qc.keys()),
            common_offer=bool(qb.keys() & qc.keys()),
            launch_times=lb!=lc,actions=b["actions"][1:]!=c["actions"][1:],
            reads={q[0] for q in b["recall"] if q[2]}!={q[0] for q in c["recall"] if q[2]},
            B_offers=len(qb),C_offers=len(qc),
            B_launch=len(lb),C_launch=len(lc),
            reserve_nonzero=b["cross"][0][4]>0,
            cost_positive_12=b["D"][0]>c["D"][0],
            cost_negative_12=b["D"][0]<c["D"][0],
            cost_positive_32=b["D"][1]>c["D"][1],
            cost_negative_32=b["D"][1]<c["D"][1])
    return dict(n=len(batch),counts=dict(stats),
                rates={k:stats[k]/len(batch) for k in
                       ("offer_times","probability","launch_times","actions")} if batch else {})


def inference(by_seed,reps):
    rng=Random(DRAW)
    n=len(by_seed)
    mass=[len(g) for g in by_seed]
    require(min(mass)>0,"a whole seed has no complete invitations")
    draws=[[rng.randrange(n) for _ in range(n)] for _ in range(reps)]
    size=[sum(mass[j] for j in draw) for draw in draws]
    tests={}
    for key in TESTS:
        sums=[fsum(row[key] for row in group) for group in by_seed]
        rep=[fsum(sums[i] for i in ids)/m for ids,m in zip(draws,size,strict=True)]
        ci=quantiles(rep,n=40*len(TESTS),method="inclusive")
        tests[key]=dict(mean=fsum(sums)/sum(mass),ci=[ci[0],ci[-1]],
                        positive=ci[0]>0,negative=ci[-1]<0)
    return tests


def summarize(rows,seeds=SEEDS,steps=STEPS,reps=REPS):
    require([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(seeds),
            "sample, scene or random stream mismatch")
    censored=sum(validate(r,steps) for r in rows)
    groups={k:[] for k in seeds}
    batch=[]
    actual=0
    for r in rows:
        for x in r["cases"]:
            groups[r["seed"]].append(difference(x))
            batch.append(x)
        actual+=sum(x[2] and x[0]+WINDOW<=steps for x in r["history"]["cross"])
    blocks=list(groups.values())
    tests=inference(blocks,reps)
    flat=[x for block in blocks for x in block]
    means={k:fmean(t[k] for t in flat) for k in flat[0]}
    for key,v in tests.items():
        same(v["mean"],means[key])
    for h in TIMES:
        same(means[f"CA{h}"],means[f"BA{h}"]-means[f"BC{h}"])
    same(means["MSE12"],means["zero_mse"]-means["price_mse"])
    by_scene={s:sum(len(r["cases"]) for r in rows if r["scene"]==s) for s in SCENES}
    return dict(trials=len(batch),censored=censored,actual_launch=actual,by_scene=by_scene,
                main_steps=len(rows)*steps,verification_steps=len(rows)*steps,
                fork_steps=(3*WINDOW-1)*len(batch),means=means,tests=tests,
                future=future(batch))


def protocol():
    return dict(plan=PLAN,steps=STEPS,reps=REPS,stream=STREAM,draw_seed=DRAW,
                times=list(TIMES),slots=SLOTS,horizon=WINDOW)


def main():
    p=ArgumentParser()
    p.add_argument("--check",action="store_true",help="reconstruct physics and recompute the stored comparisons")
    p.add_argument("--jobs",type=int,default=1)
    p.add_argument("--out",type=Path,default=HERE)
    opts=p.parse_args()
    if opts.jobs<=0:
        p.error("positive worker count required")
    sources()
    file=opts.out/"quota218.json"
    if opts.check:
        data=json.loads(file.read_bytes())
        require(data["protocol"]==protocol() and summarize(data["rows"])==data["results"],
                "quota study discrepancy")
    else:
        rows=[]
        def append(records):
            for i,row in enumerate(records,1):
                rows.append(row)
                if i%5==0:
                    print("worlds",i,"triples",sum(len(x["cases"]) for x in rows),flush=True)
        if opts.jobs==1:
            append(map(run,jobs()))
        else:
            with ProcessPoolExecutor(max_workers=opts.jobs) as pool:
                append(pool.map(run,jobs()))
        data=dict(protocol=protocol(),rows=rows,results=summarize(rows))
        opts.out.mkdir(parents=True,exist_ok=True)
        file.write_text(json.dumps(data,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n")
    print(json.dumps(data["results"],allow_nan=False,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
