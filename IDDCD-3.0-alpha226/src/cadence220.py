"""Paired Alpha 220 replication of the controlled outage timing experiment.

No policy observes a condition, scenario seed, phase or unchosen receipt.
Use --study to run once, --check to recompute statistics, or --rebuild to
also reconstruct the physical trajectory, waits and recovery scores.
"""
from argparse import ArgumentParser
from base64 import b64decode, b64encode
from dataclasses import replace
from hashlib import sha256
import json
from math import exp, fsum
from pathlib import Path
import pickle
from random import Random
from statistics import fmean
from struct import pack
import zlib

from bench217 import check_cost, static_checks
from bench220 import Record
from census219 import lanes, peak
from census220 import Evidence
from check218 import calendar, physical, require
from data219 import HERE, digest, load_rows, save_rows, save_json
from mind220 import Individual220
from prev212 import Habitat212, SITES212
from rival_switch220 import CONTROL, N, WARM, SHOCK, RECOVER, tapes, tape_digest
from stats220 import resamples, paired, REPS

PLAN = "1348a22d823c3d0050945a8c2609fbd0d346ca41add9be4dbe9d884fb40b2fbe"
FREEZE = "0171227fd57c044c79b9a95d3f99bd326a375b7f8aa58fc85a4a1f7b77441975"
COMMIT = "66df4d660bbbea6eb1f8a8d87f080e6687eeec50"
SUBSET = ("IDDCD-core-designs.md","IDDCD-six-way-interaction.md",
          "prev212.py","world213.py","world214.py","mind215.py","mind216.py",
          "mind217.py","mind218.py","mind219.py","mind220.py","recovery220.py",
          "scope217.py","benefit217.py","foresight218.py","offer219.py","prior219.json",
          "routing219.py","predict219.py","rival_switch220.py","rival_switch_plan220.md",
          "bench220.py","bench219.py","bench218.py","bench217.py","stats220.py",
          "check218.py","census219.py","census220.py","data219.py","bench216.py",
          "audit216.py","audit217.py","external215.py","journal215.py","kernel215.py",
          "kernel216.py","kernel217.py","kernel218.py","kernel219.py","kernel220.py",
          "lean210.py","letta215.py","memory215.py","models214.py","monitor214.py",
          "regulator216.py","retry216.py","rival216.py","rival217.py","rival218.py",
          "rival219.py","rival220.py","rival_study220.py","scenes214.py","scenes217.py",
          "shift216.py","state215.py","stress216.py","trust214.py","vendor/mem0/scoring.py")
SEEDS = tuple(range(2206000,2206064))
CASES = tuple(CONTROL)
TIMER = {"wait0":0,"wait12":12}
ADAPT, OLD = "adaptive220", "oldreturn220"
ARMS = (ADAPT, "wait0", "wait12", OLD)
RNG, BOOT = 2206970, 2206971
INDEX = {s:i for i,s in enumerate(SITES212)}
STOP = WARM+SHOCK
RAW, STATS = "cadence220.jsonl.gz", "cadence220.json"
PRIMARY, SECONDARY = 14, 36


def source_check():
    require(digest(HERE/"cadence_plan220.md")==PLAN and digest(HERE/"frozen220.json")==FREEZE,
            "source manifest changed")
    lock=json.loads((HERE/"frozen220.json").read_bytes())
    require(lock["commit"]==COMMIT,"wrong version")
    for path in SUBSET:
        require(lock["files"][path]==digest(HERE/path),"modified source",path)


def coin_stream(seed):
    if seed in SEEDS:
        rng=Random(RNG)
        draws=[rng.getrandbits(64) for _ in SEEDS]
        return draws[seed-SEEDS[0]]
    require(2206090<=seed<=2206099,"unregistered world")
    return Random("cadence220/smoke/"+str(seed)).getrandbits(64)


class Timed220(Individual220):
    """Change only the two hold assignments, including cross-check departure."""
    def __init__(self, wait, stream):
        if type(wait) is not int or wait not in (0,12):
            raise ValueError("unregistered wait")
        super().__init__(714, ADAPT, stream=stream)
        self.wait = wait

    def _cooldown(self,site,count,label):
        self.hold[site]=self.t+self.wait

    def _pause(self,label,streak):
        return self.wait


def make(arm,stream):
    require(arm in ARMS,"arm",arm)
    return (Timed220(TIMER[arm],stream) if arm in TIMER
            else Individual220(714,arm,stream=stream))


class Scores:
    """Three disjoint time windows. Never count warm-up as an intervention."""
    def __init__(self):
        self.cost=[0.,0.,0.]
        self.high=[0,0,0]
        self.longest=self.active=self.served=self.failed=0
        self.returns=self.reopened=self.paid=self.reads=self.cross=0

    def add(self,i,d,s,act,signal,hit,closed,previous_failure):
        zone=int(i>=WARM)+int(i>=STOP)
        self.cost[zone]+=d
        self.high[zone]+=s
        if zone!=1:
            return
        self.active=self.active+1 if s else 0
        self.longest=max(self.longest,self.active)
        self.served+=int(hit)
        self.failed+=int(closed and not hit)
        self.returns+=int(closed and previous_failure)
        self.reopened+=int(hit and previous_failure)
        self.paid+=int(act==6)
        self.reads+=int(signal==3)
        self.cross+=int(signal==4)

    def result(self):
        d,s=self.cost,self.high
        return dict(D=d[1]/SHOCK,S=s[1]/SHOCK,L=self.longest,hits=self.served,
                    failed=self.failed,returns=self.returns,reopened=self.reopened,
                    paid=self.paid,reads=self.reads,cross=self.cross,
                    warm_D=d[0]/WARM,warm_S=s[0]/WARM,
                    post_D=d[2]/RECOVER,post_S=s[2]/RECOVER)


def trial(seed,stream,mask,arm):
    a,w=make(arm,stream),Habitat212(seed,"stress")
    log=Record(a.arm,N)
    scores=Scores()
    auth=Random("IDDCD217/benefit/"+str(stream))
    background=sha256()
    waits=bytearray()
    for i in range(N):
        o,d,rates,prior=w.public,w.gaps,w.rates,a.provisional
        background.update(pack("<26d",*rates,*w.draw))
        background.update(pickle.dumps((w.law,w.edges),protocol=5))
        was_failed=o.site in a.return220.failed
        before=a.queries215
        act=a.decide(o,d)
        z=a.last
        static_checks(a,z,act,o,prior)
        read=a.queries215-before
        v=a._view["offer"]
        if v is not None:
            require(v["start"]==i+1 and .10<=v["p"]<=.90 and
                    v["chosen"]==(auth.random()<v["p"]),"authorization")
        signal=0 if v is None else 1+int(v["kind"]=="cross")+2*int(v["chosen"])
        require(read==int(signal==3) and len(a.refs)<=4 and
                bool(a._view["started"])==(signal==4),"resource charge")
        if act in (4,5) and z["kind"]!="trial" and was_failed:
            item=a.return220.latest
            require(item is not None and item[:2]==(o.site,i+1) and
                    .08<=item[2]<=1. and 0.<=item[3]<=1.,"unforecast revisit")
        # The original pre-action observation remains immutable. Attempt costs apply.
        if act in (4,5) and o.site in mask[i]:
            w.public=replace(o,ready=False)
        r=w.step(act,z["tokens"])
        gap,critical=check_cost(o,d,rates,act,z["tokens"],r)
        a.receive(r)
        hit=any(r.intake)
        closed=hit or z["kind"]=="trial"
        failure=closed and not hit
        require((a._judgment217 is not None)==closed and
                (not hit or o.site not in mask[i]),"service status")
        # Zero is no assignment. Store one plus the time remaining after a
        # double miss or at the next cross-check departure, in the correct clock.
        wait=0
        if failure or signal==4:
            require(not (failure and signal==4),"overlapping assignments")
            remaining=a.hold[o.site]-(i+int(failure))
            if arm in TIMER:
                require(remaining==TIMER[arm],"inconsistent fixed hold")
            wait=remaining+1
        waits.append(wait)
        scores.add(i,gap,critical,act,signal,hit,closed,was_failed)
        log.collect(i+1,a,o,r,act,z,signal=signal,high=critical,reads=read)
    require(a.t==w.t==N and a.encoded==a.models.n and len(log.marks)==N,"accounting")
    action=log.lanes[0]
    signals=bytes((z>>4)&7 for z in log.lanes[2])
    summary=dict(actions=sha256(action).hexdigest(),signals=sha256(signals).hexdigest(),
                 timing=a.progress218())
    ledger=log.finish(summary)
    require(summary["progress220"]["returns"]==a.return220.tested)
    return dict(outcomes=scores.result(), background=background.hexdigest(),
                prefix=sha256(action[:WARM]).hexdigest(), tokens=a.tokens, calls=a.calls,
                progress220=summary["progress220"], actions=summary["actions"],
                signals=summary["signals"], marks=summary["marks"], ledger=ledger,
                waits=b64encode(zlib.compress(waits,6)).decode("ascii"))


def world(seed):
    masks=tapes(seed)
    stream=coin_stream(seed)
    row=dict(seed=seed,stream=stream,calendars={k:tape_digest(v) for k,v in masks.items()},
             records={name:{m:trial(seed,stream,masks[name],m) for m in ARMS} for name in CASES})
    # Normalize the tuple-valued final streaks to the JSON archive representation.
    row=json.loads(json.dumps(row,allow_nan=False))
    verify_row(row)
    return row


def expiry(arm,event,global_loss,local_loss,retry):
    """Independent wait length at failure and at committed departure."""
    if arm in TIMER:
        return TIMER[arm],TIMER[arm]
    if arm==ADAPT:
        return 4 if global_loss else 10 if event==1 else 16,3
    require(arm==OLD)
    immediate=global_loss and retry>=.12 and event<=2
    wait=0 if immediate else 21 if local_loss and event>1 else 12
    extra=3 if global_loss else min(30,(14 if local_loss else 9)+5*(event-1))
    return wait,extra


def scope(tail,t):
    # Called only after a double miss. It is the current and latest anchor.
    current={s:(n,bad) for n,s,bad in tail if t-n<18}
    latest=max((n for n,bad in current.values() if not bad),default=-1)
    v=0.
    for n,bad in current.values():
        if n==t or (bad and n<latest):
            continue
        v+=(1.47 if bad else -.55)*2.**((n-t)/11.)
    p=1./(1.+exp(-min(2.75,max(-2.75,v))))
    return p>=.72,p<=.32


def decode_waits(text):
    decoder=zlib.decompressobj()
    out=decoder.decompress(b64decode(text,validate=True),N+1)
    require(decoder.eof and not decoder.unused_data and len(out)==N,"wait archive")
    return out


def rebuild(context,mask,arm,record):
    """Rebuild all costs, q/q0 and both time limits, without a policy call."""
    state,base=context
    commands,lo,flags,sites=lanes(record["ledger"],N)
    waits=decode_waits(record["waits"])
    sig=bytes((z>>4)&7 for z in flags)
    require(sha256(commands).hexdigest()==record["actions"] and
            sha256(commands[:WARM]).hexdigest()==record["prefix"] and
            sha256(sig).hexdigest()==record["signals"] and max(sig)<=4,"ledger")
    reads=bytes((x>>1)&7 for x in flags)
    require(reads==bytes(x==3 for x in sig) and peak(reads)<=10 and
            peak(bytes(x==4 for x in sig))<=4 and peak(bytes(k==6 for k in commands))<=2,
            "rolling budget")
    evidence=Evidence(arm,record,N)
    streak=[0]*5
    scores=Scores()
    restrictions={}
    departure=None
    tokens=0
    last=-6
    succ=mass=clock=0
    for i,k in enumerate(commands):
        tick=base[i]
        tick=tick[:3]+(mask[i],)+tick[4:]
        site=state[0]
        pending=state[3]<0
        ready=state[2][site]<=i
        cost=lo[i]+256*(flags[i]>>7)
        tokens+=cost
        t=i+1
        hold=0
        if k in (4,5,6):
            require(i>=restrictions.get(site,0),"site still suspended",i)
        if sig[i] in (2,4):
            require(departure and departure[:2]==(site,i) and i-last>=6,"ineligible offer")
            last=i
            if sig[i]==4:
                require(k in (1,2,3),"no departure")
                restrictions[site]=max(restrictions[site],i+departure[2])
                hold=restrictions[site]-i+1
        departure=None
        prior=evidence.down.get(site)
        state,d,h,hit,closed,_,_,_=physical(state,tick,i,k,cost)
        require(sites[i]==site+32*hit+64*pending+128*ready and h==flags[i]&1,"status")
        evidence.step(i,site,k,state[0],pending,hit,closed,tick[2][site] if hit else None)
        streak=[run+1 if x>=.75 else 0 for run,x in zip(streak,state[1],strict=True)]
        if closed:
            if prior is not None and t-prior[0]<=16:
                factor=.93*2.**((clock-t)/196.)
                succ,mass,clock=succ*factor+hit,mass*factor+1.,t
            if hit:
                restrictions.pop(site,None)
            else:
                repeat=evidence.down[site][1]
                fade=2.**((clock-t)/196.)
                retry=(succ*fade+1.2)/(mass*fade+6.)
                wait,extra=expiry(arm,repeat,*scope(evidence.tail,t),retry)
                restrictions[site]=t+wait
                departure=(site,t,extra)
                hold=1+wait
        require(hold==waits[i],"hold mismatch",arm,i,hold,waits[i])
        scores.add(i,d,h,k,sig[i],hit,closed,prior is not None)
    evidence.finish(streak)
    require(tokens==record["tokens"] and scores.result()==record["outcomes"],"outcomes")


def verify_row(row,reconstruct=False):
    seed=row["seed"]
    masks=tapes(seed)
    require(row["stream"]==coin_stream(seed) and
            row["calendars"]=={name:tape_digest(t) for name,t in masks.items()},"calendar")
    batch=row["records"]
    require(set(batch)==set(CASES) and all(set(q)==set(ARMS) for q in batch.values()))
    require(len({v["background"] for group in batch.values() for v in group.values()})==1,
            "different growth, graph, key or background samples")
    for arm in ARMS:
        require(len({batch[name][arm]["prefix"] for name in CASES})==1,"prefix drift")
    context=calendar(seed,"clean",N) if reconstruct else None
    for name,group in batch.items():
        if reconstruct:
            mapping=[frozenset(INDEX[s] for s in m) for m in masks[name]]
        for arm,item in group.items():
            x=item["outcomes"]
            p=item["progress220"]
            require(all(0<=x[k]<=1 for k in ("D","S","warm_D","warm_S","post_D","post_S"))
                    and 0<=x["L"]<=round(SHOCK*x["S"])<=SHOCK
                    and 0<=x["reopened"]<=x["returns"]<=x["hits"]+x["failed"]<=SHOCK
                    and 0<=p["returns"]==p["reopened"]+p["failed_again"]
                    and 0<=p["learned"]<=12 and 0<=p["index"]<=20
                    and 0<=item["tokens"]<=256*N and 0<=item["calls"]<=N,"bounds")
            if reconstruct:
                rebuild(context,mapping,arm,item)


def design():
    return dict(plan=PLAN,freeze=FREEZE,script=digest(Path(__file__).resolve()),
                seeds=list(SEEDS),cases=list(CASES),arms=list(ARMS),steps=N,
                warm=WARM,intervention=SHOCK,post=RECOVER,per_site=320,
                actions=len(SEEDS)*len(CASES)*len(ARMS)*N,authorization=RNG,
                bootstrap_seed=BOOT,bootstrap=REPS,families=[PRIMARY,SECONDARY])


def contrasts(record,left,right,fixed):
    delta={c:{f:record[c][left]["outcomes"][f]-record[c][right]["outcomes"][f]
              for f in ("D","S")} for c in CASES}
    results=delta.copy()
    for metric in ("D","S"):
        short=delta["spread5"][metric]-delta["sync5"][metric]
        long=delta["spread20"][metric]-delta["sync20"][metric]
        if fixed:
            results.setdefault("spread_minus_sync5",{})[metric]=short
            results.setdefault("spread_minus_sync20",{})[metric]=long
        else:
            results.setdefault("mean",{})[metric]=fmean(delta[c][metric] for c in CASES)
        results.setdefault("interaction",{})[metric]=long-short
    return results


def family(rows,left,right,draws,fixed):
    items=[contrasts(row["records"],left,right,fixed) for row in rows]
    size=PRIMARY if fixed else SECONDARY
    out={}
    for label in items[0]:
        out[label]={}
        for metric in ("D","S"):
            values=[row[label][metric] for row in items]
            data=paired(values,draws,size,strict=True)
            out[label][metric]={k:v for k,v in data.items()
                                if k in ("mean","interval","lower","equal","higher")}
    require(2*len(out)*(1 if fixed else 3)==size,"wrong family")
    return out


def summary(rows,reconstruct=False):
    source_check()
    require([row["seed"] for row in rows]==list(SEEDS),"missing or reordered seed")
    for row in rows:
        verify_row(row,reconstruct)
    ix=resamples(len(rows),BOOT,REPS)
    primary=family(rows,"wait12","wait0",ix,True)
    secondary={r:family(rows,ADAPT,r,ix,False) for r in (*TIMER,OLD)}
    replicated={k:primary["spread5"][k]["interval"][0]>0 and
                primary["spread20"][k]["interval"][1]<0 and
                primary["interaction"][k]["interval"][1]<0 for k in ("D","S")}
    dominant={r:all(secondary[r][name][k]["interval"][1]<0
                    for name in CASES for k in ("D","S")) for r in secondary}
    means={}
    for name in CASES:
        table=means[name]={}
        for arm in ARMS:
            samples=[row["records"][name][arm] for row in rows]
            out={k:fmean(x["outcomes"][k] for x in samples) for k in samples[0]["outcomes"]}
            total=sum(x["progress220"]["returns"] for x in samples)
            out["full_revisits"]=total
            for field in ("brier_sum","prior_sum"):
                out[field.removesuffix("_sum")+"_mean"]=fsum(
                    x["progress220"][field] for x in samples)/total if total else None
            table[arm]=out
    return dict(design=design(),means=means,fixed_12_minus_0=primary,adaptive_minus=secondary,
                replication=replicated,dominant=dominant)


def load(folder=HERE):
    return list(load_rows(Path(folder)/RAW))


def execute(folder=HERE):
    source_check()
    rows=[]
    for seed in SEEDS:
        rows.append(world(seed))
        print("cadence",seed,flush=True)
    save_rows(Path(folder)/RAW,rows)
    result=summary(rows)
    save_json(Path(folder)/STATS,result)
    return result


def check(folder=HERE,reconstruct=False):
    rows=load(folder)
    result=summary(rows,reconstruct)
    require(result==json.loads((Path(folder)/STATS).read_bytes()),"archive mismatch")
    return result


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    q=p.add_mutually_exclusive_group(required=True)
    for name in ("study","check","rebuild","smoke"):
        q.add_argument("--"+name,action="store_true")
    args=p.parse_args()
    if args.smoke:
        source_check()
        verify_row(world(2206090),True)
        print("cadence smoke passed")
    else:
        result=execute(args.out) if args.study else check(args.out,args.rebuild)
        print("cadence",result["design"]["actions"],result["replication"],result["dominant"])
