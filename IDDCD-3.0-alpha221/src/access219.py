"""Matched learners with and without paired training supervision, on unused worlds."""
from argparse import ArgumentParser
from array import array
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from math import fsum, isclose
from pathlib import Path
from random import Random
from statistics import fmean
import json

from bench216 import check
from bench218 import trajectory, validate
from bench219 import Observer, draws, bounds
from census219 import rebuild, lanes
from check218 import calendar, physical
from data219 import HERE, digest, load_rows, save_rows, save_json
from factual219 import contrast
from mind219 import Individual219, chance
from offer219 import Offers219, FIELDS, INDEX
from predict219 import predict_tree
from scenes217 import SCENES

SEEDS=tuple(range(2199100,2199132))
STEPS=10000
STRATEGIES=("adaptive219", "one", "both", "passive219")
VS=(("adaptive219","one"),("adaptive219","both"),("both","one"),
    ("one","passive219"),("both","passive219"),("adaptive219","passive219"))
LOSS=(("adaptive219","one"),("adaptive219","both"),("both","one"),
      ("one","zero"),("both","zero"))
SCHEDULE=(.006,0.,300.)


def jobs():
    rand=Random(2199060)
    return [(k,s,rand.getrandbits(64),STEPS) for k in SEEDS for s in SCENES]


@lru_cache(maxsize=2)
def head(tag):
    model=json.loads((HERE/(tag+"219.json")).read_bytes())
    check(tuple(model["fields"])==FIELDS,"field order")
    return model["head"]


def direct(tag,x):
    return predict_tree(head(tag),array("f",x))


class Competitor(Offers219):
    """Uses the same route, assignment mechanism, observation and memory bounds."""
    def __init__(self,tag,stream):
        super().__init__(714,stream=stream)
        self.tag=tag
        self.settings=tuple(json.loads((HERE/"tune_route219.json").read_bytes())["selected"])

    def _select219(self,options):
        values=[direct(self.tag,x) for _,x in options]
        i=max(range(len(values)),key=values.__getitem__)
        p=chance(values[i],1.,SCHEDULE)
        return i,dict(start=options[i][0]["start"],p=p,p0=p,index=i,values=values)


class Instrumented(Individual219):
    def _select219(self,options):
        i,v=super()._select219(options)
        self.observed_x=options[i][1]
        return i,v


class Log(Observer):
    def __init__(self,name):
        super().__init__("adaptive218" if name in ("one","both") else name)
        self.items=[]

    def collect(self,n,a,o,r,cmd,z,*,signal,high,reads):
        super().collect(n,a,o,r,cmd,z,signal=signal,high=high,reads=reads)
        if signal not in (2,4):
            return
        v=a._choice219
        if self.new:
            check(self.mode=="adaptive219","unexpected passive choice")
            # No held-out competitor predictions are called by the deployed policy.
            self.items.append([n,v["chosen"],v["p"],v["m0"],v["m1"],v["gain"],a.observed_x])
        else:
            check(max(v["values"])==v["values"][v["index"]] and
                  v["p"]==chance(max(v["values"]),1.,SCHEDULE),"competitor gate")


def trial(task):
    k,s,r,n=task
    arms={}; logs={}; forecasts=None
    for name in STRATEGIES:
        def factory(m,stream):
            if name=="adaptive219":
                return Instrumented(stream=stream)
            if name=="passive219":
                return Individual219(mode=name,stream=stream)
            return Competitor(name,stream)
        watcher=Log(name)
        mode="adaptive218" if name in ("one","both") else name
        arm=trajectory(k,s,mode,r,n,factory=factory,observer=watcher)
        logs[name]=watcher.finish(arm)
        arms[name]=arm
        if name=="adaptive219":
            forecasts=watcher.items
    return dict(task=list(task),arms=arms,ledger=logs,forecast=forecasts)


def loss_rows(cases,D):
    """Factual estimates only, reconstructed from the action/timing ledgers."""
    results=[]
    for start,take,p,m0,m1,full,x in cases:
        check(0.1<=p<=0.9 and type(take) is bool and
              abs(D[start-1]-x[INDEX["mean_gap"]])<1.e-13,"invalid decision")
        if start+12>len(D):
            continue
        reward=D[start-1]-fsum(D[start:start+12])/12
        score=m1-m0+(reward-(m1 if take else m0))/(p if take else p-1.)
        model=dict(adaptive219=full,one=direct("one",x),both=direct("both",x),zero=0.)
        results.append((score,model))
    return results


def replay(row):
    k,s,stream,n=row["task"]
    context=calendar(k,s,n)
    check(set(row["arms"])==set(row["ledger"])==set(STRATEGIES),"strategy set")
    for m in STRATEGIES:
        data=row["arms"][m]
        validate("adaptive218",data,n)
        rebuild(context,m if m in ("adaptive219","passive219") else "adaptive218",data,row["ledger"][m])
    state,clock=context
    cmd,low,flags,_=lanes(row["ledger"]["adaptive219"],n)
    D=[sum(state[1])/5]
    eligible=[]
    coins=Random("IDDCD217/benefit/"+str(stream))
    for i,t in enumerate(clock):
        code=(flags[i]>>4)&7
        if code:
            z=coins.random()
            if code in (2,4):
                eligible.append((i+1,code==4,z))
        state,gap,*_=physical(state,t,i,cmd[i],low[i]+((flags[i]>>7)<<8))
        D.append(gap)
    for (tick,b,u),rec in zip(eligible,row["forecast"],strict=True):
        check(rec[:2]==[tick,b] and (u<rec[2])==b,"assignment")
    items=loss_rows(row["forecast"],D)
    obs=row["arms"]["adaptive219"]["progress219"]
    check(len(items)==obs["completed"] and len(eligible)==obs["invited"],"outcomes")
    if items:
        check(isclose(fmean(score for score,_ in items),obs["aipw"],abs_tol=2e-12),"factual estimate")
    stats={m:{key:r[key] for key in ("gap","severe","longest","fees","cross")}
           for m,r in row["arms"].items()}
    return dict(task=row["task"],stats=stats,n=len(items),censored=len(eligible)-len(items),
                loss={a+"-"+b:fsum(contrast(v[a],v[b],score) for score,v in items) for a,b in LOSS})


def summarize(reports):
    check([tuple(row["task"]) for row in reports]==jobs(),"supplementary worlds")
    group={k:[r for r in reports if r["task"][0]==k] for k in SEEDS}
    means={m:{j:fmean(r["stats"][m][j] for r in reports) for j in reports[0]["stats"][m]}
           for m in STRATEGIES}
    boot=draws(len(SEEDS),2199061)
    contrasts={}
    for a,b in VS:
        trial_stats={}
        for key in ("gap","severe","longest"):
            changes=[fmean(r["stats"][a][key]-r["stats"][b][key] for r in g) for g in group.values()]
            ci=bounds(changes,boot,len(VS)*3)
            trial_stats[key]=dict(mean=fmean(changes),interval=ci,
                      passed=ci[1]<0. if key=="gap" else ci[1]<=(.01 if key=="severe" else 25.))
        trial_stats["met"]=all(v["passed"] for v in trial_stats.values())
        contrasts[a+"-"+b]=trial_stats
    boot=draws(len(SEEDS),2199062)
    sizes=[sum(r["n"] for r in g) for g in group.values()]
    den=[sum(sizes[j] for j in sample) for sample in boot]
    check(min(den)>0,"empty cohort")
    losses={}
    for field in reports[0]["loss"]:
        sums=[fsum(r["loss"][field] for r in g) for g in group.values()]
        ci=bounds(sums,boot,len(LOSS),den)
        losses[field]=dict(mean=fsum(sums)/sum(sizes),interval=ci,passed=ci[0]>0)
    return dict(worlds=len(reports),actions=STEPS*len(reports)*len(STRATEGIES),n=sum(sizes),
                censored=sum(r["censored"] for r in reports),means=means,contrasts=contrasts,
                prediction=losses,summaries=reports)


def map_rows(function,items,jobs):
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for j,item in enumerate(pool.map(function,items),1):
            if j%5==0:
                print(function.__name__,j,flush=True)
            yield item


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    raw=a.out/"access219.jsonl.gz"
    out=a.out/"access219.json"
    if not a.check:
        save_rows(raw,map_rows(trial,jobs(),a.jobs))
    result=summarize(list(map_rows(replay,load_rows(raw),a.jobs)))
    result.update(archive=digest(raw),weights={k:digest(HERE/(k+"219.json")) for k in ("one","both")})
    if a.check:
        check(json.loads(out.read_bytes())==result,"reconstruction mismatch")
    else:
        save_json(out,result)
    print(result["actions"],"actions,",result["n"],"mature offers",flush=True)


if __name__=="__main__":
    main()
