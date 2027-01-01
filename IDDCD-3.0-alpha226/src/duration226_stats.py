"""Truth join after the blinded forecast replay. Unit of inference = world."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from math import exp, fsum
from statistics import fmean, median
import json

from analysis225 import finalize, frac, inference, resamples
from calendar226 import factors, CUT, END, OUTAGE, BLOCK, EPOCHS, FAMILIES
from check_duration226 import reconstruct
from data219 import HERE, digest
from lab225 import readback, require
import duration226 as lab

FAMILY = {"start":("prior","hard","smooth","half"),
          "later":("prior","solo","hard","smooth","half")}


def times(alarms,events,ticks):
    visits = defaultdict(list)
    for date,s,_,role in events:
        visits[s].append((date,role))
    all_times = {}
    for t,start,_,s,base,_,_,_,_,_,age,*_ in alarms:
        if age:
            continue
        require(start==t and (s,start) not in all_times,"wrong initial clock")
        real = next((h for h in range(1,145) if ticks[t+h-1][2][s]==base),145)
        seen = 145
        last = 0
        for moment,k in visits[s]:
            if moment<=start:
                continue
            if moment>t+144:
                break
            if k==base:
                seen = moment-start
                break
            last = moment-start
        require(real<=seen,"impossible recovery")
        all_times[s,start] = real,seen,last
    return all_times


def corroboration(start,s,base,seen,origin,ticks,confirmation):
    """This diagnostic uses the evaluator's actual onset only after scoring."""
    block,offset = divmod(start-1-CUT,BLOCK)
    if offset<OUTAGE or offset+seen>=BLOCK or seen>144 or origin[s]!=base:
        return
    if ticks[start-1][2][s] == base:
        return
    birth = CUT+block*BLOCK+OUTAGE
    touched = [k for k,v in enumerate(origin) if ticks[birth][2][k]!=v]
    if s not in touched:
        return
    day = start+seen-1
    local = all(ticks[j][2][s]==base for j in range(day,day+12))
    cohort = all(ticks[day][2][r]==origin[r] for r in touched)
    lasting = all(all(ticks[j][2][r]==origin[r] for r in touched)
                  for j in range(day,day+12))
    confirmation[block].append((day,s,local,cohort,lasting))


def predictions(row,when):
    t,b,c,s,base,alt,strong,mixed,yes,no,age,*pred = row
    h = lab.HORIZONS
    require(len(h)==5 and len(pred)==15 and age==t-b,"prediction width")
    terms = (pred[:5],pred[5:10],pred[10:],
             [float(age+j<24) for j in h],
             [exp(-(t-c+j)/24.) for j in h],[.5]*5)
    require(all(all(0<=v<=1 for v in ans) and sorted(ans,reverse=True)==list(ans)
                for ans in terms),"nonmonotone probabilities")
    real,seen,_ = when
    truth = tuple(int(age+j<real) for j in h)
    visible = tuple(int(age+j<seen) for j in h)
    losses = {name:fmean((p-y)**2 for p,y in zip(ans,truth,strict=True))
              for name,ans in zip(lab.SCORES,terms,strict=True)}
    detail = []
    for j,p,y,v in zip(h,terms[0],truth,visible,strict=True):
        detail.append((j,p,y,v))
    return losses,detail


def increment(out,label,values):
    out[label]["n"] += 1
    out[label].update(values)


def score(seed,data,detail,clues,retained,actions,delays,extremes):
    ticks,origin,events,alarms,uses,offers,forks = reconstruct(seed,data)
    cases = factors(seed)
    targets = times(alarms,events,ticks)
    n = Counter(steps=data["paid"],queries=len(alarms),episodes=EPOCHS,triggers=len(forks),
                starts=len(targets),exposures=offers["before"],missing=offers["missing"])
    losses = defaultdict(list)
    confirm = defaultdict(list)
    for row in alarms:
        t,b,c,s,base,alt,strong,mixed,yes,no,age,*_ = row
        real,seen,last = targets[s,b]
        group = "later" if age else "start"
        scores,pts = predictions(row,(real,seen,last))
        losses[group].append(scores)
        idx = (b-1-CUT)//BLOCK
        labels = [group,"age"+str(age),f"phase{int(idx>=6)+1}_"+lab.PHASE[seed%4],
                  cases[idx][0],"anchor" if origin[s]==base else "off_anchor"]
        if age:
            labels.append("peer_yes" if yes else "peer_no" if no else "alone")
        for label in labels:
            increment(detail,label,scores)
        for j,p,y,v in pts:
            values = dict(pred=p,truth=y,personal=v,loss=(p-y)**2,seen_loss=(p-v)**2)
            increment(detail,f"{group}_h{j}",values)
            increment(detail,f"bin{min(9,int(p*10))}",values)
        if age:
            continue
        n["physical"] += real<=144
        n["confirmed"] += seen<=144
        n["missed"] += real<seen and seen>144
        n["unobserved"] += last==0 and seen>144
        n["violations"] += last>=real
        n["late"] += real<seen<=144
        n["capped_delay"] += min(144,seen)-min(144,real)
        if seen<=144:
            delays.append(seen-real)
        corroboration(b,s,base,seen,origin,ticks,confirm)
    for index,items in confirm.items():
        visited = set()
        for day,site,local,right,lasting in sorted(items):
            if site in visited:
                continue
            visited.add(site)
            pos = str(len(visited))
            for tag in ("all",cases[index][0]):
                increment(clues,tag+"."+pos,dict(local12=int(local),group=int(right),
                                                 group12=int(lasting)))
            if len(visited)==2:
                break
    require(len(uses)==offers["before"],"screen denominator")
    for t,s,tag,state,shown,first,good4,value in uses:
        flags = dict(wrong=state=="wrong",restored=state=="restored",intact=state=="intact",
                     safe4=good4,submitted=value is not None,score=0. if value is None else value)
        for label in ("all",tag):
            increment(retained,"hold."+label,flags)
            if shown:
                increment(retained,"visible."+label,flags)
            if first:
                increment(retained,"first."+label,flags)
    effect = Counter()
    for z in forks:
        ix = z["batch"]
        for rule,e in z["arms"].items():
            for h,v,u in zip(lab.LENGTHS,z["base"],e["hit"],strict=True):
                key = rule+"."+str(h)
                diff = v-u
                effect[key] += diff
                measures = dict(sum=diff,positive=diff>0,negative=diff<0,
                                command=int(e["first"] is not None and e["first"]<=h),
                                immediate=int(e["first"]==1),first_mask=e["mask"],
                                base=v,comparison=u)
                for tag in ("all",cases[ix][0]):
                    increment(actions,tag+"."+key,measures)
                for direction in ("min","max"):
                    target = extremes[direction]
                    if key not in target or ((diff<target[key][0]) if direction=="min" else
                                             (diff>target[key][0])):
                        target[key] = [diff,seed,ix,z["t"]+1]
    n["worlds_triggered"] = int(bool(forks))
    return dict(seed=seed,counts=n,delta=effect,
                loss={k:{m:fmean(x[m] for x in v) for m in lab.SCORES}
                      for k,v in losses.items()})


def means(summary):
    return {k:{m:v if m=="n" else v/r["n"] for m,v in r.items()} for k,r in summary.items()}


def analyze(rows,jobs,dev=False):
    total = Counter()
    estimates = []
    curves,clues,retained,acts = [defaultdict(Counter) for _ in range(4)]
    delays = []
    extremes = dict(min={},max={})
    for ix,(spec,r) in enumerate(zip(jobs,rows,strict=True),1):
        x = score(spec[0],r,curves,clues,retained,acts,delays,extremes)
        total.update(x["counts"])
        estimates.append(x)
        if ix%16==0:
            print("duration",ix,flush=True)
    assert total["physical"]==total["confirmed"]+total["missed"]
    duration = {}
    for group,methods in FAMILY.items():
        eligible = [v for v in estimates if group in v["loss"]]
        if not eligible:
            raise ValueError("no scored predictions")
        ids = [z["seed"] for z in eligible]
        draws = resamples(len(ids),lab.DRAW,512 if dev else lab.REPS)
        duration[group] = dict(n=len(ids),
                    mean={k:fmean(v["loss"][group][k] for v in eligible) for k in lab.SCORES},
                    comparison={m:inference(ids,[v["loss"][group]["learned"]-v["loss"][group][m]
                                     for v in eligible],None,draws,9) for m in methods})
    ids = [v["seed"] for v in estimates]
    draws = resamples(len(ids),lab.DRAW+1,512 if dev else lab.REPS)
    policy = {}
    for rule in lab.PULSES:
        for h in lab.LENGTHS:
            k = f"{rule}.{h}"
            vals = [r["delta"][k] for r in estimates]
            raw = acts["all."+k]
            require(sum(vals)==raw["sum"] and raw["n"]==total["triggers"],"opening tally")
            policy[k] = inference(ids,vals,EPOCHS*h,draws,9)
            policy[k]["conditional"] = frac(raw["sum"],total["triggers"]*h)
    return dict(worlds=len(ids),counts=total,median_delay=median(delays) if delays else None,
                delay=fmean(delays) if delays else None,areas=means(curves),witness=clues,
                offers=retained,forks=acts,contrasts=policy,forecast=duration,examples=extremes)


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    opt = cli.parse_args()
    if opt.dev:
        pairs = [json.loads((HERE/".runtime"/f"life{s}.json").read_bytes()) for s in range(32600200,32600204)]
        dev = analyze([x[1] for x in pairs],[x[0] for x in pairs],True)
        print(dev["counts"],dev["forecast"]["start"]["mean"],flush=True)
    else:
        lock = lab.check()
        jobs = lab.specs()
        x = analyze(readback(lab.NAME,lock,jobs),jobs)
        x.update(lock=lock,archive=digest(HERE/(lab.NAME+".jsonl.gz")))
        finalize("duration226.json",x,opt.write)
