"""A randomized, non-overlapping test of retrieval value with delayed feedback.

No evaluator or alternative world is available to Outcome216. The arm keeps
constant-size running statistics. Only the harness below stores trial logs.
"""
from argparse import ArgumentParser
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean

from mind216 import Individual216, C, LIMIT
from regulator216 import clip

HERE=Path(__file__).resolve().parent
WINDOW=12
STEPS=4096
SEEDS=tuple(range(2169600,2169620))
TASKS=("clean","switch","burst")
ARMS=("learn","random","adaptive","mute")


class Outcome216(Individual216):
    """Learn whether a memory request is followed by relief, using random assignments."""
    def __init__(self,lottery_seed,learn=True,*,actor="A",epoch=0):
        if type(learn) is not bool or type(lottery_seed) is not int:
            raise ValueError("expected a study stream and a boolean learning flag")
        super().__init__(714,"adaptive",actor=actor,epoch=epoch)
        self.learning_gate=learn
        self.coins=Random(lottery_seed)
        self._clear_windows()

    def _clear_windows(self):
        self.credits={}
        self.draws=self.complete=0
        self.active_window=self.last_score=None

    def enter(self):
        # The parent verifies that there is no outstanding action before reset.
        super().enter()
        self._clear_windows()

    def _estimates(self,context):
        mass,ipw,_=self.credits.get("pool",(0.,0.,0.))
        global_q=ipw/(16.+mass)
        n,gain,return_sum=self.credits.get(context,(0.,0.,0.))
        return (gain+8*global_q)/(8+n),return_sum/(8+n)

    def decide(self,o,d,*,context=None,lookup=None,intervention=None):
        if intervention is not None:
            raise ValueError("external intervention disabled in randomized study")
        return super().decide(o,d,context=context,lookup=lookup)

    def _memory(self,site,role,prior,base,best_other,sensitivity,d,urgent):
        tr=self._trace
        open_now=(self.active_window is None and not self.locked and bool(self.episodes)
                  and role is not None and (role in self.focal or base>=best_other)
                  and len(self.reg.costs)<LIMIT
                  and sensitivity*C.recall_scale>abs(base-best_other))
        read=False
        if open_now:
            context=(tr["strategy"],base>=best_other)
            q,c=self._estimates(context)
            p=clip(.5+40*(q-.001),.20,.80) if self.learning_gate else .5
            read=self.coins.random()<p
            self.draws+=1
            info=dict(start=self.t+1,p=p,read=read,q=q,center=c,context=context,
                      initial=sum(d)/5)
            self.active_window={**info,"total":0.}
            tr["window216"]=info
        self._intervention="read" if read else "skip"
        try:
            value=super()._memory(site,role,prior,base,best_other,sensitivity,d,urgent)
        finally:
            self._intervention=None
        if open_now and (tr["opportunity"]<=0 or tr["read"]!=int(read)):
            raise RuntimeError("randomization and request differ")
        return value

    def receive(self,r):
        super().receive(r)  # no score from a rejected, displaced or duplicate receipt
        trial=self.active_window
        if trial is None:
            return
        trial["total"]+=sum(r.gaps)/5
        if self.t-trial["start"]+1<WINDOW:
            return
        reward=trial["initial"]-trial["total"]/WINDOW
        p=trial["p"]
        gamma=(int(trial["read"])-p)*(reward-trial["center"])/(p*(1-p))
        for context in ("pool",trial["context"]):
            n,g,v=self.credits.get(context,(0.,0.,0.))
            self.credits[context]=(.97*n+1,.97*g+gamma,.97*v+reward)
        self.complete+=1
        self.last_score=dict(**trial,stop=self.t,reward=reward,gamma=gamma)
        self.active_window=None


def jobs():
    source=Random(2169710)
    return [(k,scene,source.getrandbits(64)) for k in SEEDS for scene in TASKS]


def single(k,scene,coins,m):
    from scenes214 import Habitat214
    from audit216 import check,check_cost
    a=Outcome216(coins,learn=m=="learn") if m in ("learn","random") else Individual216(mode=m)
    w=Habitat214(k,scene)
    firsts=[]
    windows=[]
    paid=deque(maxlen=32)
    reads=deque(maxlen=32)
    total=severe=0
    actions=bytearray()
    for tick in range(1,STEPS+1):
        o,d,rates=w.public,w.gaps,w.rates
        cmd=a.decide(o,d)
        actions.append(cmd)
        t=a._trace
        if "window216" in t:
            info=t["window216"]
            check(info["start"]==tick and (not firsts or firsts[-1]+WINDOW<=tick),
                  "overlapping offers")
            firsts.append(tick)
        paid.append(int(cmd==6))
        reads.append(t["read"])
        check(sum(paid)<=2 and sum(reads)<=10 and len(a.refs)<=4 and not a.scanned and
              a.last["calls"]<=1 and a.last["expanded"]<=6 and a.last["valued"]<=7,"budget")
        r=w.step(cmd,a.last["tokens"])
        loss,high=check_cost(o,d,rates,cmd,a.last["tokens"],r)
        a.receive(r)
        total+=loss
        severe+=high
        if isinstance(a,Outcome216) and a.complete>len(windows):
            windows.append(a.last_score.copy())
    out=dict(gap=total/STEPS,severe=severe/STEPS,reads=a.queries215,
             firsts=a.encoded,paid=a.queries,calls=a.calls,actions=sha256(actions).hexdigest())
    if isinstance(a,Outcome216):
        check(a.draws==len(firsts)==len(windows)+int(a.active_window is not None),
              "unmatched assignment")
        out.update(trials=windows,unfinished=a.active_window)
    return out


def group(job):
    k,scene,coins=job
    return dict(seed=k,scene=scene,stream=coins,arms={m:single(k,scene,coins,m) for m in ARMS})


def audit_arm(v,stream,learn):
    """Reconstruct trial selection probabilities using only the archived windows."""
    from audit216 import check
    source=Random(stream)
    requests=last=0
    stats={}
    for x in v["trials"]+[v["unfinished"]]:
        if x is None:
            continue
        context=tuple(x["context"])
        count,score,_=stats.get("pool",(0.,0.,0.))
        n,g,u=stats.get(context,(0.,0.,0.))
        q=(g+8*(score/(16+count)))/(8+n)
        c=u/(8+n)
        p=clip(.5+40*(q-.001),.2,.8) if learn else .5
        read=source.random()<p
        requests+=int(read)
        check(x["start"]>last and x["start"]<=STEPS and (x["q"],x["center"],x["p"],x["read"])==
              (q,c,p,read),"pre-action computation")
        last=x["start"]+WINDOW-1
        if x is v["unfinished"]:
            check(last>STEPS and "gamma" not in x,"censored outcome")
            continue
        reward=x["initial"]-x["total"]/WINDOW
        gamma=(reward-c)/p if read else -(reward-c)/(1-p)
        check(x["stop"]==last<=STEPS and x["reward"]==reward and
              abs(x["gamma"]-gamma)<1.e-12,"weighted outcome")
        for key in ("pool",context):
            n,g,u=stats.get(key,(0.,0.,0.))
            stats[key]=(.97*n+1,.97*g+x["gamma"],.97*u+reward)
    check(requests==v["reads"],"hidden requests")


def summarize(rows):
    from bench216 import pct,check
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"missing world")
    for r in rows:
        for m in ("learn","random"):
            audit_arm(r["arms"][m],r["stream"],m=="learn")
    statistics={}
    for m in ARMS:
        vals=[r["arms"][m] for r in rows]
        agg={f:fmean(x[f] for x in vals) for f in ("gap","severe","reads","paid","calls")}
        if m in ("learn","random"):
            windows=[u for x in vals for u in x["trials"]]
            agg.update(complete=len(windows),censored=sum(x["unfinished"] is not None for x in vals),
                       mean_p=fmean(u["p"] for u in windows),
                       minimum_p=min(u["p"] for u in windows),maximum_p=max(u["p"] for u in windows),
                       mean_gamma_per_window=fmean(u["gamma"] for u in windows))
        statistics[m]=agg
    rng=Random(2169711)
    draws=[[rng.randrange(len(SEEDS)) for _ in SEEDS] for j in range(20000)]
    def test(function,direction):
        effects=[fmean(function(r["arms"]) for r in rows if r["seed"]==k) for k in SEEDS]
        boot=sorted(sum(effects[j] for j in draw)/len(SEEDS) for draw in draws)
        ci=[pct(boot,.025/7),pct(boot,1-.025/7)]
        return dict(mean=fmean(effects),interval=ci,lower=sum(x<0 for x in effects),
                    passed=ci[0]>0 if direction=="positive" else ci[1]<0)
    pairs={}
    for m in ARMS[1:]:
        pairs[m]={f:test(lambda v:v["learn"][f]-v[m][f],"negative") for f in ("gap","severe")}
    proximal=test(lambda v:sum(x["gamma"] for x in v["random"]["trials"])*1000/STEPS,"positive")
    return dict(steps=STEPS,worlds=len(rows),actions=len(rows)*STEPS*len(ARMS),
                means=statistics,learn_minus=pairs,random_proximal_per_1000=proximal,
                joint_support=all(t["passed"] for g in pairs.values() for t in g.values()))


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=1)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with ProcessPoolExecutor(args.jobs) as pool:
        for i,r in enumerate(pool.map(group,jobs()),1):
            rows.append(r)
            if i%5==0:
                print("utility",i,len(jobs()),flush=True)
    result=summarize(rows)
    (args.out/"utility216.jsonl").write_text("".join(json.dumps(r,sort_keys=True,allow_nan=False,
                                                   separators=(",",":"))+"\n" for r in rows))
    (args.out/"utility216.json").write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(result["actions"],result["joint_support"])


if __name__=="__main__":
    main()
