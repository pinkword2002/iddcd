"""Descriptive timing on the published pressure traces, after seeing the primary result.

The observed first *pairwise* distinction is available to the evaluator only.
The per-site role recurrence uses only received outcomes. No intervention is made.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
from copy import deepcopy
import json
from statistics import median
from audit225_check import WIRE,MAIN,SEEDS,KINDS,calendar,step,ensure
from analysis225 import finalize
from data219 import HERE,digest,load_rows


class Observed:
    """Maintain runs of actual uses. A role is a station function, not a goal."""
    def __init__(self):
        self.sites={}
        self.last=None

    def receive(self,site,role,step_no):
        if role<0:
            return
        prev,now,at=self.sites.get(site,(None,None,None))
        if role==now:
            return
        if role==prev and at is not None and step_no-at<=48:
            self.last=step_no
        self.sites[site]=(now,role,step_no)

    def active(self,step_no):
        return self.last is not None and 0<step_no-self.last<=12


def replay(plant,ticks,raw,t0,state,book,stats=None,first=None):
    """Label the planning inputs before calling step. The t-th receipt arrives last."""
    plant.schedules[0]=[None]*t0+list(ticks)
    entries=WIRE.iter_unpack(b64decode(raw["log"],validate=True))
    selected=False
    served=[]
    for j,(row,tick) in enumerate(zip(entries,ticks,strict=True),1):
        code,mask,lens,hold,extra,votes=row
        before=state[0]
        n=t0+j
        if stats is not None and 9<=j<=48:
            after=bool(first and j>first)
            alert=book.active(n)
            selected|=alert
            high=max(state[1])>=.75
            correct=0
            for k in range(20):
                if (extra>>k)&1:
                    correct+=book.sites[k][1]==tick[0][k]
            total=extra.bit_count()
            for key,keep in [("all",True),("after",after),("before",not after),
                             ("urgent",high),("cue",alert),("cue_urgent",alert and high)]:
                if keep:
                    stats[key+"_decisions"]+=1
                    stats[key+"_correct"]+=correct
                    stats[key+"_expired"]+=total-correct
        state,role,_,_=step(plant,0,n-1,state,code&7,(code>>3)&511)
        book.receive(before,role,n)
        served.append((row,role))
    if stats is not None:
        stats["episodes"]+=1
        stats["with_cue"]+=int(selected)
    return state,book,served


def replay_history(item,summary,dates):
    plant,training,trials=calendar(item["seed"])
    trace=item["traces"][MAIN]
    state,book,_=replay(plant,training,trace["training"],0,plant.root,Observed())
    for j,((_,block,forks,keep),event) in enumerate(zip(trials,trace["episodes"],strict=True)):
        t0=1024+j*112
        ensure(keep==event["keep"],"continuation")
        state,book,_=replay(plant,block,event["block"],t0,state,book)
        after={}
        for quick,long in (("quick","long"),("quick16","long16")):
            e=event["first"][quick+"/"+long]
            ensure(e==0 or 9<=e<=48,"receipt date")
            dates[quick].append(e)
            for k in (quick,long):
                after[k]=replay(plant,forks[k],event["branches"][k],t0+18,state,
                                deepcopy(book),summary[k],e)
            twin=zip(after[quick][2],after[long][2],strict=True)
            observed=0
            for i,((left,got),(right,would)) in enumerate(twin,1):
                ensure(left==right,"anticipation")
                if got!=would:
                    observed=i
                    break
            ensure(observed==e,"incorrect pairwise distinction")
        if keep not in after:
            after[keep]=replay(plant,forks[keep],event["branches"][keep],t0+18,state,book)
        state,book,_=after[keep]


def run():
    archive=HERE/"audit225.jsonl.gz"
    score=json.loads((HERE/"audit225.json").read_bytes())
    ensure(digest(archive)==score["archive"],"archive mismatch")
    summary={k:Counter() for k in KINDS if k.startswith(("quick","long"))}
    dates={"quick":[],"quick16":[]}
    for seed,item in zip(SEEDS,load_rows(archive),strict=True):
        ensure(item["seed"]==seed and item["lock"]==score["lock"],"row mismatch")
        replay_history(item,summary,dates)
    for scene,q in summary.items():
        ref=score["rates"][scene][MAIN]
        ensure(q["all_correct"]==ref["falseAdded40"]
               and q["all_correct"]+q["all_expired"]==ref["added40"]
               and q["urgent_correct"]==ref["falseUrgent40"],"extra holds differ")
        ensure(q["episodes"]==640 and q["all_decisions"]==25600,"coverage")
        for tag in ("correct","expired","decisions"):
            ensure(q["before_"+tag]+q["after_"+tag]==q["all_"+tag],"partial sum")
    timing={}
    for name,v in dates.items():
        seen=[x for x in v if x]
        timing[name]=dict(total=len(v),never=v.count(0),median_observed=median(seen) if seen else None,
                          by12=sum(x<=12 for x in seen),by24=sum(x<=24 for x in seen))
    return dict(archive=score["archive"],source=digest(HERE/"signal225.py"),
                counts={k:dict(v) for k,v in summary.items()},timing=timing)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    settings=p.parse_args()
    data=run()
    print(data["timing"])
    finalize("signal225.json",data,settings.write)
