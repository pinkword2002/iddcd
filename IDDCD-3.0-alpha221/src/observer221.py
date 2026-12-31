"""Prospective station forecasts under identical Alpha 220 behavior histories.

The predictor sees the factual ledger and observed feedback alone. Scoring
against the integer calendar is separate; it cannot affect the next forecast.
"""
from collections import defaultdict
from hashlib import sha256
from statistics import fmean
from unittest.mock import patch

from audit220 import NoWorld
from belief221 import Field221,prob,TTL
from check218 import require
from extra221 import N,contrast,execute,mean,rate
from mind220 import Individual220
from params221 import PARAMS
from physical221 import reconstruct
from prev212 import Habitat212,SITES212
from scenarios221 import FACTOR,CASES,SITE,setup,enter,advance,signature

TAG="observer"
SCENARIOS=CASES+("unmarked","patch")
METHODS=("adaptive221","unchanged","constant25","independent221",
         "fixedscope221","fixedtime221","nolearn221")
LOOK=(1,4,12,32)
OFFSETS=(-24,-12,-2,0,5,11,17,31,47,63,87)
ACTIVE=("adaptive221","independent221","nolearn221")


def predict(f,mode,t,h,ledger):
    """Same probability before discretization as in Individual221.planning_view."""
    ep=f.occasion
    if not f.eligible(t,mode) or (mode=="fixedtime221" and t-ep.begin>=12):
        return {}
    if mode=="fixedtime221":
        m=ep.spread() if t+h-ep.begin<=12 else (0.,)*4
    else:
        m=ep.forecast(t+h)
        if mode=="fixedscope221":
            m=(0.,0.,0.,sum(m))
    out={}
    for s,base in ep.base.items():
        p=prob(m,ep.members[s])
        out[s]=max(0.,min(1.,p if ledger[s][0]==base else PARAMS[3]*(1.-p)))
    return out


def forecasts(state,fields,t,h):
    ledger=state.wm.service
    pred={mode:predict(fields.get(mode,fields["adaptive221"]),mode,t,h,ledger)
                for mode in METHODS if mode not in ("unchanged","constant25")}
    table={}
    for s,(j,_,last,_) in ledger.items():
        estimates=tuple(.25 if mode=="constant25" else
                        0. if mode=="unchanged" else pred[mode].get(s,0.) for mode in METHODS)
        hit=1.
        if s in state.return220.failed:
            tested=state.return220.failed[s][0]
            hit=state.return220.estimate(s,t+h,state.last_hit220>tested)[0]
        table[s]=(j,last,estimates,hit)
    return table


def fresh():
    return [0,0]+[0.,0.]*len(METHODS)


def score(cell,y,estimates):
    cell[0]+=1
    cell[1]+=y
    for j,p in enumerate(estimates):
        cell[2*j+2]+=p
        cell[2*j+3]+=(y-p)**2


def price(cell,y,p,baseline):
    cell[0]+=1
    cell[1]+=y
    cell[2]+=p
    cell[3]+=(p-y)**2
    cell[4]+=(baseline-y)**2


def schedule(parts,kind):
    if kind=="patch":
        return {t:(0,None,None) for t in range(200,N,8)}
    index=0
    result={}
    original=parts[0].law
    for part in parts:
        if part.opening is not None:
            sites={s for s,item in original.items() if item[0] in part.opening}
            for d in OFFSETS:
                require(index+d not in result,"overlapping calendar")
                result[index+d]=(d,sites,index)
        index+=part.count
    require(index==N and len(result)==20*len(OFFSETS),"observation count")
    return result


def trial(seed,stream,scene):
    actor=Individual220(714,stream=stream)
    fields={m:Field221() for m in ACTIVE}
    w,parts=setup(seed,scene,N)
    _,clock,_,sig=reconstruct(seed,scene,N)
    if sig:
        require(sig==signature(parts),"calendar mismatch")
    take=schedule(parts,scene)
    groups=defaultdict(fresh)
    bins=[[0,0,0.] for _ in range(10)]
    avail=defaultdict(lambda: [0,0,0.,0.,0.])
    samples=denom=0
    attempts=right=open_right=0
    checksum=sha256()
    with patch.object(Habitat212,"__getattribute__",NoWorld.read):
        NoWorld.test(w)
        for part in parts:
            enter(w,part)
            for _ in range(part.count):
                t,o,g=w.t,w.public,w.gaps
                item=actor.wm.service.get(o.site)
                previous=item[0] if item else None
                if t in take:
                    age,affected,opening=take[t]
                    predictions={h:forecasts(actor,fields,t,h) for h in LOOK if t+h<=N
                                 and (opening is None or age+h<=96)}
                cmd=NoWorld.call(actor.decide,o,g)
                if cmd in (4,5):
                    s=SITE[o.site]
                    correct=clock[t][1][s]==cmd
                    attempts+=1
                    right+=correct
                    open_right+=correct and s not in clock[t][3]
                if t in take:
                    for h,forecast in predictions.items():
                        future=clock[t+h-1]
                        for site,(j,last,p,q) in forecast.items():
                            index=SITE[site]
                            changed=int(future[2][index]!=j)
                            score(groups[f"all{h}"],changed,p)
                            if h==1:
                                aimed=cmd in (4,5) and o.site==site
                                score(groups["attempt" if aimed else "not_attempt"],changed,p)
                                if t>=last+9:
                                    available=int(index not in future[3])
                                    span="before" if age<0 else "after"
                                    price(avail["can_"+span],available,q,1.)
                                    price(avail["joint_"+span],available*(1-changed),q*(1.-p[0]),q)
                                    if aimed:
                                        price(avail["selected"],available,q,1.)
                                        price(avail["selected_joint"],available*(1-changed),q*(1.-p[0]),q)
                            if not affected or site not in affected or age<0:
                                continue
                            score(groups[f"target{h}"],changed,p)
                            if last<opening:
                                score(groups[f"untested{h}"],changed,p)
                            if h==1:
                                score(groups["age"+str(age)],changed,p)
                                b=bins[min(9,int(p[0]*10))]
                                b[0]+=1
                                b[1]+=changed
                                b[2]+=p[0]
                    if affected and age>=0:
                        samples+=len(affected.intersection(actor.wm.service))
                        denom+=len(affected)
                r=advance(w,cmd,actor.last["tokens"],part)
                if any(r.intake):
                    require(clock[t][2][SITE[o.site]]==r.intake.index(max(r.intake)),"physical role")
                NoWorld.call(actor.receive,r)
                checksum.update(bytes((cmd,SITE[o.site],int(any(r.intake)))))
                double=actor._judgment217 is not None and not any(r.intake)
                for mode,f in fields.items():
                    f.step(t+1,g,r,previous,actor.wm.service,double,mode)
    require(w.t==actor.t==N,"episode length")
    return dict(groups=dict(groups),calibration=bins,availability=dict(avail),
                field={k:f.summary() for k,f in fields.items()},exposed=samples,possible=denom,
                buttons=[attempts,right,open_right],actions=checksum.hexdigest())


def run(seed,stream):
    results={s:trial(seed,stream,s) for s in SCENARIOS}
    return dict(actions=len(results)*N,scenes=results)


def combine(v):
    v=list(v)
    return [sum(col) for col in zip(*v,strict=True)] if v else []


def rates(v):
    n=v[0]
    return dict(n=n,observed=rate(v[1],n),
            predicted={m:rate(v[2*j+2],n) for j,m in enumerate(METHODS)},
            brier={m:rate(v[2*j+3],n) for j,m in enumerate(METHODS)})


def describe(rows,scenes):
    blocks=[r["scenes"][s] for r in rows for s in scenes]
    exposure=rate(sum(b["exposed"] for b in blocks),sum(b["possible"] for b in blocks))
    raw=sorted({k for x in blocks for k in x["groups"]})
    scores={k:rates(combine(b["groups"][k] for b in blocks if k in b["groups"])) for k in raw}
    histogram=[]
    for bucket in range(10):
        n,y,p=combine(x["calibration"][bucket] for x in blocks)
        histogram.append(dict(n=n,observed=rate(y,n),predicted=rate(p,n)))
    can={}
    for k in sorted({k for x in blocks for k in x["availability"]}):
        v=combine(b["availability"][k] for b in blocks if k in b["availability"])
        can[k]=dict(n=v[0],observed=rate(v[1],v[0]),predicted=rate(v[2],v[0]),
                 loss=rate(v[3],v[0]),reference=rate(v[4],v[0]))
    attempts,right,open_right=combine(b["buttons"] for b in blocks)
    return dict(pooled=scores,coverage=exposure,calibration=histogram,service=can,
                presses=dict(total=attempts,correct_key=right,served=open_right))


def changes(row,scene,ages,index):
    v=combine(row["scenes"][scene]["groups"]["age"+str(t)] for t in ages)
    return v[index]/v[0]


def diagnostics(row,idx):
    points={}
    for key,ages in (("early",(5,11)),("late",(17,31))):
        points[key]=[changes(row,s,ages,idx) for s in FACTOR]
    e,l=points["early"],points["late"]
    return dict(spread=fmean(e[6:])-fmean(e[:2]),
              region=fmean(e[4:6])-fmean(e[2:4]),
              duration=fmean(l[1::2])-fmean(l[::2]),
              interaction=(l[7]-l[6])-(l[1]-l[0]))


def aggregate(rows):
    desc={s:describe(rows,(s,)) for s in SCENARIOS}
    desc["factor"]=describe(rows,FACTOR)
    tests={}
    for h in LOOK:
        ranked=[]
        for r in rows:
            blocks=[r["scenes"][s]["groups"][f"target{h}"] for s in FACTOR]
            ranked.append([fmean(x[2*j+3]/x[0] for x in blocks) for j in range(len(METHODS))])
        tests[str(h)]=dict(loss={m:fmean(v[j] for v in ranked) for j,m in enumerate(METHODS)},
             comparisons={m:contrast(TAG,(q[0]-q[j] for q in ranked),24)
                          for j,m in enumerate(METHODS) if j})
    diagnosis={}
    for index,label in ((1,"actual"),(2,"forecast")):
        xs=[diagnostics(row,index) for row in rows]
        diagnosis[label]={k:contrast(TAG,(q[k] for q in xs),8) for k in xs[0]}
        for v in diagnosis[label].values():
            v["sign"]=1 if v["interval"][0]>0 else -1 if v["interval"][1]<0 else 0
            for item in ("strict","passed","margin","improved","worse"):
                v.pop(item,None)
    return dict(description=desc,primary=tests,diagnosis=diagnosis)


def demo():
    for s in ("wide48","unmarked","patch"):
        r=trial(32100073,3256,s)
        print(s,r["groups"]["all1"][0],r["actions"],r["field"]["adaptive221"]["changes"],
              r["availability"]["can_after"][0],flush=True)

if __name__=="__main__":
    execute(TAG,run,aggregate,demo)

