"""Public-data test for Alpha 238. Run with Python 3.12, no packages needed.

--verify        Check published aggregate statistics, certificates and decisions.
--refit         Repeat all fits and value iteration from anonymous aggregates.
--raw DIR       Rebuild from the 447 public archives. Add --write on first build.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from gzip import GzipFile
from hashlib import sha256
from io import BytesIO
from itertools import groupby
from math import comb, fsum
from pathlib import Path
import json

import model238 as m
from source238 import BASE, SIZES, schedule, people, require

FILES=("plan238.md","sources238.json","source238.py","model238.py","assay238.py",
       "independent238.py","test_people238.py")
LOCK=BASE/"lock238.json"
EVIDENCE=BASE/"aggregates238.json.gz"
REPORT=BASE/"results238.json"
Q=10**9
FAMILY=32
TESTS=("horizon","refresh",*m.TESTED)
PANEL={**SIZES,5:107}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def contract():
    return dict(files={k:digest(BASE/k) for k in FILES},panels=PANEL,
                tests=TESTS,multiplicity=FAMILY,resolution=Q,fit="E1")


def blob(obj,pretty=True):
    return (json.dumps(obj,allow_nan=False,ensure_ascii=False,sort_keys=True,
        separators=(",",": ") if pretty else (",",":"),indent=2 if pretty else None)
        +"\n").encode("utf8")


def packed(obj):
    out=BytesIO()
    with GzipFile(filename="",fileobj=out,mode="wb",mtime=0) as fp:
        fp.write(blob(obj,False))
    return out.getvalue()


def check_lock():
    require(LOCK.read_bytes()==blob(contract()),"sealed design has changed")


def write_new(file,payload):
    if not file.exists():
        with file.open("xb") as fp:
            fp.write(payload)
    require(file.read_bytes()==payload, "existing result differs: "+file.name)


def sufficient(group):
    """No person keys, per-person trajectories or response times are archived.

    n_x are counts of decision states, not a list of their outcomes. X^T y
    provides the other term in the conditional log likelihood. The aggregated
    maxima/count histogram is sufficient for the latent comparator.
    """
    counts=Counter()
    yes=Counter()
    sequences=Counter()
    earned=0
    for subject in group:
        for trial in subject:
            histories=[]
            clicks=0
            earned+=sum(r for _,r in trial)
            for st,choice in m.stepwise(trial):
                counts[st]+=1
                if choice:
                    yes[st]+=1
                    clicks+=1
                histories.append(st[2])
            sequences[tuple(histories),clicks]+=1
    active=sorted(yes.items())
    target=[fsum(n*m.terms(st)[i] for st,n in active) for i in range(len(m.ALL))]
    return dict(counts=counts,positive=target,sequences=sequences,earned=earned)


def compact(data):
    return dict(counts=[[*k,v] for k,v in sorted(data["counts"].items())],
                positive=data["positive"],
                sequences=[[*s,k,v] for (s,k),v in sorted(data["sequences"].items())],
                earned=data["earned"])


def expand(stored,k):
    c={tuple(x[:-1]):x[-1] for x in stored["counts"]}
    s={(tuple(x[:-2]),x[-2]):x[-1] for x in stored["sequences"]}
    y=stored["positive"]
    n=PANEL[k]*schedule(k)
    require(len(c)==len(stored["counts"]) and len(s)==len(stored["sequences"]),
            "nonunique state")
    require(sum(c.values())==n*13//2 and sum(s.values())==n,"group size")
    require(all(type(v) is int and v>0 for v in (*c.values(),*s.values())),"count type")
    require(len(y)==len(m.ALL) and y[0]==sum(j*b for (_,j),b in s.items()),"success total")
    known=Counter()
    ordered=Counter()
    for state,num in c.items():
        m.terms(state)
        known[state[:3]]+=num
    for (seq,j),num in s.items():
        require(0<=j<=len(seq) and tuple(sorted(seq))==seq,"score sequence")
        for i,r in enumerate(seq):
            ordered[(len(seq)+1,len(seq)-i,r)]+=num
    require(known==ordered,"two exposure summaries disagree")
    return dict(counts=c,positive=y,sequences=s,earned=stored["earned"])


def matched(person,block=False,exclude_ties=False):
    """Within observer, long minus short. No new record minus strict record."""
    grids=({},{})
    for i,trial in enumerate(person):
        cut=int(block and 2*i>=len(person))
        for (d,n,score,j,l,z,w),choice in m.stepwise(trial):
            if n==d-1 and d in (5,6,9,10):
                grid,key,side=grids[0],score,int(d>=9)
            elif l==1 and not (exclude_ties and w>z):
                grid,key,side=grids[1],(d,n,score,j),1-z
            else:
                continue
            stats=grid.setdefault((cut,key),[[0,0],[0,0]])[side]
            stats[choice]+=1
    for grid in grids:
        contrast=count=0
        for (n00,n01),(n10,n11) in grid.values():
            contrast+=n11*n00-n01*n10
            count+=(n00+n01)*(n10+n11)
        yield contrast/count if count else None, count


def personal(person,lookup):
    loss=defaultdict(list)
    total=0
    for trial in person:
        # Each component comes from the same pre-decision latent distribution.
        logw=[m.log(w) for _,w in m.MIX]
        for st,choice in m.stepwise(trial):
            total+=1
            scores,conditional=lookup[st]
            for key,a in scores.items():
                loss[key].append(a[choice])
            w1=[w-ell[choice] for w,ell in zip(logw,conditional,strict=True)]
            v=m.logsum(w1)
            loss["latent"].append(-v)
            logw=[x-v for x in w1]
    return {key:fsum(a)/total for key,a in loss.items()}


def prediction_map(states,beta):
    out={}
    a,s=beta["latent"]
    for st in states:
        pred={key:m.linear(beta,key,st) for key in m.MODELS}
        def logloss(v):
            return (m.softplus(v),m.softplus(-v))
        scores={key:logloss(v) for key,v in pred.items()}
        forecast=[logloss(a*pred["static"]+k*s) for k,_ in m.MIX]
        out[st]=scores,forecast
    return out


def sensitivity(group):
    samples=[[],[],[]]
    for person in group:
        fixed=list(matched(person,block=True))
        no_ties=list(matched(person,exclude_ties=True))[1]
        for bucket,(diff,_) in zip(samples,(*fixed,no_ties),strict=True):
            if diff is not None:
                bucket.append(round(diff*Q))
    return {name:sorted(v) for name,v in zip(
            ("early_late_horizon","early_late_refresh","without_ties"),samples,strict=True)}


def contrasts(group,data,beta):
    forecast=prediction_map(data["counts"],beta)
    evidence={test:[] for test in TESTS}
    pairs=Counter()
    scored=defaultdict(list)
    for person in group:
        for test,(dy,n) in zip(TESTS[:2],matched(person),strict=True):
            pairs[test]+=n
            if dy is not None:
                evidence[test].append(round(Q*dy))
        estimates=personal(person,forecast)
        for key,ll in estimates.items():
            scored[key].append(ll)
        for test in m.TESTED:
            evidence[test].append(round(Q*(estimates[test]-estimates["candidate"])))
    expected=m.loss_summary(data,beta)
    for name,r in expected.items():
        require(abs(r-fsum(scored[name])/len(group))<2.e-10,"causal sequence accounting")
    return dict(pairs=dict(pairs),deltas={t:sorted(v) for t,v in evidence.items()})


def interval(dx,npart):
    """Bonferroni sign interval for a shared median, no Gaussian assumptions."""
    n=len(dx)
    require(all(type(i) is int for i in dx) and dx==sorted(dx) and n<=npart,"rank table")
    rank=0
    tail=0
    for i in range(n):
        tail+=comb(n,i)
        if 40*FAMILY*tail>2**n:
            break
        rank=i+1
    edges=[(dx[rank-1]-.5)/Q,(dx[-rank]+.5)/Q] if rank else [None,None]
    ave=sum(dx)/(n*Q) if n else None
    verdict="uncertain"
    if rank and 2*n>=npart:
        if edges[0]>0 and ave>.5/Q:
            verdict="support"
        if edges[1]<0 and ave<-.5/Q:
            verdict="opposite"
    median=(dx[(n-1)//2]+dx[n//2])/(2*Q) if n else None
    return dict(n=n,total=npart,mean=ave,median=median,rank=rank,interval=edges,
              positive=sum(x>0 for x in dx),negative=sum(x<0 for x in dx),
              zero=dx.count(0),verdict=verdict)


def collect(root):
    panels={}
    for k,chunk in groupby(people(root),key=lambda r:r[0]):
        subjects=[r[1] for r in chunk]
        require(len(subjects)==PANEL[k],"people")
        data=sufficient(subjects)
        evidence=compact(data)
        if k==1:
            beta,_=m.fit_all(data)
        else:
            evidence.update(contrasts(subjects,data,beta))
            evidence["sensitivity"]=sensitivity(subjects)
            if k==5:
                # Protocol-preserving sensitivity. Retain only verdicts.
                restored=subjects+[subjects[51]]
                obs=contrasts(restored,sufficient(restored),beta)
                evidence["including_repeat"]={k:interval(d,len(restored))["verdict"]
                                              for k,d in obs["deltas"].items()}
        panels["E"+str(k)]=evidence
    return panels,beta


def fitted(data,beta):
    for name in m.MODELS:
        rows,z=m.design(name,data["counts"],data["positive"])
        grad,hess=m.derivatives(rows,z,beta[name])
        require(max(map(abs,grad))<1.e-6,"gradient failed")
        m.solve(hess,grad)
    loss,a,s=min((m.mix_loss(data["sequences"],data["positive"],beta,a,s),a,s)
                 for a,s in m.GRID)
    require([a,s]==beta["latent"],"wrong mixture hyperparameters")
    return loss


def results(arch,beta,refit=False):
    require(set(arch)=={f"E{i}" for i in PANEL},"cohorts")
    grouped={}
    decisions=defaultdict(list)
    for k,n in PANEL.items():
        label=f"E{k}"
        row=arch[label]
        data=expand(row,k)
        if k==1:
            objective=fitted(data,beta)
            if refit:
                learned,_=m.fit_all(data)
                for name,b in learned.items():
                    require(max(abs(x-y) for x,y in zip(beta[name],b,strict=True))<1.e-8,
                            "coefficient mismatch")
        scores=m.loss_summary(data,beta)
        reps=n*schedule(k)
        group=grouped[label]=dict(people=n,cities=reps,decisions=sum(data["counts"].values()),
            observed_points_per_city=data["earned"]/(10*reps),losses=scores)
        if k>1:
            require(set(row["deltas"])==set(TESTS),"contrasts")
            group["pairs"]=row["pairs"]
            group["sensitivity"]={k:dict(n=len(v),mean=sum(v)/(len(v)*Q) if v else None)
                                  for k,v in row["sensitivity"].items()}
            group["contrasts"]={}
            for name in TESTS:
                report=interval(row["deltas"][name],n)
                if name in m.TESTED:
                    require(report["n"]==n and
                            abs(scores[name]-scores["candidate"]-report["mean"])<.501/Q,
                            "individual average not equal to aggregate loss")
                group["contrasts"][name]=report
                decisions[name].append(report["verdict"])
    decision={t:("support" if vals==["support"]*4 else
                 "opposite" if vals==["opposite"]*4 else "uncertain")
              for t,vals in decisions.items()}
    return dict(inputs=digest(LOCK),evidence=digest(EVIDENCE),cohorts=grouped,parameters=beta,
                mixture_objective=objective,points=m.reward_summary(beta),replication=decision,
                necessary=all(decision[t]=="support" for t in m.TESTED),
                e5_with_duplicate=arch["E5"]["including_repeat"])


def main():
    cli=ArgumentParser(description=__doc__)
    choice=cli.add_mutually_exclusive_group(required=True)
    choice.add_argument("--seal",action="store_true")
    choice.add_argument("--verify",action="store_true")
    choice.add_argument("--refit",action="store_true")
    choice.add_argument("--raw",type=Path)
    cli.add_argument("--write",action="store_true")
    opt=cli.parse_args()
    require(not opt.write or opt.raw,"--write requires --raw")
    if opt.seal:
        write_new(LOCK,blob(contract()))
        print("Human protocol",digest(LOCK))
        return
    check_lock()
    if opt.raw:
        evidence,beta=collect(opt.raw)
        if opt.write:
            write_new(EVIDENCE,packed(evidence))
    else:
        beta=json.loads(REPORT.read_bytes())["parameters"]
    with GzipFile(EVIDENCE,mode="rb") as stream:
        saved=json.load(stream)
    if opt.raw:
        require(saved==evidence,"raw and published statistics differ")
    output=results(saved,beta,refit=opt.refit)
    if opt.write:
        write_new(REPORT,blob(output))
    require(json.loads(REPORT.read_bytes())==output,"report readback")
    print("Alpha 238",digest(REPORT),output["replication"],"full model:",output["necessary"])


if __name__=="__main__":
    main()
