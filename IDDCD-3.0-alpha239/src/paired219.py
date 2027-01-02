"""Do earlier evidence, different actions and net relief coincide?

Both branches exist only here in the evaluator. Archive every offered history,
including failures, neutral trials and the right-censored tail.
"""
from argparse import ArgumentParser
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
from math import fsum,isclose
from pathlib import Path
from random import Random
from statistics import fmean

from bench217 import static_checks,check_cost,check
from bench219 import draws,bounds,INDEX
from check218 import calendar,physical
from data219 import HERE,save_rows,load_rows,save_json,jsonline
from mind219 import Individual219,chance
from predict219 import prior
from scenes217 import World217,SCENES

SEEDS=tuple(range(2192000,2192064))
STEPS=1536
H=12
TAG="paired219"
LABELS=("clear","local","global","unknown")

def jobs():
    rng=Random(2199513)
    return [(k,s,rng.getrandbits(64)) for k in SEEDS for s in SCENES]

def near(a,b):
    check(isclose(a,b,rel_tol=0.,abs_tol=5e-13),"difference",a,b)

def tick(a,w,force=None):
    o,d,rates,old=w.public,w.gaps,w.rates,a.provisional
    read=a.queries215
    cmd=a.decide(o,d,force217=force)
    static_checks(a,a.last,cmd,o,old)
    tokens=a.last["tokens"]
    v=a._view["offer"]
    vote=0 if v is None else 1+int(v["kind"]=="cross")+2*int(v["chosen"])
    read=a.queries215-read
    check(0<=tokens<=256 and read==int(vote==3) and
          (vote!=4 or cmd in (1,2,3)),"physical commitment")
    r=w.step(cmd,tokens)
    check_cost(o,d,rates,cmd,tokens,r)
    a.receive(r)
    label=a.scope217.report(a.t,r.site)["label"]
    check(bool(a._judgment217)==(any(r.intake) or a.last["kind"]=="trial"),"completion")
    packed=cmd+8*tokens+4096*vote+32768*LABELS.index(label)
    return (packed,r.gaps,INDEX[r.site],r.intake,tuple(r.expense),bool(a._judgment217))

def forecast(a):
    v=a._choice219
    if not v:
        return None
    z=a._choice218
    pick=dict(v)
    pick["target"]=INDEX[v["target"]]
    pick["options"]=[dict(q,target=INDEX[q["target"]]) for q in v["options"]]
    pick.update(h=z["deadline"],origin=INDEX[z["origin"]],
                normal=INDEX.get(z["ordinary"]),skip_due=z["due"],
                check_due=z["due"]+z["due_gain"],risk=z["uncertainty"],
                predicted_cost=z["opportunity"],initial=a._view["offer"]["initial"])
    return pick

def branch(a,w,decision,force):
    path=[tick(a,w,force)]
    check(forecast(a)==dict(decision,chosen=force),"force changed a forecast")
    path.extend(tick(a,w) for _ in range(H-1))
    label=a.feedback219.last
    check(label and label["start"]==decision["start"] and label["chosen"]==force,
          "missed 12-step label")
    return path,label["score"]

def simulate(task,steps=STEPS):
    k,scene,stream=task
    a=Individual219(714,stream=stream)
    w=World217(k,scene)
    events=[]; pending=deque(); actual=[]; short=deque(maxlen=H)
    for t in range(1,steps+1):
        eligible=(a._recent217==(t-1,w.site) and w.public.ready and t>a.timing218.until
                  and t+H-1<=steps)
        if eligible:
            source=deepcopy((a,w),{id(a.port.bank):a.port.bank})
        result=tick(a,w)
        actual.append(result[0]); short.append(result)
        if a._choice219 is not None:
            v=forecast(a)
            event=dict(pre=v)
            events.append(event)
            if t+H-1<=steps:
                check(eligible,"missed prestate")
                twin=deepcopy(source,{id(a.port.bank):a.port.bank})
                no,g0=branch(*source,v,False)
                yes,g1=branch(*twin,v,True)
                event.update(no=[r[0] for r in no],yes=[r[0] for r in yes],
                             scores=[g0,g1])
                pending.append((t,yes if v["chosen"] else no))
        if pending and pending[0][0]==t-H+1:
            n,path=pending.popleft()
            check(list(short)==path and a.feedback219.last["start"]==n,
                  "factual branch changed",k,scene,n)
    check(not pending and a.progress219()["invited"]==len(events),"incomplete population")
    return dict(seed=k,scene=scene,stream=stream,history=actual,events=events,
                actual_digest=sha256(jsonline(actual).encode()).hexdigest())

def decode(x):
    return x&7,(x>>3)&511,(x>>12)&7,x>>15

def reconstruct(start,ticks,rows,offset,initial=()):
    """Replay with independent integer-indexed world laws, not the controller."""
    state=start
    trail=[]
    old=[decode(x) for x in initial[-31:]]
    for j,packed in enumerate(rows):
        cmd,tokens,vote,label=decode(packed)
        check(0<=label<4 and 0<=vote<=4 and (vote!=4 or cmd in (1,2,3)),"encoded event")
        site=state[0]
        i=offset+j
        state,D,S,hit,end,fee,y,c=physical(state,ticks[i],i,cmd,tokens)
        old.append((cmd,tokens,vote,label))
        check(sum(e[0]==6 for e in old)<=2 and sum(e[2]==3 for e in old)<=10 and
              sum(e[2]==4 for e in old)<=4 and sum(e[2] in (2,4) for e in old[-6:])<=1,
              "crossed rolling allowance",i)
        if len(old)>=32:
            old.pop(0)
        trail.append((state,D,S,site,cmd,vote,label,hit,end,y,fee))
    return trail

def outcome(part,h,anchor):
    first=next((j+1 for j,v in enumerate(part[:6]) if v[3]!=part[0][3] and v[8]),7)
    served=next((j+1 for j,v in enumerate(part[:6]) if v[3]!=part[0][3] and v[7]),7)
    need=tuple(fmean(x[0][1][i] for x in part) for i in range(5))
    return dict(actions="".join(str(v[4]) for v in part),sites=[v[3] for v in part],
                arrival=first,provided=served,judgment=LABELS[part[h-1][6]],
                actions2=tuple((v[3],v[4]) for v in part[1:]),
                services=tuple((j,x[3]) for j,x in enumerate(part) if x[4] in (4,5)),
                fulfilled=tuple((j,x[3]) for j,x in enumerate(part) if x[7]),
                D=fmean(v[1] for v in part),S=fmean(v[2] for v in part),need=need,
                focus=need[anchor],fee=fsum(v[10] for v in part))

def check_online(v,tables):
    """Reconstruct inference-time calibration solely from previously chosen returns."""
    from mind219 import SCHEDULE,STRENGTH,FADE
    key=tuple(v["stratum"])
    m,total=tables.get(key,(0.,0.))
    near(v["mass"],m)
    u=v["p_change"]*max(-.012,min(.012,total/(m+STRENGTH)))
    near(v["correction"],u)
    near(v["gain"],v["raw"]+u)
    near(v["m0"],v["mid"]-.5*v["raw"])
    near(v["m1"],v["mid"]+.5*v["raw"])
    score=v["gain"]+SCHEDULE[1]*(.20*v["severe"]+.10*v["focus"])
    near(v["score"],score)
    near(v["p"],chance(score,v["p_change"],SCHEDULE))
    near(v["p0"],chance(score-u,v["p_change"],SCHEDULE))
    near(v["prior_constant"],prior()["constant"])
    near(v["prior_same"],prior()["same"][int(v["target"]==v["normal"])])
    options=v["options"]
    i=v["index"]
    check(v["count"]==len(options) and 0<=i<len(options)<=2 and
          i==max(range(len(options)),key=lambda k:options[k]["score"]) and
          all(v[k]==val for k,val in options[i].items()),"target selection")
    check(0<=v["p_change"]<=1 and .1<=v["p"]<=.9 and 2<=v["h"]<=6,
          "invalid forecast")

def recheck_label(steps,end):
    """Separate reconstruction of Scope217's vote from service results only."""
    from math import exp
    latest={}
    for i,x in enumerate(steps[-18:]):
        if x[8]:
            latest[x[3]]=(end-min(18,len(steps))+i+1,not x[7])
    hits=[n for n,failed in latest.values() if not failed]
    misses=[n for n,failed in latest.values() if failed]
    if not misses:
        return "clear" if hits else "unknown"
    anchor=max(misses)
    last=max(hits,default=-1)
    z=0.
    for n,failed in latest.values():
        if n==anchor or (failed and n<last):
            continue
        z+=2**(-(end-n)/11.)*(1.47 if failed else -1.96 if n>anchor else -.55)
    g=1./(1.+exp(-max(-2.75,min(2.75,z))))
    return "global" if g>=.72 else "local" if g<=.32 else "unknown"

def cases(row,steps=STEPS):
    from mind219 import FADE
    history=row["history"]
    check(len(history)==steps and sha256(jsonline(history).encode()).hexdigest()==row["actual_digest"],
          "factual digest")
    state,ticks=calendar(row["seed"],row["scene"],steps)
    trial=reconstruct(state,ticks,history,0)
    events=row["events"]
    check([i+1 for i,r in enumerate(trial) if r[5] in (2,4)]==
          [event["pre"]["start"] for event in events],"missing or extra opportunity")
    rng=Random("IDDCD217/benefit/"+str(row["stream"]))
    draws={i+1:rng.random() for i,x in enumerate(trial) if x[5]}
    tables={}; due=deque(); batch=[]
    for item in events:
        v=item["pre"]
        start=v["start"]; i=start-1
        while due and due[0][0]<start:
            _,key,error=due.popleft()
            mass,total=tables.get(key,(0.,0.))
            tables[key]=(FADE*mass+1.,FADE*total+error)
        check_online(v,tables)
        check(i>0 and trial[i-1][8] and not trial[i-1][7] and
              trial[i][3]==trial[i-1][3]==v["origin"] and v["target"]!=v["origin"] and
              (trial[i][5]==4)==v["chosen"]==(draws[start]<v["p"]),"wrong assignment")
        root=trial[i-1][0]
        near(v["initial"],sum(root[1])/5)
        if i+H>steps:
            check(set(item)=={"pre"},"right censoring")
            continue
        focal=max(range(5),key=root[1].__getitem__)
        h=v["h"]
        arms=[]
        for b,name in enumerate(("no","yes")):
            path=item[name]
            check(len(path)==H and decode(path[0])[2]==2+2*b,"assignment drift")
            if b==int(v["chosen"]):
                check(path==history[i:i+H],"wrong factual branch")
            branch_trace=reconstruct(root,ticks,path,i,history[max(i-31,0):i])
            out=outcome(branch_trace,h,focal)
            score=v["m1"]-v["m0"]+(v["initial"]-out["D"]-v["m"+str(b)])/(v["p"] if b else v["p"]-1.)
            near(score,item["scores"][b])
            before=trial[max(0,i-18):i]+branch_trace[:h]
            check(out["judgment"]==recheck_label(before,i+h),"scope at deadline")
            arms.append(out)
        no,yes=arms
        gain=no["D"]-yes["D"]
        score=item["scores"][int(v["chosen"])]
        near((1-v["p"])*item["scores"][0]+v["p"]*item["scores"][1],gain)
        due.append((start+H-1,tuple(v["stratum"]),score-v["raw"]))
        changed=int(yes["actions"][1:]!=no["actions"][1:])
        sooner=yes["arrival"]<no["arrival"]
        blocked=ticks[i+h-1][3]
        truth="global" if len(blocked)==20 else "local" if blocked else "clear"
        batch.append(dict(seed=row["seed"],scene=row["scene"],start=start,pre=v,
                c=changed,yes=yes,no=no,G=gain,score=score,first=yes["actions"][0]!=no["actions"][0],
                sooner=sooner,anchor=focal,initial=root[1],correct=truth,
                success=yes["provided"]<no["provided"],due=int(yes["arrival"]<=h)-int(no["arrival"]<=h),
                focus=no["focus"]-yes["focus"],severe=no["S"]-yes["S"]))
    rate=fmean(r["pre"]["p"] for r in batch) if batch else 0.
    for r in batch:
        v=r["pre"]; c=r["c"]; g=r["G"]
        brier=(c-v["p_change"])**2
        mse=(g-v["gain"])**2
        r["tests"]=dict(change_constant=(c-v["prior_constant"])**2-brier,
                    change_route=(c-v["prior_same"])**2-brier,need_null=g*g-mse,
                    need_time=(g-v["legacy_prior"])**2-mse,due=r["due"],gain=g,
                    timing=(v["p"]-rate)*g,correction=(v["p"]-v["p0"])*g)
    return batch

def describe(batch):
    if not batch:
        return dict(n=0)
    n=len(batch)
    def mean(fn):
        return fmean(fn(x) for x in batch)
    def count(fn):
        return sum(int(fn(x)) for x in batch)
    def sq(key,measure="c"):
        return mean(lambda r:(r["pre"][key]-r[measure])**2)
    earlier=[r for r in batch if r["sooner"]]
    related=[r for r in batch if r["scene"] in ("outage","patch")]
    raw=dict(n=n,chosen=count(lambda r:r["pre"]["chosen"]),predicted=mean(lambda r:r["pre"]["p_change"]),
        changed=count(lambda r:r["c"]),changed_first=count(lambda r:r["first"]),
        changed_any=count(lambda r:r["first"] or r["c"]),
        site_action_changed=count(lambda r:r["yes"]["actions2"]!=r["no"]["actions2"]),
        service_changed=count(lambda r:r["yes"]["services"]!=r["no"]["services"]),
        received_changed=count(lambda r:r["yes"]["fulfilled"]!=r["no"]["fulfilled"]),
        due_yes=count(lambda r:r["yes"]["arrival"]<=r["pre"]["h"]),
        due_no=count(lambda r:r["no"]["arrival"]<=r["pre"]["h"]),
        earlier=len(earlier),earlier_loss=sum(r["G"]<0 for r in earlier),
        earlier_harm=sum(r["G"]<-.01 for r in earlier),
        earlier_gain=sum(r["G"]>.01 for r in earlier),
        earlier_and_change=sum(r["c"] for r in earlier),
        earlier_change_gain=sum(r["c"] and r["G"]>.01 for r in earlier),
        earlier_change_harm=sum(r["c"] and r["G"]<-.01 for r in earlier),
        service_earlier=count(lambda r:r["success"]),
        p=mean(lambda r:r["pre"]["p"]),p0=mean(lambda r:r["pre"]["p0"]),
        selected_alt=count(lambda r:r["pre"]["index"]),multiple=count(lambda r:r["pre"]["count"]==2),
        changed_gain=count(lambda r:r["c"] and r["G"]>.01),
        changed_harm=count(lambda r:r["c"] and r["G"]<-.01),
        predicted_gain=mean(lambda r:r["pre"]["gain"]),gain=mean(lambda r:r["G"]),
        gamma=mean(lambda r:r["score"]),severe=mean(lambda r:r["severe"]),
        focus=mean(lambda r:r["focus"]),mean_up_focus_harmed=count(lambda r:r["G"]>.01 and r["focus"]<-.01),
        gain_by_need=[mean(lambda r:r["no"]["need"][j]-r["yes"]["need"][j]) for j in range(5)],
        yes_D=mean(lambda r:r["yes"]["D"]),no_D=mean(lambda r:r["no"]["D"]),
        lower=count(lambda r:r["G"]>0.),higher=count(lambda r:r["G"]<0.),equal=count(lambda r:r["G"]==0.),
        benefit=count(lambda r:r["G"]>.01),harm=count(lambda r:r["G"]<-.01),
        brier=sq("p_change"),constant=sq("prior_constant"),route=sq("prior_same"),
        mse=sq("gain","G"),raw_mse=sq("raw","G"),zero=mean(lambda r:r["G"]**2),
        prior=sq("legacy_prior","G"),scope_n=len(related),
        nominal_value=mean(lambda r:r["G"]*r["pre"]["p"]),
        scope_check=sum(x["yes"]["judgment"]==x["correct"] for x in related),
        scope_skip=sum(x["no"]["judgment"]==x["correct"] for x in related))
    near(raw["gain"],raw["no_D"]-raw["yes_D"])
    near(raw["gain"],fmean(raw["gain_by_need"]))
    return raw

def example(r):
    if r is None:
        return None
    return {k:r[k] for k in ("seed","scene","start","initial","pre","c","G","focus",
                                   "sooner","anchor","severe","yes","no")}

def summarize(rows):
    check([(r["seed"],r["scene"],r["stream"]) for r in rows]==jobs(),"paired population")
    by={(r["seed"],r["scene"]):cases(r) for r in rows}
    trials=[v for group in by.values() for v in group]
    table={s:describe([r for r in trials if s=="all" or r["scene"]==s]) for s in ("all",*SCENES)}
    by_seed=[[r for s in SCENES for r in by[k,s]] for k in SEEDS]
    n=[len(g) for g in by_seed]
    boot=draws(len(n),2199993)
    denom=[sum(n[i] for i in b) for b in boot]
    check(min(denom)>0,"zero random denominator")
    tests={}
    for name in trials[0]["tests"]:
        val=[fsum(r["tests"][name] for r in group) for group in by_seed]
        ci=bounds(val,boot,8,denom)
        tests[name]=dict(mean=fsum(val)/sum(n),interval=ci,passed=ci[0]>0,
                         signs=[sum(v>0 for v in val),sum(v<0 for v in val)])
    check(len(tests)==8,"test family")
    examples={}
    for tag,fn in (("help",lambda v:v["sooner"] and v["c"] and v["G"]>.01),
                   ("harm",lambda v:v["sooner"] and v["c"] and v["G"]<-.01),
                   ("unchanged",lambda v:not v["first"] and not v["c"] and v["G"]==0),
                   ("tradeoff",lambda v:v["G"]>.01 and v["focus"]<-.01)):
        examples[tag]=example(next((v for v in trials if fn(v)),None))
    breakdown={}
    for tag,fn in (("same",lambda z:z["target"]==z["normal"]),("second",lambda z:z["index"]==1),
            ("predict_positive",lambda z:z["gain"]>0),("chosen",lambda z:z["chosen"]),
            ("opportunity",lambda z:z["count"]==2)):
        breakdown[tag]=[describe([r for r in trials if fn(r["pre"])==b]) for b in (False,True)]
    calibration={"change":[describe([r for r in trials if min(4,int(5*r["pre"]["p_change"]))==i])
                            for i in range(5)]}
    for k in ("gain","p"):
        order=sorted(trials,key=lambda x:x["pre"][k])
        perc=[]
        for j in range(5):
            g=order[j*len(order)//5:(j+1)*len(order)//5]
            perc.append(dict(min=g[0]["pre"][k],max=g[-1]["pre"][k],**describe(g)))
        calibration[k]=perc
    return json.loads(jsonline(dict(worlds=len(rows),seeds=len(SEEDS),horizon=H,steps=STEPS,
        main_steps=STEPS*len(rows),branch_steps=len(trials)*2*H,pairs=len(trials),
        censored=sum(len(r["events"]) for r in rows)-len(trials),tests=tests,
        table=table,breakdown=breakdown,calibration=calibration,examples=examples)))

def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--recount",action="store_true")
    opt=p.parse_args()
    raw=opt.out/(TAG+".jsonl.gz")
    path=opt.out/(TAG+".json")
    if opt.recount:
        rows=list(load_rows(raw))
    else:
        rows=[]
        with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
            for i,v in enumerate(pool.map(simulate,jobs()),1):
                rows.append(v)
                if i%5==0:
                    print("pairs",i,len(jobs()),flush=True)
        save_rows(raw,rows)
    summary=summarize(rows)
    if opt.recount:
        check(summary==json.loads(path.read_bytes()),"inconsistent paired study")
    else:
        save_json(path,summary)
    print(summary["pairs"],"completed",summary["censored"],"censored",summary["tests"])
if __name__=="__main__":
    main()
