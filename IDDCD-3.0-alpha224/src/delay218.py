"""Supplementary timing competition. Never uses any unexecuted outcome.

A post-failure opportunity is an eight-tick plan. Deferral means pursuing
ordinary business, not freezing the world or requesting a free observation.
"""
from argparse import ArgumentParser
from collections import Counter, deque
from hashlib import sha256
import json
from math import exp, isclose
from pathlib import Path
from random import Random
from statistics import fmean

from audit217 import Budget, DEFINITIONS, check_fee, check_six, require
from audit218 import record_calls
from bench217 import boot_indices, interval, static_checks
from foresight218 import horizon
from mind217 import Individual217
from mind218 import Individual218
from scenes217 import SCENES, World217

HERE = Path(__file__).resolve().parent
PLAN = "56ff86b262363cffe503d5bbf6d278f951e6d9562fc33c22e297f5f726a3e34e"
N = 8
STEPS = 1536
SEEDS = range(2186000,2186024)
OPTIONS = ("now","wait1","wait2","never")
LEARN = "schedule"
MAIN = "adaptive218"
ARMS = (LEARN,*OPTIONS,MAIN)
# The value 3 encodes "never", not a delay of three ticks.
FIELDS = ("start","choice","same_initial","urgent","deadline","p","outcome",
          "same_due","local","verified","served","first","success","moves",
          "effort","initial","high_before","mean_gap","high")


def sources():
    for f,expected in {**DEFINITIONS,"delay_plan218.md":PLAN}.items():
        require(sha256((HERE/f).read_bytes()).hexdigest()==expected,"changed source",f)


def choose(probs,u):
    x=0.
    for i,p in enumerate(probs):
        x+=p
        if u<x:
            return i
    return 3


def score(x):
    return x["initial"]-x["mean_gap"]+.10*(x["high_before"]-x["high"]/N)


class Schedule(Individual217):
    """No episodic lookups. Only one pending plan, four contexts, four choices."""
    def __init__(self,policy,stream):
        if policy not in ARMS[:-1]:
            raise ValueError("unknown timing policy")
        super().__init__(714,"mute217",stream=stream)
        self.delay_policy=policy
        self.delay_window=self.delay_finished=None
        self.delay_choices=Random("timing218/"+str(stream))
        self.delay_table={}
        self.delay_plans=self.delay_started=self.delay_settled=0

    def distribution(self,context):
        n,counts,returns,totals=self.delay_table.get(context,(0,(0,)*4,(0.,)*4,(0.,)*4))
        expected=tuple(r/(5+c) for r,c in zip(returns,counts))
        if self.delay_policy!=LEARN:
            return tuple(float(name==self.delay_policy) for name in OPTIONS),expected
        w=[exp(35.*(s-max(totals))/(n+16.)) for s in totals]
        return tuple(.1+.6*x/sum(w) for x in w),expected

    def _learn(self,x):
        if self.delay_policy!=LEARN:
            return
        context=x["same_initial"],x["urgent"]
        n,c,y,g=self.delay_table.get(context,(0,[0]*4,[0.]*4,[0.]*4))
        reward=score(x)
        k=x["choice"]
        c[k]+=1
        y[k]+=reward
        for i,pred in enumerate(x["pred"]):
            g[i]+=pred+((reward-pred)/x["p"] if i==k else 0.)
        self.delay_table[context]=(n+1,c,y,g)

    def _navigate(self,o,d):
        result=super()._navigate(o,d)
        x=self.delay_window
        # A meter reading, second key or rest bypasses the route selector.
        if x and x["outcome"]=="waiting" and x["due"]==self.t+1:
            x["outcome"]="occupied"
        return result

    def _redirect217(self,o,d,paths,ranked,local):
        if self.locked:
            return None
        n=self.t+1
        if self._commit217:
            require(self._recent217!=(self.t,o.site),"old commitment on a fresh failure")
            return super()._redirect217(o,d,paths,ranked,local)
        x=self.delay_window
        ordinary=max(ranked,key=lambda z:z[0],default=(None,None))[1]
        if x is None:
            if (self._recent217!=(self.t,o.site) or not o.ready
                or len(self.benefit.cross_ticks)>=4):
                return None
            bids=[]
            for i,(value,s,_,_) in enumerate(ranked):
                if s is None or s==o.site or len(paths[s])>2:
                    continue
                fresh=not any(other==s and self.t-t<10 for t,other,_ in self.scope217.events)
                bids.append((value*(1. if len(paths[s])==1 else .88)+.04*fresh,i))
            if not bids:
                return None
            target=ranked[max(bids)[1]][1]
            context=ordinary==target,max(d)>=.70
            probs,pred=self.distribution(context)
            k=choose(probs,self.delay_choices.random())
            x=self.delay_window=dict(start=n,origin=o.site,target=target,choice=k,p=probs[k],
                pred=pred,due=n+k if k!=3 else None,same_initial=context[0],urgent=context[1],
                initial=sum(d)/5.,high_before=int(max(d)>=.75),deadline=horizon(d,self.goals.forecast()),
                outcome="waiting" if k!=3 else "skip",same_due=False,local=False,
                verified=False,served=False,moves=0,effort=0.,first=N+1,success=N+1,
                mean_gap=0.,high=0)
            self.delay_plans+=1
        if x["outcome"]!="waiting" or n!=x["due"]:
            return None
        # A fresh compiled route must still reach that very target. A local
        # press is legal only if ordinary travel has reached the other site.
        target=x["target"]
        j=next((i for i,z in enumerate(ranked) if z[1]==target),None)
        if j is None or len(paths[target])>2 or (o.site==target and not o.ready):
            x["outcome"]="lost"
            return None
        if len(self.benefit.cross_ticks)>=4:
            x["outcome"]="quota"
            return None
        self.benefit.cross_ticks.append(n)
        self.delay_started+=1
        x.update(outcome="launch",same_due=ordinary==target,local=o.site==target)
        self._commit217=dict(start=n,origin=x["origin"],target=target,moves=len(paths[target]))
        self._view.update(started=True,reason="scheduled",active=n,origin=x["origin"],target=target)
        return j

    def receive(self,r):
        previous=self.checked217
        super().receive(r)
        self.delay_finished=None
        x=self.delay_window
        if self.locked or x is None:
            return
        lag=self.t-x["start"]+1
        x["mean_gap"]+=sum(r.gaps)/(5.*N)
        x["high"]+=int(max(r.gaps)>=.75)
        x["effort"]+=r.expense[0]
        x["moves"]+=int(1<=r.action<=3)
        if self._judgment217 is not None and r.site!=x["origin"]:
            x["first"]=min(lag,x["first"])
            if any(r.intake):
                x["success"]=min(lag,x["success"])
            if x["outcome"]=="waiting":
                require(self.t<x["due"],"late cancellation")
                x["outcome"]="cancel"
        if self.checked217>previous:
            require(x["outcome"]=="launch" and r.site==x["target"],"false confirmation")
            x.update(verified=True,served=any(r.intake))
        if lag==N:
            require(x["outcome"]!="waiting","unresolved schedule")
            self._cancel()  # never alters a pending second press or meter result
            self._learn(x)
            self.delay_settled+=1
            self.delay_finished,self.delay_window=x,None


def exposure(records,origin):
    """Recompute from physical receipts, independently of internal closure flags."""
    first=success=N+1
    for i,(site,cmd,complete,hit,gap,high,effort,launch,verified) in enumerate(records,1):
        if complete and site!=origin:
            first=min(i,first)
            if hit:
                success=min(i,success)
    return first,success


def inspect(x,records):
    require(len(records)==N,"incomplete window")
    first,hit=exposure(records,x["origin"])
    require((first,hit)==(x["first"],x["success"]),"evidence clock")
    starts=[i for i,r in enumerate(records) if r[7]]
    require(starts==([x["choice"]] if x["outcome"]=="launch" else []),"scheduled launch")
    require(x["verified"]==bool(sum(r[8] for r in records)),"confirmation clock")
    if starts:
        j=starts[0]
        require(j<first and j<=2,"launch after natural evidence")
        site,cmd=records[j][:2]
        require((site==x["target"] and cmd in (4,5,6)) if x["local"] else
                (site!=x["target"] and cmd in (1,2,3)),"no physical command")
        for r in records[j:]:
            if r[8]:
                require(r[0]==x["target"] and r[2] and r[3]==x["served"],"not verified")
    require(isclose(x["mean_gap"],fmean(r[4] for r in records),abs_tol=1e-13)
            and x["high"]==sum(r[5] for r in records)
            and x["moves"]==sum(r[1] in (1,2,3) for r in records)
            and isclose(x["effort"],sum(r[6] for r in records),abs_tol=1e-13),"window charge")


def trajectory(seed,scene,arm,steps=STEPS):
    require(arm in ARMS,"unknown policy")
    stream=seed+200
    a=(Individual218(714,stream=stream) if arm==MAIN else Schedule(arm,stream))
    w=World217(seed,scene)
    total=charge=0.
    severe=hits=moves=0
    ledger=Budget()
    activations=deque(maxlen=32)
    actions=bytearray()
    records=[]
    failures=[]
    windows=[]
    with record_calls() as seen:
        for n in range(1,steps+1):
            o,d,rates,prior=w.public,w.gaps,w.rates,a.provisional
            seen.clear()
            cmd=a.decide(o,d)
            actions.append(cmd)
            static_checks(a,a.last,cmd,o,prior)
            check_six(a,o,cmd,n,seen,ledger.counts)
            tokens=ledger.track(a,o,cmd,n)
            started=int(a._view["started"])
            activations.append(started)
            ledger.counts["peak_checks"]=max(ledger.counts["peak_checks"],sum(activations))
            ledger.counts["launch"]+=started
            require(sum(activations)<=4,"over budget")
            if arm!=MAIN and a.delay_window and a.delay_window["start"]==n:
                require(failures and failures[-1]==n-1 and a.delay_window["origin"]==o.site,
                        "not a fresh post-failure offer")
            receipt=w.step(cmd,tokens)
            gap,high=check_fee(o,d,rates,cmd,tokens,receipt,n)
            hit=any(receipt.intake)
            complete=hit or a.last["kind"]=="trial"
            if complete and not hit:
                failures.append(n)
            verified=a.checked217
            a.receive(receipt)
            require(complete==(a._judgment217 is not None),"closure mismatch")
            records.append((o.site,cmd,complete,hit,gap,high,receipt.expense[0],started,
                            a.checked217-verified))
            if arm!=MAIN and a.delay_finished:
                x=a.delay_finished
                inspect(x,records[-N:])
                windows.append([x[f] for f in FIELDS])
            total+=gap
            severe+=high
            hits+=hit
            charge+=receipt.expense[0]
            moves+=cmd in (1,2,3)
    require(a.t==w.t==steps and a.checked217+a.cancelled217+bool(a._commit217)==
            ledger.counts["launch"],"commitments")
    if arm!=MAIN:
        require(a.delay_settled==len(windows)==a.delay_plans-bool(a.delay_window) and
                a.delay_started==ledger.counts["launch"] and not a.queries215 and
                len(a.delay_table)<=4,"timing ledger")
    evidence=[[0]*N for _ in range(2)]
    for n in failures:
        if n+N<=steps:
            for row,t in enumerate(exposure(records[n:n+N],records[n-1][0])):
                for h in range(t,N+1):
                    evidence[row][h-1]+=1
    return dict(seed=seed,scene=scene,arm=arm,steps=steps,D=total/steps,high=severe,
                delivered=hits,moves=moves,effort=charge,costs=dict(ledger.counts),
                completed=a.checked217,supplied=a.relieved217,
                failed=len(failures),usable=sum(n+N<=steps for n in failures),evidence=evidence,
                actions=sha256(actions).hexdigest(),windows=windows,
                tail=(None if arm==MAIN or not a.delay_window else
                      [a.delay_window[f] for f in ("start","choice","outcome","verified")]))


def decode(row):
    return [dict(zip(FIELDS,x,strict=True)) for x in row["windows"]]


def validate(row):
    """Reconstruct the contextual choice sequence and every matured credit."""
    a=row["arm"]
    steps=row["steps"]
    c=row["costs"]
    require(0<=row["D"]<=1 and 0<=row["high"]<=steps and row["supplied"]<=
            row["completed"]<=c["launch"] and c["peak_checks"]<=4 and c["peak_paid"]<=2
            and c["peak_reads"]<=10 and sum(c.get(v,0) for v in ("normal","familiar","direct"))==steps,
            "trajectory limits")
    yes,hit=row["evidence"]
    require(len(yes)==len(hit)==N and yes[0]==hit[0]==0 and 0<=row["usable"]<=
            row["failed"] and all(0<=x<=y<=row["usable"] for x,y in zip(hit,yes))
            and hit==sorted(hit) and yes==sorted(yes),"physical witness times")
    if a==MAIN:
        require(not row["windows"] and row["tail"] is None,"different scheduler")
        return
    rng=Random("timing218/"+str(row["seed"]+200))
    tab={}
    last=-N
    launches=completions=supplied=0
    for x in decode(row):
        k=x["choice"]
        z=x["outcome"]
        require(last+N<=x["start"]<=steps-N+1 and x["start"]>=3 and 0<=k<=3
                and 2<=x["deadline"]<=6 and 2<=x["first"]<=x["success"]<=N+1
                and 0<=x["high"]<=N and 0<=x["mean_gap"]<=1 and 0<=x["initial"]<=1,
                "bad plan")
        last=x["start"]
        require(z in ("launch","cancel","lost","occupied","skip","quota")
                and ((k==3)==(z=="skip")) and ((k<3 and x["first"]<=k)==(z=="cancel"))
                and (k>0 or z=="launch") and x["served"]<=x["verified"]<=(z=="launch")
                and (not x["local"] or (z=="launch" and k>0))
                and (not x["same_due"] or z=="launch"),"bad disposition")
        launches+=int(z=="launch")
        completions+=x["verified"]
        supplied+=x["served"]
        if a==LEARN:
            key=x["same_initial"],x["urgent"]
            state=tab.setdefault(key,[[0,0.,0.] for _ in OPTIONS])
            m=sum(t[0] for t in state)
            weights=[exp(35*t[2]/(m+16)) for t in state]
            probs=[.10+.60*v/sum(weights) for v in weights]
            u=rng.random()
            require(isclose(x["p"],probs[k],rel_tol=1.e-12) and
                    sum(probs[:k])<=u<sum(probs[:k+1]),"unreproducible draw")
            y=(x["initial"]+.1*x["high_before"])-(x["mean_gap"]+.1*x["high"]/N)
            for j,t in enumerate(state):
                prior=t[1]/(5+t[0])
                t[2]+=prior
                if k==j:
                    t[2]+=(y-prior)/x["p"]
                    t[0]+=1
                    t[1]+=y
        else:
            require(OPTIONS[k]==a and x["p"]==1.,"not fixed delay")
    if row["tail"] is not None:
        start,k,status,verified=row["tail"]
        require(last+N<=start and steps-N+1<start<=steps,"invalid right censoring")
        launches+=int(status=="launch")
        completions+=int(verified)
    require(not c["reads"] and launches==c["launch"] and completions==row["completed"]
            and supplied<=row["supplied"]<=supplied+int(bool(row["tail"] and row["tail"][3])),
            "unbalanced launches")


def window_table(xs):
    hist=Counter(x["outcome"] for x in xs)
    return dict(choices=len(xs),outcomes=dict(hist),same=sum(x["same_due"] for x in xs),
                local=sum(x["local"] for x in xs),verified=sum(x["verified"] for x in xs),
                served=sum(x["served"] for x in xs),
                ontime=sum(x["first"]<=x["deadline"] for x in xs),
                successful_by_deadline=sum(x["success"]<=x["deadline"] for x in xs),
                evidence_delay=fmean(x["first"] for x in xs) if xs else None,
                first_four=sum(x["first"]<=4 for x in xs),
                moves=sum(x["moves"] for x in xs),effort=sum(x["effort"] for x in xs))


def statistics(rows):
    c=Counter()
    for r in rows:
        c.update(r["costs"])
    windows=[x for row in rows for x in decode(row)]
    opportunities=sum(r["usable"] for r in rows)
    covered=[[sum(r["evidence"][j][i] for r in rows) for i in range(N)] for j in range(2)]
    out=dict(D=fmean(r["D"] for r in rows),S=sum(r["high"] for r in rows)/sum(r["steps"] for r in rows),
             attempts=c["launch"],completed=sum(r["completed"] for r in rows),
             supplied=sum(r["supplied"] for r in rows),moves=sum(r["moves"] for r in rows),
             delivered=sum(r["delivered"] for r in rows),paid=c["paid"],reads=c["reads"],
             effort=sum(r["effort"] for r in rows),failed=sum(r["failed"] for r in rows),
             usable=opportunities,evidence_cumulative=covered[0],success_cumulative=covered[1],
             evidence_delay=N+1-sum(covered[0])/opportunities if opportunities else None,
             success_delay=N+1-sum(covered[1])/opportunities if opportunities else None)
    if rows[0]["arm"]!=MAIN:
        out.update(complete_windows=window_table(windows),
                   partial=sum(bool(r["tail"]) for r in rows),
                   plans={name:window_table([x for x in windows if x["choice"]==k])
                          for k,name in enumerate(OPTIONS)})
    return out


def summarize(rows):
    ref=[(k,s,m) for k in SEEDS for s in SCENES for m in ARMS]
    require([(r["seed"],r["scene"],r["arm"]) for r in rows]==ref and
            all(r["steps"]==STEPS for r in rows),"unpaired population")
    for row in rows:
        validate(row)
    means={m:statistics([r for r in rows if r["arm"]==m]) for m in ARMS}
    lookup=dict(zip(ref,rows,strict=True))
    draws=boot_indices(len(SEEDS),2186299)
    comparisons={}
    for m in ARMS[1:]:
        tests={}
        for label,field,scale,tolerance in (("D","D",1,0),("S","high",STEPS,.01)):
            scores=[sum(lookup[k,s,LEARN][field]-lookup[k,s,m][field]
                        for s in SCENES)/(len(SCENES)*scale) for k in SEEDS]
            ci=interval(scores,draws,10)
            tests[label]=dict(mean=fmean(scores),ci=ci,lower=sum(x<0 for x in scores),
                              equal=sum(x==0 for x in scores),
                              passed=ci[1]<0 if not tolerance else ci[1]<=tolerance)
        comparisons[m]=tests
    passed={m:all(q["passed"] for q in block.values()) for m,block in comparisons.items()}
    return dict(steps=len(rows)*STEPS,means=means,tests=comparisons,passed=passed,
                better_than_fixed=all(passed[m] for m in OPTIONS))


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    sources()
    path=args.out/"delay218.json"
    if args.check:
        data=json.loads(path.read_text())
        require(data["plan"]==PLAN and data["fields"]==list(FIELDS) and
                data["results"]==summarize(data["rows"]),"saved statistics")
        print("timing ledger verified",data["results"]["steps"])
        return
    rows=[]
    for k in SEEDS:
        for s in SCENES:
            for m in ARMS:
                row=trajectory(k,s,m)
                validate(row)
                rows.append(row)
        print("timing cohort",k,len(rows),flush=True)
    results=summarize(rows)
    data=dict(plan=PLAN,fields=FIELDS,rows=rows,results=results)
    args.out.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n")
    print("complete",results["steps"],results["passed"])


if __name__=="__main__":
    main()
