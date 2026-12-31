"""Timing vs evidence vs realized benefit. Only this evaluator can fork the world."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean

from bench216 import pct
from bench218 import check_timing, save, static_checks, check_cost, boot_indices, interval, check, HERE
from benefit217 import HORIZON, FAMILIES
from foresight218 import WINDOW
from mind218 import Individual218
from prev212 import SITES212
from scenes217 import World217, SCENES
from state215 import encode_state

SEEDS=tuple(range(2182000,2182032))
STEPS=1024
NONE=HORIZON+1
INDEX={s:i for i,s in enumerate(SITES212)}


def jobs(seeds=SEEDS):
    rng=Random(2189513)
    return [(k,s,rng.getrandbits(64)) for k in seeds for s in SCENES]


def close(a,b):
    return isclose(a,b,abs_tol=2.e-13,rel_tol=0.)


def observe(a,w,force=None):
    old=a.provisional
    o,d,rates=w.public,w.gaps,w.rates
    reads=a.queries215
    verified=a.checked217
    cmd=a.decide(o,d,force217=force)
    static_checks(a,a.last,cmd,o,old)
    tokens=a.last["tokens"]
    trial=a.last["kind"]=="trial"
    offer=a._view["offer"]
    timing=a._choice218
    start=a._commit217["start"] if a._commit217 else 0
    r=w.step(cmd,tokens)
    cost,severe=check_cost(o,d,rates,cmd,tokens,r)
    a.receive(r)
    closed=trial or any(r.intake)
    check(closed==bool(a._judgment217),"closure mismatch")
    return dict(receipt=r,loss=cost,high=severe,cmd=cmd,site=INDEX[r.site],
                closed=closed,hit=any(r.intake),tokens=tokens,reads=a.queries215-reads,
                verified=start if a.checked217>verified else 0,trial=offer,timing=timing,
                offer=offer["kind"] if offer else None)


def bits(path,key):
    return "".join(str(int(x[key])) for x in path)


def trace(path):
    return dict(actions=bits(path,"cmd"),losses=[x["loss"] for x in path],
                high=bits(path,"high"),sites=[x["site"] for x in path],
                hit=bits(path,"hit"),closed=bits(path,"closed"),reads=bits(path,"reads"),
                tokens=[x["tokens"] for x in path],
                checks="".join("0" if x["offer"]!="cross" else
                               ("2" if x["trial"]["chosen"] else "1") for x in path))


def delay(row,hit=False):
    where=row["sites"]
    return next((i+1 for i,(site,bit) in enumerate(zip(where,row["hit" if hit else "closed"],
                    strict=True)) if bit=="1" and site!=where[0]),NONE)


def branch(a,w,n,launch,truth):
    x,y=deepcopy((a,w),{id(a.port.bank):a.port.bank})
    path=[observe(x,y,launch if j==0 else None) for j in range(HORIZON)]
    original=truth[0]
    assigned=original["trial"]
    # Pre-coin inputs, including predictive distributions, have to match.
    check(path[0]["trial"]==dict(assigned,chosen=launch),"a force changed the invitation",n)
    if assigned["kind"]=="cross":
        check(path[0]["timing"]==dict(original["timing"],chosen=launch) and
              all(e["offer"]!="cross" for e in path[1:WINDOW]),"displaced natural feedback")
    if assigned["chosen"]==launch:
        check(path==truth,"factual results not reproduced",n)
    end=x.benefit.last
    check(end and end["start"]==n and end["stop"]==n+HORIZON-1 and
          end["chosen"]==launch,"unsettled fork")
    record=trace(path)
    record.update(gap=fmean(record["losses"]),arrival=delay(record),
                  successful=delay(record,True),verified=any(z["verified"]==n for z in path),
                  gamma=end["gamma"])
    return record


def fork(a,w,n,path):
    before=encode_state((a,w))
    yes=branch(a,w,n,True,path)
    no=branch(a,w,n,False,path)
    check(before==encode_state((a,w)),"offline fork modified the subject")
    return dict(start=n,launch=yes,skip=no,delta=no["gap"]-yes["gap"])


def run(job,steps=STEPS):
    seed,scene,stream=job
    def fresh():
        return Individual218(714,stream=stream),World217(seed,scene)
    a,w=fresh()
    events=[]
    trials={}
    for n in range(1,steps+1):
        x=observe(a,w)
        events.append(x)
        if x["trial"]:
            z=x["timing"]
            if z:
                z=dict(z)
                for key in ("origin","target","ordinary"):
                    z[key]=INDEX[z[key]] if z[key] is not None else None
            trials[n]=dict(**x["trial"],timing=z)
        if a.benefit.last:
            v=a.benefit.last
            trials[v["start"]].update(reward=v["reward"],gamma=v["gamma"])
    end=encode_state((a,w))
    a,w=fresh()
    pairs=[]
    for n,event in enumerate(events,1):
        if n in trials and n+HORIZON-1<=steps:
            pairs.append(fork(a,w,n,events[n-1:n-1+HORIZON]))
        check(observe(a,w)==event,"replay moved after a fork",n)
    check(encode_state((a,w))==end,"changed state at horizon")
    result=dict(seed=seed,scene=scene,stream=stream,history=trace(events),
                actions_sha256=sha256(bytes(x["cmd"] for x in events)).hexdigest(),
                trials=list(trials.values()),pairs=pairs)
    validate(result,steps)
    return result


def check_trace(h,n):
    check(set(h)>=set(("actions","closed","hit","high","reads","checks","sites","tokens","losses"))
          and all(len(h[k])==n for k in ("actions","closed","hit","high","reads",
                                       "checks","sites","tokens","losses")),"partial trajectory")
    check(set(h["actions"])<=set("0123456") and set(h["checks"])<=set("012") and
          all(set(h[k])<=set("01") for k in ("closed","hit","high","reads")) and
          all(0<=x<=1 for x in h["losses"]) and all(0<=x<20 for x in h["sites"]),
          "bad observations")
    check(all((x=="0" or y=="1") and (y=="0" or a in "45")
              for x,y,a in zip(h["hit"],h["closed"],h["actions"],strict=True)),"unearned result")


def validate(row,steps):
    facts=row["history"]
    check_trace(facts,steps)
    check(sha256(bytes(map(int,facts["actions"]))).hexdigest()==row["actions_sha256"],
          "history digest")
    rng=Random("IDDCD217/benefit/"+str(row["stream"]))
    seen={}
    last=-WINDOW
    for t in row["trials"]:
        i=t["start"]
        check(max(seen,default=0)<i<=steps and t["kind"] in FAMILIES,"out-of-order offer")
        seen[i]=t
        p=t["p"]
        chosen=t["chosen"]
        check(.10<=p<=.90 and chosen==(rng.random()<p),"assignment probability")
        if i>1:
            check(t["initial"]==facts["losses"][i-2],"predecision amount")
        z=t["timing"]
        if t["kind"]=="cross":
            check_timing(z,t,i,last,"adaptive218")
            check(z["origin"]==facts["sites"][i-1] and i>1 and
                  facts["hit"][i-2]=="0" and facts["closed"][i-2]=="1","not after double miss")
            last=i
        else:
            check(z is None and facts["reads"][i-1]==str(int(chosen)),"wrong memory request")
        if i+HORIZON-1>steps:
            check("reward" not in t and "gamma" not in t,"censored credit")
            continue
        r=t["initial"]-sum(facts["losses"][i-1:i-1+HORIZON])/HORIZON
        v=(int(chosen)-p)*(r-(1.-p)*t["m1"]-p*t["m0"])/(p*(1.-p))
        check(close(r,t["reward"]) and close(v,t["gamma"]),"online effect reconstruction")
    check([q["start"] for q in row["pairs"]]==[s for s in seen if s+HORIZON-1<=steps],
          "not all eligible histories were forked")
    for i in range(1,steps+1):
        v=seen.get(i)
        tag="0" if not v or v["kind"]!="cross" else ("2" if v["chosen"] else "1")
        check(facts["checks"][i-1]==tag and
              (facts["reads"][i-1]=="1")==bool(v and v["kind"]=="recall" and v["chosen"]),
              "uninvited request")
        j=max(0,i-32)
        check(facts["actions"][j:i].count("6")<=2 and facts["reads"][j:i].count("1")<=10
              and facts["checks"][j:i].count("2")<=4,"budget exceeded")
    for q in row["pairs"]:
        n=q["start"]
        t=seen[n]
        yes,no=q["launch"],q["skip"]
        real=yes if t["chosen"] else no
        check(all(real[k]==x[n-1:n-1+HORIZON] for k,x in facts.items()),"wrong factual path")
        for a,v in ((True,yes),(False,no)):
            check_trace(v,HORIZON)
            check(v["gap"]==fmean(v["losses"]) and v["arrival"]==delay(v) and
                  v["successful"]==delay(v,True)>=v["arrival"] and
                  v["sites"][0]==facts["sites"][n-1],"branch labels")
            if t["kind"]=="cross":
                check(v["checks"][:WINDOW]==("2" if a else "1")+"0"*(WINDOW-1)
                      and (not a or v["actions"][0] in "123") and v["reads"][0]=="0",
                      "cross interference")
            else:
                check(v["reads"][0]==str(int(a)) and v["checks"][0]=="0","recall mismatch")
            if v["verified"]:
                check(a and t["kind"]=="cross" and v["arrival"]<=7,"unearned confirmation")
            m=t["m1"] if a else t["m0"]
            r=t["initial"]-sum(v["losses"])/HORIZON
            inferred=t["m1"]-t["m0"]+(r-m)/(t["p"] if a else t["p"]-1.)
            check(close(v["gamma"],inferred),"fork residual")
        check(q["delta"]==no["gap"]-yes["gap"] and close(t["gamma"],real["gamma"]) and
              close(t["p"]*yes["gamma"]+(1.-t["p"])*no["gamma"],q["delta"]),
              "conditional two-arm identity")


def paired(row,k):
    by_start={x["start"]:x for x in row["trials"] if x["kind"]==k}
    return [(by_start[p["start"]],p) for p in row["pairs"] if p["start"] in by_start]


def metrics(row,k):
    batch=paired(row,k)
    rate=fmean(x["p"] for x,_ in batch) if batch else 0.
    out=dict(gamma=fsum(x["gamma"] for x,_ in batch),
             delta=fsum(v["delta"] for _,v in batch),
             timing=fsum((x["p"]-rate)*v["delta"] for x,v in batch))
    if k=="cross":
        out["learning"]=fsum((x["p"]-x["timing"]["p0"])*v["delta"] for x,v in batch)
    return {key:value*1000./len(row["history"]["losses"]) for key,value in out.items()}


def side(batch,which):
    arm=[v[which] for x,v in batch]
    return dict(gap=fmean(v["gap"] for v in arm),
                severe=fmean(v["high"].count("1")/HORIZON for v in arm),
                early=fmean(fmean(v["losses"][:4]) for v in arm),
                late=fmean(fmean(v["losses"][4:]) for v in arm),
                moves=fmean(sum(u in "123" for u in v["actions"]) for v in arm),
                hits=fmean(v["hit"].count("1") for v in arm),
                tokens=fmean(sum(v["tokens"]) for v in arm),
                reads=fmean(v["reads"].count("1") for v in arm),
                paid=fmean(v["actions"].count("6") for v in arm),
                lag6=fmean(min(WINDOW+1,v["arrival"]) for v in arm),
                lag12=fmean(v["arrival"] for v in arm),
                by6=sum(v["arrival"]<=WINDOW for v in arm),
                provided_by6=sum(v["successful"]<=WINDOW for v in arm),
                by12=sum(v["arrival"]<=HORIZON for v in arm),
                provided_by12=sum(v["successful"]<=HORIZON for v in arm))


def contrast(batch):
    if not batch:
        return dict(pairs=0)
    faster=[p for _,p in batch if min(p["launch"]["arrival"],7)<min(p["skip"]["arrival"],7)]
    win=[v["delta"] for _,v in batch]
    yes=side(batch,"launch")
    no=side(batch,"skip")
    early=no["early"]-yes["early"]
    late=no["late"]-yes["late"]
    gross=fmean(max(0.,x) for x in win)
    harm=fmean(max(0.,-x) for x in win)
    check(close((early+2*late)/3.,fmean(win)) and close(gross-harm,fmean(win)),"loss breakout")
    out=dict(pairs=len(batch),actual=sum(x["chosen"] for x,_ in batch),
             moved=sum(y["launch"]["actions"][0]!=y["skip"]["actions"][0] for _,y in batch),
             diverged=sum(y["launch"]["actions"]!=y["skip"]["actions"] for _,y in batch),
             positive=sum(x>0 for x in win),negative=sum(x<0 for x in win),
             neutral=sum(x==0 for x in win),benefit=gross,loss=harm,delta=fmean(win),
             earlier=len(faster),earlier_loss=sum(p["delta"]<0 for p in faster),
             earlier_gain=sum(p["delta"]>0 for p in faster),
             early_delta=early,late_delta=late,launch=yes,skip=no)
    if batch[0][0]["kind"]=="cross":
        out.update(verified=sum(v["launch"]["verified"] for _,v in batch),
                   same_target=sum(x["timing"]["ordinary"]==x["timing"]["target"] for x,_ in batch),
                   ontime_launch=sum(v["launch"]["arrival"]<=x["timing"]["deadline"] for x,v in batch),
                   ontime_skip=sum(v["skip"]["arrival"]<=x["timing"]["deadline"] for x,v in batch),
                   ontime_success_launch=sum(v["launch"]["successful"]<=x["timing"]["deadline"]
                                             for x,v in batch),
                   ontime_success_skip=sum(v["skip"]["successful"]<=x["timing"]["deadline"]
                                             for x,v in batch),
                   prior_price=fmean(x["timing"]["opportunity"] for x,_ in batch),
                   mean_probability=fmean(x["p"] for x,_ in batch),
                   mean_abs_update=fmean(abs(x["p"]-x["timing"]["p0"]) for x,_ in batch))
    return out


def score(batch,at=None):
    if not batch:
        return dict(n=0)
    cells=[]
    for x,v in batch:
        z=x["timing"]
        h=at or z["deadline"]
        y=int(v["skip"]["arrival"]<=h)
        yes=int(v["launch"]["arrival"]<=h)
        cells.append((z["cdf"][h-1],z["pool"][h-1],z["road"][h-1],y,z["check_cdf"][h-1],yes))
    return dict(n=len(cells),prediction=fmean(c[0] for c in cells),observed=fmean(c[3] for c in cells),
                launch_prediction=fmean(c[4] for c in cells),launch_observed=fmean(c[5] for c in cells),
                model=fmean((c[0]-c[3])**2 for c in cells),pool=fmean((c[1]-c[3])**2 for c in cells),
                road=fmean((c[2]-c[3])**2 for c in cells),
                launch_brier=fmean((c[4]-c[5])**2 for c in cells))


def paired_scores(by_seed,draws):
    """Ratio of sums: resample whole seeds including worlds with no invitations."""
    output={}
    n=[q["n"] for q in by_seed]
    check(min(n)>0,"a seed has no opportunities in all five scenes")
    for key in ("pool","road"):
        d=[x["n"]*(x[key]-x["model"]) for x in by_seed]
        estimates=sorted(fsum(d[j] for j in sample)/sum(n[j] for j in sample) for sample in draws)
        ci=[pct(estimates,.025/2),pct(estimates,1.-.025/2)]
        output[key]=dict(mean=fsum(d)/sum(n),interval=ci,passed=ci[0]>0)
    return output


def forecasts(pairs,draws):
    all_pairs=[p for batch in pairs.values() for p in batch]
    by_seed=[score([p for s in SCENES for p in pairs[k,s]]) for k in SEEDS]
    calibrated=[score([p for p in all_pairs if min(4,int(p[0]["timing"]["due"]*5))==j])
                for j in range(5)]
    return dict(deadline=score(all_pairs),fixed_horizons=[score(all_pairs,i) for i in range(1,7)],
                deadlines=[score([p for p in all_pairs if p[0]["timing"]["deadline"]==i])
                           for i in range(2,7)],reliability_fifths=calibrated,
                tests=paired_scores(by_seed,draws))


def summarize(rows):
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"sample")
    for r in rows:
        validate(r,STEPS)
    draws=boot_indices(len(SEEDS),2189993)
    out={}
    for kind in FAMILIES:
        groups={(r["seed"],r["scene"]):paired(r,kind) for r in rows}
        agg={(r["seed"],r["scene"]):metrics(r,kind) for r in rows}
        table={s:contrast([p for (_,scene),g in groups.items() if s=="all" or s==scene
                           for p in g]) for s in ("all",*SCENES)}
        tests={}
        for field in next(iter(agg.values())):
            vals=[fmean(agg[k,s][field] for s in SCENES) for k in SEEDS]
            bounds=interval(vals,draws,7)
            tests[field]=dict(mean=fmean(vals),interval=bounds,passed=bounds[0]>0,
                              positive=sum(v>0 for v in vals))
        censored=sum(x["kind"]==kind and "reward" not in x for r in rows for x in r["trials"])
        out[kind]=dict(table=table,tests=tests,censored=censored)
        if kind=="cross":
            forecasts_all=forecasts(groups,draws)
            all_pairs=[p for g in groups.values() for p in g]
            groups_extra={}
            for tag,rule in (("high_cost",lambda z:z["opportunity"]>.005),
                             ("time_gain",lambda z:z["due_gain"]>.10),
                             ("same_station",lambda z:z["target"]==z["ordinary"])):
                groups_extra[tag]={str(yes):contrast([p for p in all_pairs
                                              if rule(p[0]["timing"])==yes]) for yes in (True,False)}
            out[kind]["exploratory"]=groups_extra
    total=sum(len(r["pairs"]) for r in rows)
    return dict(seeds=len(SEEDS),worlds=len(rows),steps=STEPS,factual_steps=len(rows)*STEPS,
                pairs=total,branch_steps=2*HORIZON*total,forecasts=forecasts_all,results=out)


def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i,row in enumerate(pool.map(run,jobs()),1):
            rows.append(row)
            if i%5==0:
                print("matched",i,len(jobs()),flush=True)
    result=summarize(rows)
    save(args.out,"value218",rows,result)
    print(result["pairs"],"paired decisions")


if __name__=="__main__":
    main()
