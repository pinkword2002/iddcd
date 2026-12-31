"""Matched policy trials for Alpha 218. No hidden calendar goes to a controller."""
from argparse import ArgumentParser
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean

from audit217 import Mute12
from bench217 import check, check_cost, static_checks, interval, boot_indices
from foresight218 import CONSTANT, WINDOW
from mind215 import Individual215
from mind217 import Individual217
from mind218 import Individual218, MODES
from rival218 import Rival218
from scenes217 import World217, SCENES

HERE=Path(__file__).resolve().parent
OWN="adaptive218"
EXTERNAL=("adaptive217","passive217","mute12","rival218","shadow")
INTERNAL=("passive218","no_forecast218","no_cost218","no_learning218","fixed218")
EXTRA=("mute218","rare218","eager218")
LONG=(OWN,)+EXTERNAL+INTERNAL
PRIMARY=LONG+EXTRA
SEEDS=tuple(range(2181000,2181048))
LONG_SEEDS=tuple(range(2183000,2183032))
FIELDS=("gap","severe","longest")
THRESHOLD=dict(gap=0.,severe=.01,longest=25.)
ROLL=32


def make(mode,stream):
    if mode in MODES:
        return Individual218(714,mode,stream=stream)
    if mode in ("adaptive217","passive217"):
        return Individual217(714,mode,stream=stream)
    if mode=="shadow":
        return Individual215(714,"shadow")
    return {"mute12":Mute12,"rival218":Rival218}[mode](714)


def jobs(long=False):
    rng=Random(2189512 if long else 2189511)
    return [(k,s,rng.getrandbits(64),long) for k in (LONG_SEEDS if long else SEEDS)
            for s in SCENES]


def check_timing(z,v,n,last,mode):
    check(n-last>=WINDOW and z["start"]==n and z["origin"]!=z["target"] and
          v["chosen"]==z["chosen"] and v["p"]==z["p"],"timing alignment",n)
    check(z["due"]==z["cdf"][z["deadline"]-1] and 2<=z["deadline"]<=WINDOW,
          "deadline")
    for tag in ("cdf","check_cdf","pool","road"):
        curve=z[tag]
        check(len(curve)==WINDOW and curve[0]==0. and curve[-1]<=1. and
              all(x<=y for x,y in zip(curve,curve[1:])),"invalid CDF",curve)
    check(isclose(z["prior"],(0. if mode=="no_forecast218" else z["gain"])-
                  (0. if mode=="no_cost218" else z["opportunity"]),abs_tol=1.e-14),"prior")
    if mode in CONSTANT:
        check(z["p"]==z["p0"]==CONSTANT[mode],"fixed assignment")
    if mode=="no_learning218":
        check(z["p"]==z["p0"] and z["net"]==z["prior"],"learning ablation")


def trajectory(seed,scene,mode,stream,steps,*,factory=None,observer=None):
    a=(make if factory is None else factory)(mode,stream)
    w=World217(seed,scene)
    mature=isinstance(a,Individual217)
    new=isinstance(a,Individual218)
    coins=Random("IDDCD217/benefit/"+str(stream))
    actions=bytearray()
    signals=bytearray()
    totals=Counter()
    debt=[0.]*5
    budgets=[deque(maxlen=ROLL) for _ in range(3)]
    peaks=[0]*3
    recent=deque(maxlen=12)
    trials={}
    events=[]
    phases={}
    periods=[]
    partial=Counter()
    run=peak=0
    last_cross=-WINDOW
    missed=None
    for n in range(1,steps+1):
        o,d,rates,old,phase=w.public,w.gaps,w.rates,a.provisional,w.regime
        before=a.queries215
        cmd=a.decide(o,d)
        z=a.last
        static_checks(a,z,cmd,o,old)
        actions.append(cmd)
        lookup=a.queries215-before
        v=a._view["offer"] if mature else None
        timing=a._choice218 if new else None
        started=int(mature and a._view["started"])
        if mode!="shadow":
            check(0<=lookup<=1 and len(a.refs)<=4,"episodic budget",mode)
        if mature:
            check(lookup==int(v is not None and v["kind"]=="recall" and v["chosen"]),
                  "unassigned lookup")
            check(started==int(v is not None and v["kind"]=="cross" and v["chosen"]),
                  "unassigned cross")
            if new:
                check((timing is not None)==(v is not None and v["kind"]=="cross"),
                      "missing timing")
            if v:
                check(.10<=v["p"]<=.90 and v["start"]==n and
                      v["chosen"]==(coins.random()<v["p"]),"allocation",n)
                trials[n]=v
                k=v["kind"]
                totals[k+"_offers"]+=1
                if k=="cross":
                    check(missed==o.site and (not started or cmd in (1,2,3)),"false launch")
                    if timing:
                        check_timing(timing,v,n,last_cross,mode)
                        check(timing["origin"]==o.site and timing["target"]==a._view["target"],
                              "location")
                        last_cross=n
                        events.append(n)
                        totals["ordinary_same"]+=int(timing["ordinary"]==timing["target"])
                        totals["pending_deadlines"]+=timing["deadline"]
                        totals["cost_prior"]+=timing["opportunity"]
                        totals["rate_shift"]+=abs(timing["p"]-timing["p0"])
        signals.append((0 if v is None else 1+int(v["kind"]=="cross")+2*int(v["chosen"])))
        counts=(int(cmd==6),lookup,started)
        for j,x in enumerate(counts):
            budgets[j].append(x)
            peaks[j]=max(peaks[j],sum(budgets[j]))
        check(peaks[0]<=2 and peaks[2]<=4 and (mode=="shadow" or peaks[1]<=10),
              "rolling budget",n,mode)
        r=w.step(cmd,z["tokens"])
        loss,high=check_cost(o,d,rates,cmd,z["tokens"],r)
        a.receive(r)
        if observer is not None:
            observer.collect(n,a,o,r,cmd,z,signal=signals[-1],high=high,reads=lookup)
        recent.append(loss)
        hit=any(r.intake)
        missed=r.site if z["kind"]=="trial" and not hit else None
        if mature:
            label=a.benefit.last
            trial=trials.pop(n-11,None)
            check((trial is not None)==(label is not None),"credit timestamp",n)
            if label:
                check(label["stop"]==n and label["start"]==n-11 and
                      label["kind"]==trial["kind"] and label["chosen"]==trial["chosen"] and
                      isclose(label["total"],sum(recent),abs_tol=1.e-12,rel_tol=0.),
                      "fabricated relief",mode,n)
            check(bool(a._judgment217)==bool(hit or z["kind"]=="trial"),"closure",mode,n)
        totals["loss"]+=loss
        totals["high"]+=high
        totals["hits"]+=int(hit)
        totals["walk"]+=int(cmd in (1,2,3))
        totals["miss"]+=int(missed is not None)
        totals["fees"]+=r.expense[0]
        totals["paid"]+=counts[0]
        totals["reads"]+=lookup
        totals["starts"]+=started
        for j,x in enumerate(r.gaps):
            debt[j]+=x
        run=run+1 if high else 0
        peak=max(peak,run)
        b=phases.setdefault(phase,[0,0.,0])
        b[0]+=1
        b[1]+=loss
        b[2]+=high
        if steps==10000:
            partial["loss"]+=loss
            partial["high"]+=high
            partial["reads"]+=lookup
            partial["cross"]+=started
            if n%1000==0:
                periods.append(dict(end=n,**partial))
                partial.clear()
    check(a.t==w.t==steps and a.queries==totals["paid"] and a.queries215==totals["reads"]
          and a.encoded==a.models.n,"final ledger")
    data=dict(gap=totals["loss"]/steps,high=totals["high"],severe=totals["high"]/steps,
              longest=peak,service=totals["hits"]/steps,fees=totals["fees"],moves=totals["walk"],
              need=[x/steps for x in debt],double_miss=totals["miss"],paid=a.queries,
              reads=a.queries215,cross=totals["starts"],tokens=a.tokens,peak_budget=peaks,
              actions=sha256(actions).hexdigest(),signals=sha256(signals).hexdigest(),phases=phases)
    if periods:
        data["periods"]=periods
    if mature:
        q=a.progress217()
        check(q["judgments"]==a.reg.closed==a.scope217.n and
              q["offered"]["cross"]==totals["cross_offers"] and
              q["offered"]["recall"]==totals["recall_offers"] and
              len(trials)==q["unfinished"] and len(a.benefit.tables)<=16 and
              len(a.episodes)<=64 and len(a._run217)<=20,"memory or running trials")
        data.update(verified=q["verified"],progress=q)
    if new:
        result=a.progress218()
        check(result["authorized"]==data["cross"] and result["invited"]==len(events) and
              result["completed"]==sum(t+11<=steps for t in events) and
              result["labels"]==sum(t+5<=steps for t in events) and
              result["probability_shift"]==totals["rate_shift"],"time window")
        data.update(timing=result,same=totals["ordinary_same"],
                    deadline_sum=totals["pending_deadlines"],cost_sum=totals["cost_prior"])
    return data


def validate(m,d,n):
    check(d["high"]/n==d["severe"] and 0<=d["longest"]<=d["high"]<=n and
          isclose(fmean(d["need"]),d["gap"],abs_tol=2.e-12,rel_tol=0.),"outcomes")
    pieces=d["phases"].values()
    check(sum(x[0] for x in pieces)==n and sum(x[2] for x in pieces)==d["high"] and
          abs(fsum(x[1] for x in pieces)/n-d["gap"])<1.e-12,"phases")
    pm,pr,pc=d["peak_budget"]
    check(0<=pm<=2 and 0<=pc<=4 and 0<=pr<=(224 if m=="shadow" else 10),"allowances")
    if n==10000:
        p=d["periods"]
        check([x["end"] for x in p]==list(range(1000,n+1,1000)) and
              abs(fsum(x["loss"] for x in p)/n-d["gap"])<1.e-12 and
              all(sum(x[k] for x in p)==d[k] for k in ("reads","cross","high")),"blocks")
    if m in ("passive217","passive218","rival218","shadow","mute12"):
        check(d["cross"]==pc==0,"disabled checks")
    if m in ("mute218","rival218","mute12"):
        check(d["reads"]==pr==0,"disabled memory")
    if "progress" in d:
        q=d["progress"]
        check(q["credited"]+q["unfinished"]==sum(q["offered"].values()) and
              q["chosen"]["cross"]==d["cross"]==q["verified"]+q["abandoned"]+
              int(q["pending_check"]) and q["chosen"]["recall"]==d["reads"],"delayed labels")
    if m in MODES:
        z=d["timing"]
        check(z["invited"]==q["offered"]["cross"]==z["pending"]+z["completed"] and
              0<=z["pending"]<=2 and z["labels"]==z["natural"]+z["active_labels"] and
              0<=z["completed"]<=z["labels"]<=z["invited"] and
              0<=z["ontime"]+z["missing"]<=z["natural"] and z["authorized"]==d["cross"] and
              z["positive_residual"]+z["negative_residual"]<=z["completed"] and
              z["arrival_cells"]<=43 and z["benefit_cells"]<=32,"timing ledger")
        if m=="passive218":
            check(z["invited"]==0,"unexpected timing screen")
        if m in (*CONSTANT,"no_learning218"):
            check(z["probability_shift"]==0.,"frozen probability shifted")


def run(job):
    seed,scene,stream,long=job
    arms,steps=(LONG,10000) if long else (PRIMARY,1024)
    return dict(seed=seed,scene=scene,stream=stream,arms={
        m:trajectory(seed,scene,m,stream,steps) for m in arms})


def mean_table(rows,arms,long):
    table={}
    for scene in ("all",*SCENES):
        by_mode=table[scene]={}
        for mode in arms:
            a=[r["arms"][mode] for r in rows if scene=="all" or r["scene"]==scene]
            summary=by_mode[mode]={k:fmean(x[k] for x in a) for k,v in a[0].items()
                                   if type(v) in (float,int)}
            summary["need"]=[fmean(x["need"][j] for x in a) for j in range(5)]
            if mode in MODES:
                z=[x["timing"] for x in a]
                summary.update({k:fmean(x[k] for x in z) for k in
                                ("invited","completed","natural","ontime","missing",
                                 "probability_shift","natural_hits")})
            if long:
                periods=summary["periods"]=[]
                for j in range(10):
                    p=[x["periods"][j] for x in a]
                    periods.append(dict(end=1000*(j+1),gap=fmean(x["loss"] for x in p)/1000,
                                        severe=fmean(x["high"] for x in p)/1000,
                                        reads=fmean(x["reads"] for x in p),
                                        cross=fmean(x["cross"] for x in p)))
                for name,part in (("first",periods[:2]),("last",periods[-2:])):
                    summary[name]={f:fmean(x[f] for x in part)
                                   for f in ("gap","severe","cross","reads")}
    return table


def summarize(rows,long=False):
    arms,seeds,n=(LONG,LONG_SEEDS,10000) if long else (PRIMARY,SEEDS,1024)
    expected=jobs(long)
    check(len(rows)==len(expected),"population")
    results={}
    for r,(seed,scene,stream,_) in zip(rows,expected,strict=True):
        check((r["seed"],r["scene"],r["stream"])==(seed,scene,stream)
              and set(r["arms"])==set(arms),"wrong pair")
        g=results[seed,scene]=r["arms"]
        for m in arms:
            validate(m,g[m],n)
        # A negative control and internal deletion share a behavioral anchor.
        check(all(g["passive218"][k]==v for k,v in g["passive217"].items()),"passive drift")
    tests={}
    draws=boot_indices(len(seeds),2189992 if long else 2189991)
    fields=FIELDS if long else FIELDS[:2]
    for m in EXTERNAL+INTERNAL:
        out=tests[m]={}
        for f in fields:
            key,div=("high",n) if f=="severe" else (f,1)
            vals=[fsum(results[k,s][OWN][key]-results[k,s][m][key] for s in SCENES)
                  /(div*len(SCENES)) for k in seeds]
            bounds=interval(vals,draws,5*len(fields))
            passed=bounds[1]<0 if f=="gap" else bounds[1]<=THRESHOLD[f]
            out[f]=dict(mean=fmean(vals),interval=bounds,lower=sum(v<0 for v in vals),
                        equal=sum(v==0 for v in vals),higher=sum(v>0 for v in vals),passed=passed)
    passed=[v["passed"] for m in EXTERNAL for v in tests[m].values()]
    return dict(seeds=len(seeds),worlds=len(rows),steps=n,actions=len(rows)*len(arms)*n,
                arms=list(arms),means=mean_table(rows,arms,long),comparisons=tests,
                passive_pairs_checked=len(rows),external_passed=sum(passed),
                external_total=len(passed),external_all=all(passed),
                mechanisms={m:all(v["passed"] for v in tests[m].values()) for m in INTERNAL})


def save(folder,name,rows,report):
    folder=Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    (folder/(name+".jsonl")).write_text("".join(json.dumps(r,allow_nan=False,sort_keys=True,
                    separators=(",",":"))+"\n" for r in rows))
    (folder/(name+".json")).write_text(json.dumps(report,allow_nan=False,sort_keys=True,
                                                   indent=2)+"\n")


def main():
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--long",action="store_true")
    p.add_argument("--out",type=Path,default=HERE)
    args=p.parse_args()
    name="longrun218" if args.long else "main218"
    tasks=jobs(args.long)
    rows=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for i,row in enumerate(pool.map(run,tasks),1):
            rows.append(row)
            if i%5==0:
                print(name,i,len(tasks),flush=True)
    result=summarize(rows,args.long)
    save(args.out,name,rows,result)
    print(result["actions"],result["external_passed"],result["external_total"])


if __name__=="__main__":
    main()
