"""One fresh decision, same history. Prospective timing, brake and authority forks."""
from collections import defaultdict, namedtuple
from functools import partial
from hashlib import sha256
from statistics import fmean
from unittest.mock import patch
from audit218 import clone
from audit220 import NoWorld
from bench217 import static_checks
from check218 import require
from data219 import jsonline
from extra221 import N,contrast,execute,mean,rate
from mind221 import Individual221
from prev212 import Habitat212
from scenarios221 import FACTOR,SITE,setup,enter,advance

TAG="fork"
SCENARIOS=FACTOR+("near96","pulses")
CONDITIONS=("probe","brake","view")
H=(12,24,32)
COLS=("D","S","focus","others","expense","deliveries","wait","evidence","cross")
Step=namedtuple("Step","command site tokens read target belief paid gaps need value cross")
MISSING=-1


def tick(w,a,period,intervention=None):
    enter(w,period)
    o,d,t=w.public,w.gaps,w.t
    prior,reads=a.provisional,a.queries215
    if intervention=="undamped":
        a.arm="undamped221"
    elif intervention=="plain":
        a.arm="nochange221"
    action=a.decide if type(intervention)!=bool else partial(a.decide,force217=intervention)
    try:
        cmd=NoWorld.call(action,o,d)
    finally:
        a.arm="adaptive221"
    static_checks(a,a.last,cmd,o,prior)
    glance=a.queries215-reads
    tokens=a.last["tokens"]
    launched=a._view["started"]
    target=a.destination
    actual=a.wm.service.get(target)
    job=a._lens221[target][3] if target in a._lens221 else actual[0] if actual else None
    require(len(a.refs)<=4 and glance in (0,1) and (not launched or cmd in (1,2,3)),
            "unexpected intervention cost",t,cmd)
    receipt=advance(w,cmd,tokens,period)
    NoWorld.call(a.receive,receipt)
    need=receipt.intake.index(max(receipt.intake)) if any(receipt.intake) else MISSING
    require(a.t==w.t==t+1,"time drift")
    return Step(cmd,SITE[o.site],tokens,glance,SITE.get(target,MISSING),job,receipt.expense[0],
                receipt.gaps,need,sum(receipt.intake),int(launched))


def opportunities(a):
    """Any decision of the given kind qualifies, regardless of its consequences."""
    report=a._report221
    probe=report["probe"]
    if probe is not None:
        yield "probe",dict(site=SITE[probe["target"]],p=probe["p"],age=probe["age"],
                score=probe["score"],risk=probe["change"],chosen=probe["chosen"],
                novelty=probe["novelty"],distance=probe["distance"])
    brake=report["brake"]
    if brake is not None and brake["before"]!=brake["after"]:
        old=brake["before"]
        # Only a directed, known station can lose rank due to the brake.
        require(old in a._lens221,"not a directed adjustment")
        loss=next(item for item in brake["items"] if item[0]==old)
        yield "brake",dict(site=SITE[old],after=SITE.get(brake["after"],MISSING),
                           risk=loss[2],cut=loss[3])
    for s,(j,alt,p,k,_) in a._lens221.items():
        if j!=k:
            yield "view",dict(site=SITE[s],risk=p,old=j,displayed=k,alternative=alt)
            break


def original(seed,stream,scene):
    w,parts=setup(seed,scene,N)
    a=Individual221(714,stream=stream)
    agenda=defaultdict(dict)
    path=[]
    calendar=[]
    since=-100
    seen=set()
    for period in parts:
        if period.opening is not None:
            since=w.t
            seen=set()
        for _ in range(period.count):
            t=w.t
            peak=w.gaps.index(max(w.gaps))
            path.append(tick(w,a,period))
            calendar.append(period)
            if 0<=t-since<96:
                for label,meta in opportunities(a):
                    if label not in seen:
                        agenda[t][label]=dict(meta,focus=peak,offset=t-since)
                        seen.add(label)
    require(w.t==N,"incomplete trajectory")
    return calendar,path,agenda


def metrics(seq,site,j):
    results=[]
    for n in H:
        part=seq[:n]
        d=fmean(sum(y.gaps)/5. for y in part)
        wait=next((i for i,y in enumerate(part) if y.site==site and y.need>=0),n)
        u=fmean(y.gaps[j] for y in part)
        results.append([d,sum(max(y.gaps)>=.75 for y in part)/n,u,(5*d-u)/4.,
                     sum(y.paid for y in part),sum(y.need>=0 for y in part),
                     wait,int(wait<n),sum(y.cross for y in part)])
    return results


def checked(prefix,path):
    seq=prefix+path
    for i in range(len(prefix),len(seq)):
        window=seq[max(i-31,0):i+1]
        require(sum(x.command==6 for x in window)<=2 and sum(x.read for x in window)<=10
                and sum(x.cross for x in window)<=4,"over budget during fork",i)


def one(a,w,calendar,path,t,label,meta,inspect=False):
    left=path[t:t+32]
    if label=="probe":
        change=not meta["chosen"]
    elif label=="brake":
        change="undamped"
    else:
        change="plain"
    shadow,other,_=clone(a,w,None)
    right=[]
    for i in range(t,t+32):
        right.append(tick(other,shadow,calendar[i],change if i==t else None))
        if i==t and label=="probe":
            offer=shadow._report221["probe"]
            require(offer and offer["chosen"]==change and SITE[offer["target"]]==meta["site"]
                    and offer["p"]==meta["p"] and offer["score"]==meta["score"],
                    "different invitation before intervention")
        if i==t and label=="brake":
            require(shadow._report221["brake"] and
                    shadow._report221["brake"]["before"]==shadow._report221["brake"]["after"],
                    "brake not disabled")
        if i==t and label=="view":
            require(not shadow._lens221 and not shadow._report221["probe"],"view not disabled")
    if label=="probe" and not meta["chosen"]:
        left,right=right,left
    require(a.t==w.t==t and shadow.t==other.t==t+32 and len(left)==len(right)==32,
            "fork time or writeback")
    for x in (left,right):
        checked(path[max(0,t-31):t],x)
    truth=calendar[t].law
    def disposition(first):
        if first.target<0 or first.belief is None:
            return None
        from prev212 import SITES212
        return first.belief==truth[SITES212[first.target]][0]
    result=dict(t=t+1,kind=label,meta=meta,
                commands=[q[0].command for q in (left,right)],
                targets=[q[0].target for q in (left,right)],
                correct=[disposition(q[0]) for q in (left,right)],
                begins=[q[0].site for q in (left,right)],
                first_change=next((i+1 for i,(u,v) in enumerate(zip(left,right))
                                  if u.command!=v.command),None),
                pair=[metrics(q,meta["site"],meta["focus"]) for q in (left,right)],
                digest=sha256(jsonline([left,right]).encode()).hexdigest())
    if inspect:
        result.update(start=w.gaps,trajectories=[left,right])
    return result


def trial(seed,stream,scene,inspect=None):
    with patch.object(Habitat212,"__getattribute__",NoWorld.read):
        calendar,path,agenda=original(seed,stream,scene)
        w,_=setup(seed,scene,N)
        a=Individual221(714,stream=stream)
        records=[]
        for t,period in enumerate(calendar):
            if t in agenda:
                for label,meta in agenda[t].items():
                    if inspect:
                        if inspect==(t+1,label):
                            return one(a,w,calendar,path,t,label,meta,True)
                    else:
                        records.append(one(a,w,calendar,path,t,label,meta))
            natural=tick(w,a,period)
            require(natural==path[t],"natural branch altered",t)
            if t in agenda:
                for label,meta in opportunities(a):
                    if label in agenda[t]:
                        require(all(agenda[t][label][k]==v for k,v in meta.items()),
                                "changed invitation in replay",t)
        require(inspect is None and w.t==N,"unobserved time")
        return dict(events=records,natural=sha256(jsonline(path).encode()).hexdigest())


def run(seed,stream):
    trials={s:trial(seed,stream,s) for s in SCENARIOS}
    actions=2*N*len(trials)+32*sum(len(x["events"]) for x in trials.values())
    return dict(actions=actions,scenes=trials)


def summary(all_records,kind):
    paired=[]
    ids=[]
    examples=[]
    for row in all_records:
        sample=[]
        for scene,body in row["scenes"].items():
            for e in body["events"]:
                if e["kind"]!=kind:
                    continue
                sample.append(e)
                delta=e["pair"][0][0][0]-e["pair"][1][0][0]
                examples.append(dict(delta=delta,seed=row["seed"],scene=scene,t=e["t"],kind=kind,
                                     digest=e["digest"]))
        if sample:
            paired.append(sample)
            ids.append(row["seed"])
    if not paired:
        return dict(n=0,opportunities=0)
    outcomes={}
    for h,n in enumerate(H):
        outcomes[n]={}
        for col,k in enumerate(COLS):
            arms=[[fmean(e["pair"][j][h][col] for e in subjects) for subjects in paired]
                        for j in (0,1)]
            differences=[fmean(e["pair"][0][h][col]-e["pair"][1][h][col] for e in events)
                                for events in paired]
            if k in ("D","S"):
                test=contrast(TAG,differences,18)
            else:
                test=dict(mean=fmean(differences))
            outcomes[n][k]=dict(on=fmean(arms[0]),off=fmean(arms[1]),difference=test)
    rows=[v for items in paired for v in items]
    exact=[e for e in rows if None not in e["correct"]]
    return dict(n=len(paired),subjects=ids,opportunities=len(rows),estimates=outcomes,
            changed_action=sum(e["commands"][0]!=e["commands"][1] for e in rows),
            changed_target=sum(e["targets"][0]!=e["targets"][1] for e in rows),
            changed_within_32=sum(e["first_change"] is not None for e in rows),
            both_predict=len(exact),target_correct=[mean(e["correct"][j] for e in exact) for j in (0,1)],
            best=min(examples,key=lambda v:v["delta"]),worst=max(examples,key=lambda v:v["delta"]))


def aggregate(rows):
    return dict(natural_steps=len(rows)*N*len(SCENARIOS),
            relevant={kind:summary(rows,kind) for kind in CONDITIONS},
            probes_by_scene={s:sum(e["kind"]=="probe" for r in rows for e in r["scenes"][s]["events"])
                             for s in SCENARIOS})


def demo():
    for scene in ("wide48","single12","pulses"):
        part=trial(32100078,962736,scene)
        print(scene,part["natural"],{k:sum(e["kind"]==k for e in part["events"]) for k in CONDITIONS},
              flush=True)


if __name__=="__main__":
    execute(TAG,run,aggregate,demo)

