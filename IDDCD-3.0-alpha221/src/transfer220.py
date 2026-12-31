"""A held-out 10,000-tick stress test of the unchanged two-station rule.

No intervention, hidden role, world seed or evaluation statistic enters a
controller. --check rebuilds the physics, public evidence and all estimates.
"""
from argparse import ArgumentParser
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import permutations
import json
from math import floor, fsum
from pathlib import Path
from random import Random
from statistics import fmean
from struct import Struct
from unittest.mock import patch

import audit220 as audit
from audit217 import require
from audit219 import Shock, settle
from bench217 import static_checks
from check218 import DRIFT, road_layout
from confirm220 import Confirm
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind220 import DEFAULT, Individual220
from paired219 import reconstruct
from prev212 import Habitat212, SITES212
from stats220 import REPS, paired, resamples
from warning220 import WarningProbe

PLAN = "65a3d98e6c24d2c7243d3d6c03293b57a93872cffd6ea4fc05ff2fe0729264b2"
LOCK = "0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975"
INPUTS = {"confirm220.py":"e0c9dca30346fc6c50fb780b7d2682a91a514e54937e6a9cb2605141c31c811f",
          "warning220.py":"4a5a37b02a5a709096d26d7315d57b0050d769fa90cf09e65e3a6641329b0d3e",
          "confirm_plan220.md":"0b2e373474d685668b1170c1183e8706586423c0e408063e171cede750a041f2"}
SEEDS = range(2221000,2221064)
CASES = ("wide","district","pulses")
ARMS = ("adaptive220","local","confirm")
COST = dict(D=.005,S=.010,L=25,Y=12,C=.005,D3=.005,S3=.010,trend=.010)
SECOND = dict(U=0.,N=.010,T=0.)
WIDTH, AUX, DRAW, COINS = 56,18,2221782,2221781
STEPS, WARM, EPOCH = 10_000,200,3200
SITE = {s:i for i,s in enumerate(SITES212)}
CLEAR = Shock()
FRAME = Struct("<HIB10d")
LAW = Struct("<20BIB")
RAW, REPORT = "transfer220.jsonl.gz","transfer220.json"


def check_lock():
    audit.check_sources()
    require(digest(HERE/"frozen220.json")==LOCK and
            digest(HERE/"transfer_plan220.md")==PLAN,"changed build or prerecord")
    sources = audit.sources()
    for f in ("paired219.py","bench216.py","bench217.py","stats220.py"):
        sources[f] = digest(HERE/f)
    files = json.loads((HERE/"frozen220.json").read_bytes())["files"]
    require(all(files[k]==v for k,v in sources.items()) and
            all(digest(HERE/f)==v for f,v in INPUTS.items()) and
            DEFAULT==(1.5,1.,.35,.50,.50,.8,4,10,16) and REPS==50_000,
            "controller or evaluator changed")
    return dict(plan=PLAN,study=LOCK,inputs=INPUTS,script=digest(HERE/"transfer220.py"),
                cases=list(CASES),arms=list(ARMS),first=SEEDS.start,last=SEEDS.stop-1,
                coins=COINS,draw=DRAW,reps=REPS,steps=STEPS)


def jobs():
    r = Random(COINS)
    return [(k,r.getrandbits(64)) for k in SEEDS]


def phases(seed):
    """Zero-based outage start, pressured role, other role, post-change rest."""
    rng = Random("transfer220/calendar/"+str(seed))
    t = WARM
    for epoch in range(3):
        pairs = list(permutations(range(5),2))
        pauses = [24]*10+[56]*10
        rng.shuffle(pairs)
        rng.shuffle(pauses)
        for (u,v),tail in zip(pairs,pauses,strict=True):
            yield t,u,v,tail
            t += 120+tail
        require(t==WARM+(epoch+1)*EPOCH,"unbalanced epoch")


def neighbourhood(seed,order,roles):
    centre = Random("transfer220/district/"+str(seed)).randrange(20)
    def distance(k):
        offset=(order.index(k)-centre)%20
        return min(offset,20-offset),offset
    zone=set()
    for j in range(5):
        pool = [k for k in order if roles[k][0]==j]
        zone.update(sorted(pool,key=distance)[:2])
    require(len(zone)==10,"unbalanced region")
    return zone


def interventions(model,seed,case):
    """Run-length encoding. The evaluator changes uses, never the buttons."""
    require(case in CASES,"bad environment")
    orig = model.law.copy()
    zone = neighbourhood(seed,model.rooms,orig)
    parts = [(WARM,orig,CLEAR)]
    for _,u,v,tail in phases(seed):
        down = audit.affected(orig,u,v)
        parts.append((24,orig,down))
        amended = audit.swap(orig,u,v)
        if case=="district":
            changed={k:amended[k] if k in zone else orig[k] for k in orig}
            parts.append((96,changed,CLEAR))
        else:
            width = 48 if case=="wide" else 12
            parts.extend([(width,amended,CLEAR),(width,orig,CLEAR)]*(48//width))
        parts.append((tail,orig,CLEAR))
    parts.append((WARM,orig,CLEAR))
    require(sum(k for k,_,_ in parts)==STEPS,"length mismatch")
    return parts


def intervention_hash(parts):
    m = sha256()
    for n,law,off in parts:
        packet = LAW.pack(*(law[s][0] for s in SITES212),
                          sum(1<<SITE[s] for s in off.blocked),
                          5 if off.pressure is None else off.pressure)
        m.update(packet*n)
    return m.hexdigest()


def individual(arm,stream):
    if arm=="adaptive220":
        return Individual220(714,stream=stream)
    if arm=="local":
        return WarningProbe("local",stream)
    require(arm=="confirm","invalid controller")
    return Confirm("confirm",stream)


def path(seed,stream,arm,parts):
    person = individual(arm,stream)
    world = Habitat212(seed,"pristine")
    lottery=Random("IDDCD217/benefit/"+str(stream))
    actions, masks, triggers = [],[],[]
    statehash = sha256()
    facts = {}
    with patch.object(Habitat212,"__getattribute__",audit.NoWorld.read):
        audit.NoWorld.test(world)
        for n,law,off in parts:
            world.law = law
            for _ in range(n):
                o,d,step = world.public,world.gaps,world.t+1
                prior,reads = person.provisional,person.queries215
                book=person.wm.service
                cmd = audit.NoWorld.call(person.decide,o,d)
                static_checks(person,person.last,cmd,o,prior)
                require(person.wm.service is book and len(person.refs)<=4 and
                        person.t==step-1, "unrestored planning view or clock")
                vote = person._view["offer"]
                z = 0
                if vote is not None:
                    k,p = vote["kind"],vote["p"]
                    require(k in ("cross","recall") and vote["start"]==step and
                            .10<=p<=.90 and vote["chosen"]==(lottery.random()<p),
                            "unearned authorization",step)
                    z = 1+int(k=="cross")+2*int(vote["chosen"])
                require(person.queries215-reads==(z==3) and person._view["started"]==(z==4),
                        "incorrect grant",step)
                tokens = person.last["tokens"]
                code = cmd+8*tokens+4096*z
                bits = getattr(person,"mask",0)
                actions.append(code)
                masks.append(bits)
                receipt = settle(world,cmd,tokens,off)[0]
                audit.NoWorld.call(person.receive,receipt)
                if any(receipt.intake):
                    kind=audit.delivery(receipt.intake)
                    facts[o.site]=(kind,step-1)
                    if arm!="adaptive220" and person.warn[kind]==step:
                        triggers.append([step,person.cut[kind] if arm=="confirm" else step])
                known=person.wm.service.get(o.site)
                require(person.t==step and len(facts)==len(book) and
                        (None if not known else (known[0],known[2]))==facts.get(o.site),
                        "incorrect factual memory",step)
                statehash.update(FRAME.pack(code,bits,SITE[o.site],*receipt.gaps,*receipt.intake))
    require(person.params220==DEFAULT and person.t==world.t==STEPS and
            person.benefit.coins.getstate()==lottery.getstate(),"parameters, clock or lottery")
    return dict(actions=actions,masks=masks,triggers=triggers,physical=statehash.hexdigest())


def simulate(job):
    seed,stream=job
    require(seed in SEEDS or 2221900<=seed<2222000,"unallocated seed")
    world=Habitat212(seed,"pristine")
    cases={}
    for c in CASES:
        parts=interventions(world,seed,c)
        cases[c]=dict(calendar=intervention_hash(parts),
                      arms={m:path(seed,stream,m,parts) for m in ARMS})
    return dict(seed=seed,stream=stream,cases=cases)


def numeric_calendar(seed):
    """Independent integer-indexed reconstruction. No simulator or policy object."""
    rng=Random(f"map/pristine/{seed}")
    law=Random(f"rules/pristine/{seed}")
    signals=Random(f"signals/pristine/{seed}")
    rooms=list(range(20))
    rng.shuffle(rooms)
    root=(rooms[0],tuple(law.uniform(.11,.40) for _ in DRIFT),(0,)*20,0)
    roads=road_layout(rooms,rng)
    roles=list(range(5))*4
    law.shuffle(roles)
    roles=tuple(roles)
    buttons=tuple(law.randint(4,5) for _ in roles)
    law.randint(1,3)
    center=Random(f"transfer220/district/{seed}").randrange(20)
    order=[center]
    for radius in range(1,10):
        order.extend([(center+radius)%20,(center-radius)%20])
    order.append((center+10)%20)
    region=set()
    counts=[0]*5
    for i in order:
        z=rooms[i]
        if counts[roles[z]]<2:
            region.add(z)
            counts[roles[z]]+=1
    require(counts==[2]*5,"invalid regional sample")
    days=Random(f"transfer220/calendar/{seed}")
    start=200
    windows=[]
    table=[(frozenset(),5,roles,roles,roles)]*STEPS
    for epoch in range(3):
        order=[(u,v) for u in range(5) for v in range(5) if u!=v]
        pauses=[24 if i<10 else 56 for i in range(20)]
        days.shuffle(order)
        days.shuffle(pauses)
        for (u,v),rest in zip(order,pauses,strict=True):
            blocked=frozenset(i for i,k in enumerate(roles) if k in (u,v))
            new=tuple({u:v,v:u}.get(k,k) for k in roles)
            local=tuple(new[i] if i in region else k for i,k in enumerate(roles))
            require(len(blocked)==8 and sum(a!=b for a,b in zip(roles,local))==4,
                    "imbalanced role change")
            table[start:start+24]=[(blocked,u,roles,roles,roles)]*24
            start+=24
            windows.append((start,u))
            for j in range(96):
                table[start+j]=(frozenset(),5,new if j<48 else roles,local,
                                roles if j//12%2 else new)
            start+=96+rest
        require(start==200+3200*(epoch+1),"epoch count")
    clocks={c:[] for c in CASES}
    signatures={c:sha256() for c in CASES}
    exposure=dict.fromkeys(CASES,0)
    rates=DRIFT
    for t,(off,q,*matrix) in enumerate(table):
        if t and t%127==0:
            rates=tuple(r*law.uniform(.72,1.36) for r in DRIFT)
        drift=tuple(r+.02 if j==q else r for j,r in enumerate(rates))
        r=[signals.random() for _ in range(21)]
        helping=r[0]<.51 and r[13]<.84 and r[14]<.54
        tail=(off,drift,r[15]<.18,helping,.40+.17*r[16],r[17]<.044)
        for c,label in zip(CASES,matrix,strict=True):
            clocks[c].append((roads,buttons,label,*tail))
            signatures[c].update(LAW.pack(*label,sum(1<<i for i in off),q))
            exposure[c]+=sum(a!=b for a,b in zip(label,roles))
    require(set(exposure.values())=={60*384},"unmatched changed site-time")
    return root,clocks,windows,{c:signatures[c].hexdigest() for c in CASES}


class Evidence:
    """Replay alerts from a queue of *all* earlier successes, including repeats."""
    def __init__(self,arm):
        self.arm=arm
        self.facts={}
        self.recent=deque()
        self.alert={}
        self.triggers=[]
        self.first_valid=None
        self.entries=self.valid=self.omitted=self.masked=self.changed=0

    def before(self,n,labels,bits):
        mask=0
        for site,(j,last) in self.facts.items():
            alarm=self.alert.get(j)
            if alarm and last<alarm[0] and n<=alarm[1]+12:
                mask|=1<<site
                if labels[site]==j:
                    self.valid+=1
                    if self.first_valid is None or (n==self.first_valid["step"] and
                                                   site<self.first_valid["site"]):
                        self.first_valid=dict(step=n,site=site,role=j,known=last,
                                              threshold=alarm[0],trigger=alarm[1],
                                              witnesses=list(alarm[2]),direction=list(alarm[3]))
            elif labels[site]!=j:
                self.omitted+=1
        require(type(bits) is int and mask==bits,"unearned or missing mask",n)
        self.masked+=bool(mask)
        self.entries+=mask.bit_count()

    def success(self,n,site,value):
        while self.recent and self.recent[0][0]<n-12:
            self.recent.popleft()
        prior=self.facts.get(site,(None,0))[0]
        if prior is not None and prior!=value:
            self.changed+=1
            witnesses=None
            if self.arm=="local":
                witnesses=(n,(site,))
            elif self.arm=="confirm":
                for t,p,j,k in reversed(self.recent):
                    if (p!=site and self.facts[p][1]==t and (j,k)==(prior,value)):
                        witnesses=(t,(p,site))
                        break
            if witnesses:
                first,sites=witnesses
                self.alert[prior]=self.alert[value]=(first,n,sites,(prior,value))
                self.triggers.append([n,first])
        self.recent.append((n,site,prior,value))
        self.facts[site]=(value,n)


def score(trail,windows):
    peaks=[0]*5
    high=longest=run=cap=0
    for row in trail:
        gaps=row[0][1]
        run=run+1 if row[2] else 0
        longest=max(longest,run)
        cap+=max(gaps)>=1.
        peaks=[t+1 if d>=.75 else 0 for d,t in zip(gaps,peaks,strict=True)]
        high=max(high,*peaks)
    early=trail[WARM:WARM+EPOCH]
    late=trail[WARM+2*EPOCH:WARM+3*EPOCH]
    s1=sum(x[2] for x in early)
    s3=sum(x[2] for x in late)
    target,others,waiting=[],[],[]
    for t,u in windows:
        batch=trail[t:t+32]
        target.extend(x[0][1][u] for x in batch)
        others.extend(x[0][1][j] for x in batch for j in range(5) if j!=u)
        waiting.append(next((j for j,x in enumerate(batch) if x[9][u]>0.),32))
    result=dict(D=fmean(x[1] for x in trail),S=sum(x[2] for x in trail)/STEPS,
                L=longest,Y=high,C=cap/STEPS,D3=fmean(x[1] for x in late),
                S3=s3/EPOCH,S1=s1/EPOCH,trend=(s3-s1)/EPOCH,
                U=fmean(target),N=fmean(others),T=fmean(waiting),
                no_service=waiting.count(32))
    require(0<=high<=longest<=round(result["S"]*STEPS) and result["C"]<=result["S"]
            and len(early)==len(late)==EPOCH and len(waiting)==60 and
            len(target)==1920 and len(others)==7680,"invalid outcomes")
    return result


def evaluate(record,arm,root,ticks,windows):
    codes=record["actions"]
    masks=record["masks"]
    require(len(codes)==len(masks)==STEPS and
            all(type(x) is int and 0<=x<20480 for x in codes),"bad time series")
    series=reconstruct(root,ticks,codes,0)
    obs=Evidence(arm)
    h=sha256()
    bill=[0]*3
    for i,(x,actual,code,mask) in enumerate(zip(series,ticks,codes,masks,strict=True),1):
        obs.before(i,actual[2],mask)
        if x[7]:
            obs.success(i,x[3],audit.delivery(x[9]))
        h.update(FRAME.pack(code,mask,x[3],*x[0][1],*x[9]))
        bill[0]+=x[4]==6
        bill[1]+=x[5]==3
        bill[2]+=x[5]==4
    require(h.hexdigest()==record["physical"] and obs.triggers==record["triggers"],
            "mismatched physics or confirmation",arm)
    values=score(series,windows)
    values.update(paid=bill[0],reads=bill[1],checks=bill[2],changes=obs.changed,
                  warnings=len(obs.triggers),masked_ticks=obs.masked,masked_records=obs.entries,
                  correct_masked=obs.valid,unmasked_stale=obs.omitted)
    return values,obs.first_valid


def verify(job,row):
    seed,stream=job
    require((row["seed"],row["stream"])==job and set(row["cases"])==set(CASES),
            "wrong assignment")
    root,clocks,windows,signatures=numeric_calendar(seed)
    stats={}
    for c in CASES:
        case=row["cases"][c]
        arms=case["arms"]
        require(set(arms)==set(ARMS) and case["calendar"]==signatures[c],
                "calendar or controller drift",seed,c)
        table=stats[c]={}
        for arm in ARMS:
            item=arms[arm]
            metrics,example=evaluate(item,arm,root,clocks[c],windows)
            if example is not None:
                example["seed"]=seed
            table[arm]=dict(metrics=metrics,example=example)
            end=item["triggers"][0][0] if item["triggers"] else STEPS
            require(item["actions"][:end]==arms["adaptive220"]["actions"][:end] and
                    item["actions"][:224]==row["cases"]["wide"]["arms"][arm]["actions"][:224],
                    "early access to hidden change",seed,c,arm)
    return stats


def episode(rows,case,arm):
    records=[r[case][arm] for r in rows]
    series=[r["metrics"] for r in records]
    means={k:fmean(x[k] for x in series) for k in series[0]}
    totals={k:sum(x[k] for x in series) for k in
            ("warnings","masked_ticks","masked_records","correct_masked","unmasked_stale",
             "no_service","changes")}
    n=totals["masked_records"]
    totals.update(valid_share=totals["correct_masked"]/n if n else None,
                  without_warning=sum(x["warnings"]==0 for x in series),
                  first_valid=next((r["example"] for r in records if r["example"]),None))
    return dict(means=means,counts=totals)


def estimate(rows,reps=REPS):
    """Full seed pairs are the sampling units for both families."""
    samples=resamples(len(rows),DRAW,reps)
    means={c:{m:episode(rows,c,m) for m in ARMS} for c in CASES}
    results={}
    scale=dict(S=STEPS,C=STEPS,S3=EPOCH,trend=EPOCH,T=60)

    def gaps(c,m,k):
        vals=[r[c]["confirm"]["metrics"][k]-r[c][m]["metrics"][k] for r in rows]
        if k in scale:
            return [round(x*scale[k])/scale[k] for x in vals]
        return vals

    primary=secondary=0
    for m in ARMS[:2]:
        effects,extra,shift,gates={},{},{},{}
        for c in CASES:
            effects[c]={k:paired(gaps(c,m,k),samples,WIDTH,limit)
                        for k,limit in COST.items()}
            extra[c]={k:paired(gaps(c,m,k),samples,AUX,limit,strict=limit==0.)
                      for k,limit in SECOND.items()}
            primary+=len(effects[c])
            secondary+=len(extra[c])
            gates[c]=all(z["passed"] for z in effects[c].values())
            if c!="wide":
                shift[c]={}
                for k in ("D","S"):
                    a,b=gaps(c,m,k),gaps("wide",m,k)
                    paired_change=[i-j for i,j in zip(a,b,strict=True)]
                    z=paired(paired_change,samples,WIDTH)
                    shift[c][k]={f:z[f] for f in ("mean","interval","improved","worse",
                                                  "lower","equal","higher")}
                    primary+=1
        safe=all(gates.values())
        better=all(effects["wide"][k]["improved"] for k in ("D","S"))
        results[m]=dict(primary=effects,secondary=extra,relative=shift,conditions=gates,
                        within_margins=safe,wide_better=better,transfers=safe and better)
    require((primary,secondary)==(WIDTH,AUX),"invalid family size")
    return dict(seeds=len(rows),worlds=len(rows)*9,actions=len(rows)*9*STEPS,
                family=[primary,secondary],metrics=means,comparisons=results)


def reweight(rows,output,reps=REPS):
    """Alternate paired calculation, integer multiplicities and symmetric ranks."""
    n=len(rows)
    rng=Random(DRAW)
    weights=[]
    for _ in range(reps):
        v=bytearray(n)
        for i in range(n):
            v[rng.randint(0,n-1)]+=1
        weights.append(v)
    errors=[]

    def inspect(data,found,family):
        draws=sorted(sum(map(float.__mul__,data,w))/n for w in weights)
        left=(reps-1.)/(40.*family)
        i=floor(left)
        blend=left-i
        lo=draws[i]*(1.-blend)+draws[i+1]*blend
        hi=draws[-1-i]*(1.-blend)+draws[-2-i]*blend
        errors.extend([abs(sum(data)/n-found["mean"]),abs(lo-found["interval"][0]),
                       abs(hi-found["interval"][1])])

    for ref,group in output["comparisons"].items():
        for family,width in (("primary",WIDTH),("secondary",AUX),("relative",WIDTH)):
            for scene,effects in group[family].items():
                for key,reported in effects.items():
                    values=[]
                    for row in rows:
                        def contrast(arm):
                            def value(c):
                                q=row[c][arm]["metrics"]
                                return q["S3"]-q["S1"] if key=="trend" else q[key]
                            return value(scene)-(value("wide") if family=="relative" else 0.)
                        values.append(float(contrast("confirm")-contrast(ref)))
                    inspect(values,reported,width)
    require(len(errors)==3*(WIDTH+AUX) and max(errors)<1.e-9,
            "alternate bootstrap mismatch",max(errors))
    return max(errors)


def replay(raw,roster):
    output=[]
    for i,(j,row) in enumerate(zip(roster,load_rows(raw),strict=True),1):
        output.append(verify(j,row))
        if i%8==0:
            print("physical replay",i,"/",len(roster),flush=True)
    return output


def logging(rows,roster):
    for n,item in enumerate(rows,1):
        yield item
        if n%2==0:
            print("transfer220",n,"/",len(roster),flush=True)


def run(folder,mode,workers=1):
    root=Path(folder)
    config=check_lock()
    raw,summary=root/RAW,root/REPORT
    roster=jobs()
    if mode=="run":
        if workers==1:
            save_rows(raw,logging(map(simulate,roster),roster))
        else:
            require(workers==2,"expected one or two worker processes")
            with ProcessPoolExecutor(workers,initializer=check_lock) as pool:
                save_rows(raw,logging(pool.map(simulate,roster),roster))
        rows=replay(raw,roster)
        outcome=estimate(rows)
        record=dict(archive=digest(raw),config=config,**outcome)
        require(config==check_lock(),"inputs changed during simulation")
        save_json(summary,record)
    else:
        record=json.loads(summary.read_bytes())
        require(record["config"]==config and record["archive"]==digest(raw),"provenance mismatch")
        if mode=="sample":
            item=next(load_rows(raw))
            require(item==simulate(roster[0]),"first nine paths differ")
            verify(roster[0],item)
            print("First nine histories reproduced",flush=True)
        elif mode=="check":
            rows=replay(raw,roster)
            outcome=estimate(rows)
            require(record==dict(archive=digest(raw),config=check_lock(),**outcome),
                    "summaries differ")
            print("Maximum independent interval error",reweight(rows,outcome),flush=True)
        else:
            raise ValueError("unknown mode")
    return record


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,default=HERE)
    cli.add_argument("--jobs",type=int,choices=(1,2),default=1)
    group=cli.add_mutually_exclusive_group()
    group.add_argument("--check",dest="mode",action="store_const",const="check")
    group.add_argument("--sample",dest="mode",action="store_const",const="sample")
    args=cli.parse_args()
    q=run(args.out,args.mode or "run",args.jobs)
    print(q["worlds"],"trajectories",q["actions"],"actions",
          {k:v["conditions"] for k,v in q["comparisons"].items()})



