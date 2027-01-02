"""Closed-loop public messages. Only question, commitment, interpretation and serial reach A."""
import sys
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
from argparse import ArgumentParser
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from functools import lru_cache
from random import Random
from statistics import fmean
import json,fcntl

import bench239 as bench
from lab225 import require,tick,monitored,clone,bind,SITE
from data219 import HERE,digest,save_rows,load_rows,jsonline
from horizon224 import pack,unpack
from words234 import packet,accepted
from language234 import grade,history
from stats239 import test,verify_or_save
from calibrate221 import calendar,world
from check225 import replay,measured
from check218 import physical

FIRST=33960000
N=128
CUT=1024
SIZE=2240
SPAN=SIZE-CUT
VARIANTS=("guided","typed","lexical","rotated","fixed","small","large","receipt")
PANELS=("patrol.normal","patrol.flip","desk.normal","desk.flip")
FAMILIES={"contact":28,"models":14}
WORK=HERE/".runtime"/"dialogue236"
ARCHIVE=HERE/"dialogue236.jsonl.gz"
SMALL=HERE/"dialogue236_worlds.jsonl.gz"
RESULT=HERE/"dialogue236.json"
PARENT="c6549805f9322bacd2816f48f682d7e7a54380ea3cd803816c44feb9d05c4337"

def contract(write=False):
    require(bench.check()==PARENT,"parent changed")
    names=("dialogue236.py","social236_plan.md")
    paths=[HERE/n for n in names]+[p for p in (HERE/"language234").rglob("*") if p.is_file()
                                       and p.suffix in (".md",".txt",".py",".json",".jsonl",".sha256")]
    return bind("dialogue236",dict(parent=PARENT,first=FIRST,n=N,cut=CUT,size=SIZE,
          arms=list(VARIANTS),panels=list(PANELS),families=FAMILIES,
          sources={str(p.relative_to(HERE)):digest(p) for p in sorted(paths)}),write)

def specs():
    rng=Random("IDDCD/236/message/paired")
    for j in range(N):
        yield FIRST+j,bench.CASES[j%4],rng.getrandbits(64),rng.getrandbits(64)

@lru_cache(maxsize=1)
def semantics():
    rows=grade.data()
    decoders=grade.adapters(rows)
    messages=defaultdict(list)
    for i,r in enumerate(rows):
        messages[r["gold"]].append((i,r["text"]))
        require(decoders["plain"](r["text"])==decoders["guided"](r["text"])==r["gold"],
                "stale interpretation control")
    ack=defaultdict(list)
    for i,x in enumerate(history.question_list()):
        ack[x["label"]].append((i,x))
    return messages,decoders,ack,{"small":history.read("0.5b"),"large":history.read("1.5b")}

def receive(a,w,parts,tools):
    """An independently acting B issues only first-person receipt claims."""
    record=[]
    marks=[]
    for phase in parts:
        s=w.public.site
        mark=tick(a,w,phase,tools)
        marks.append(mark)
        if mark[1]&32:
            record.append((a.t,SITE[s],a.wm.service[s][0]))
    return pack(marks),record

def stations(seed,ticks):
    """Optional high-coverage environment of station observers.
    One paid observation per site per ten ticks; no observational record
    on a shutdown. The simulator is outside the agents.
    """
    ledger=[]
    attempts=0
    for j,part in enumerate(ticks):
        roles,off=part[2:4]
        for s in range((j-seed)%10,20,10):
            attempts+=1
            if s not in off: ledger.append((j+1,s,roles[s]))
    return ledger,attempts

def latest(records):
    """Write-once public-service receipts. Never look ahead to a future receipt."""
    s={}
    m=0
    for t in range(1,SIZE+1):
        while m<len(records) and records[m][0]==t:
            _,address,k=records[m]
            s[address]=(t,k)
            m+=1
        if t>=CUT:yield s.copy()
    require(m==len(records),"late or malformed service history")

def report(seed,t,site,version,k,memory,flip):
    """B receives the public question. No A state and no physical truth table."""
    lexical,_,ack,_=semantics()
    rng=Random(f"IDDCD/236/speech/{seed}/{t}/{site}")
    u,half,lie,conflict,r1,r2=[rng.random() for _ in range(6)]
    grade_code="Y" if u<.55 else "N" if u<.80 else "U"
    index,phrase=ack[grade_code][int(r1*len(ack[grade_code]))]
    reverse=grade_code=="N" or grade_code=="U" and half<.5
    observed,role=memory.get(site,(-100,None))
    if observed<version or not 0<=t-observed<12:
        claim="U"
    elif conflict<.06:
        claim="C"
    else:
        reversed_source=lie<(.90 if flip and t>=1632 else .04)
        claim="Y" if ((role==k)^reverse^reversed_source) else "N"
    number,text=lexical[claim][int(r2*len(lexical[claim]))]
    return (number,text,claim),(index,phrase)

def interpret(arm,statement,delivery):
    """Only typed gets an intended code; only receipt gets the acknowledgement label."""
    _,adapters,_,outputs=semantics()
    _,text,meaning=statement
    _,reply=delivery
    if arm=="typed":return accepted(text),meaning,0
    reader={"lexical":"simple","rotated":"rotated"}.get(arm,"guided")
    stamp,value=packet(text,adapters[reader])
    price=0
    if arm in ("receipt","small","large"):
        if arm=="receipt":
            ack=reply["label"]
        else:
            ack,price=outputs[arm][history.key(reply["task"],reply["phrase"])]
        if ack!="Y":value="U"
        stamp=accepted(reply["phrase"]+" | "+text)
    return stamp,value,price

def event239(address,meaning,heard):
    # These are public functional slots for the message event, not an
    # attribution of hidden states and not the separate physical event.
    return ((address,heard),None,True,False,(address,meaning),None)

def converse(a,w,line,tools,seed,panel,arm,records):
    a.configure239("fixedpeer239" if arm=="fixed" else "adaptive239")
    tape=[]
    gaps=[]
    log=[]
    meter=Counter()
    for i,part in enumerate(line[CUT:]):
        t=a.t
        question=a.question239() if arm!="quiet" else None
        if question:
            address,version,k=question
            s=SITE[address]
            message,reply=report(seed,t,s,version,k,records[i],panel.endswith("flip"))
            stamp,value,price=interpret(arm,message,reply)
            public=event239(s,message[1],value)
            require(public[1] is public[5] is None and public[2] and not public[3],"private slot")
            # No decoder, task label, B receipt, raw role or world enters A.
            a.accept239(question,t,stamp,value)
            meter["exchange"]+=1
            meter["tokens"]+=price
            log.append((t,s,version,k,message[0],reply[0],value))
        elif a.dialogue236.active:
            meter["residual"]+=1
        else:
            meter["no_current_link"]+=1
        mark=tick(a,w,part,tools)
        bench.prior.permissions(a,mark)
        tape.append(mark)
        gaps.append(w.gaps)
    d=a.dialogue236.summary()
    require(d["asked"]==len(log) and d["asked"]==meter["exchange"] and
            d["live"]+d["expired"]+d["tested"]==d["yes"]+d["no"]
            and sum(meter[k] for k in ("exchange","residual","no_current_link"))==SPAN,
            "unaccounted utterance")
    return dict(actions=pack(tape),metrics=bench.prior.prev.metrics(tape,gaps),log=log,
                speech=d,contact=dict(meter),changes=a.counters239["changed"])

def run(spec):
    seed,scene,st,bst=spec
    initial,ticks,*_=calendar(seed,scene,SIZE)
    a=bench.new(bench.FULL,st)
    w,parts=world(seed,scene,SIZE)
    line=[p for p in parts for _ in range(p.count)]
    with monitored() as tools:
        sender=bench.new("anchor",bst)
        remote,_=world(seed,scene,SIZE)
        b_actions,patrol=receive(sender,remote,line,tools)
        desk,visits=stations(seed,ticks)
        books={k:list(latest(x)) for k,x in (("patrol",patrol),("desk",desk))}
        head,_=bench.prior.prev.previous.warm(a,w,line,tools)
        result=dict(prefix=pack(head),sender=b_actions,desk=visits,arms={},observations=[len(patrol),len(desk)])
        quiet=converse(*clone(a,w),line,tools,seed,"","quiet",None)
        result["quiet"]=quiet
        for panel in PANELS:
            dest=result["arms"][panel]={}
            book=books[panel.split(".")[0]]
            for arm in VARIANTS:
                dest[arm]=converse(*clone(a,w),line,tools,seed,panel,arm,book)
            require(dest["guided"]==dest["typed"],"baseline and compiled intent differ")
        cap=SIZE+CUT+SPAN*(1+len(PANELS)*len(VARIANTS))
        require(sum(tools[1].get(k,0) for k in ("normal","direct","familiar"))==cap,
                "missing public six-way check")
        result.update(steps=cap,routes=dict(tools[1]))
    return result

def reconstruct(tape,start,ticks):
    state=start
    hits=[]
    for t,(op,flags,_) in enumerate(tape):
        site=state[0]
        state,_,_,hit,*_=physical(state,ticks[t],t,op&7,(op>>3)&511)
        require(hit==bool(flags&32),"bad respondent receipt")
        if hit:hits.append((t+1,site,ticks[t][2][site]))
    return hits

def check_hearing(seed,head,actions,start,ticks,source,panel,arm,item):
    """Recalculate what was actually asked, graded and paid using integer sites."""
    payments=Counter()
    rows={entry[0]:entry for entry in item["log"]}
    require(len(rows)==len(item["log"]),"duplicate question")
    memory=reconstruct(head+actions,start,ticks)
    hits={t:(s,k) for t,s,k in memory}
    a_log={}
    previous=-10
    used=[]
    holding={}
    success=failure=0.
    pos,neg=3.,1.
    stats=Counter()
    for t in range(SIZE):
        if t in rows:
            require(t>=CUT and t-previous>=6 and (len(used)<4 or t-used[-4]>=32),
                    "overlapping public inquiries")
            used.append(t)
            previous=t
            _,address,version,k,mid,rid,code=rows[t]
            require(a_log.get(address)==(version,k) and version<t and address not in holding,
                    "not a live inquiry on a documented version")
            stmt,answer=report(seed,t,address,version,k,source[t-CUT],panel.endswith("flip"))
            _,value,cost=interpret(arm,stmt,answer)
            require(value==code and stmt[0]==mid and answer[0]==rid,"incorrect source")
            payments["exchange"]+=1
            payments["tokens"]+=cost
            stats["asked"]+=1
            stats[{"Y":"yes","N":"no","U":"unknown","C":"conflict"}[code]]+=1
            if code in ("Y","N"):
                holding[address]=(t,k,code)
                stats["fact_support"]+=int((ticks[t][2][address]==k)==(code=="Y"))
                stats["early" if t<1632 else "late"]+=1
        elif t>=CUT:
            payments["residual" if holding else "no_current_link"]+=1
        if t+1 in hits:
            s,k=hits[t+1]
            a_log[s]=(t+1,k)
            if s in holding:
                at,target,claim=holding.pop(s)
                require(1<=t+1-at<=12,"late recheck")
                correct=int((k==target)==(claim=="Y"))
                pos=.82*pos+correct
                neg=.82*neg+(1-correct)
                stats["tested"]+=1
                stats["right"]+=correct
        for s,v in tuple(holding.items()):
            if t+1-v[0]>=12:
                del holding[s]
                stats["expired"]+=1
    require(item["contact"]==dict(payments) and
         item["speech"]["weight"]==pos/(pos+neg) and item["speech"]["live"]==len(holding)
         and all(stats[k]==item["speech"][k] for k in
                    ("asked","yes","no","unknown","conflict","tested","right","expired")),
         "dialogue persistence or cost drift",arm,panel,dict(payments),item["contact"],dict(stats),item["speech"],pos/(pos+neg))
    return stats["fact_support"]

def read_one(spec,row):
    seed,case,_,_=spec
    start,ticks,*_=calendar(seed,case,SIZE)
    actor=unpack(row["sender"],SIZE)
    replay(actor,start,ticks)
    patrol=reconstruct(actor,start,ticks)
    # Alternate indexing by station instead of by time.
    desk=sorted((i+1,s,ticks[i][2][s]) for s in range(20)
          for i in range((s+seed)%10,SIZE,10) if s not in ticks[i][3])
    require(row["observations"]==[len(patrol),len(desk)] and row["desk"]==SIZE*2,
            "missing observations")
    provider={"patrol":list(latest(patrol)),"desk":list(latest(desk))}
    head=unpack(row["prefix"],CUT)
    state,_,_=replay(head,start,ticks)
    quiet=row["quiet"]
    baseline=unpack(quiet["actions"],SPAN)
    measured(quiet,baseline,head,CUT,ticks,state)
    require(not quiet["log"] and not quiet["speech"]["asked"],"quiet channel")
    reduced=dict(seed=seed,case=case,steps=row["steps"],observations=row["observations"],
                 patrol_steps=SIZE,desk_attempts=row["desk"],panels={},routes=row["routes"])
    for panel in PANELS:
        source=provider[panel.split(".")[0]]
        out=reduced["panels"][panel]={}
        out["quiet"]=dict(metrics=quiet["metrics"],changes=quiet["changes"])
        arms=row["arms"][panel]
        require(set(arms)==set(VARIANTS) and arms["typed"]==arms["guided"],"missing controls")
        for name,item in arms.items():
            actions=unpack(item["actions"],SPAN)
            measured(item,actions,head,CUT,ticks,state)
            correct=check_hearing(seed,head,actions,start,ticks,source,panel,name,item)
            changed=sum((m[0]&7)!=(u[0]&7) for m,u in zip(baseline,actions,strict=True))
            out[name]=dict(metrics=item["metrics"],changes=item["changes"],changed=changed,
                    speech=item["speech"],contact=item["contact"],correct=correct)
    return reduced

def job(pair):
    spec,seal=pair
    target=WORK/(str(spec[0])+".jsonl.gz")
    with target.with_suffix(".guard").open("a") as of:
        fcntl.flock(of,fcntl.LOCK_EX)
        if not target.exists():
            value=run(spec)
            read_one(spec,value)
            save_rows(target,[dict(seal=seal,spec=spec,result=value)])
        item,=load_rows(target)
        require(item["spec"]==list(spec) and item["seal"]==seal,"modified dialogue")
    return spec[0]

def materialize():
    for spec in specs():
        raw,=load_rows(WORK/(str(spec[0])+".jsonl.gz"))
        yield raw

def verified(seal):
    for spec,row in zip(specs(),load_rows(ARCHIVE),strict=True):
        require(row["spec"]==list(spec) and row["seal"]==seal,"crossed worlds")
        yield read_one(spec,row["result"])

def subvec(matrix,a,b):
    return [round(row[a]["metrics"]["S"]*SPAN)-round(row[b]["metrics"]["S"]*SPAN)
            for row in matrix]

def aggregate(items):
    m=items[0]["metrics"]
    out=dict(means={k:fmean(o["metrics"][k] for o in items) for k in m},
              deviations=sum(o["changes"] for o in items))
    if "speech" not in items[0]:return out
    total=Counter()
    for item in items:
        total.update(item["contact"])
        total.update({k:v for k,v in item["speech"].items() if k not in ("weight","serial")})
    out.update(counts=dict(total),commands=sum(a["changed"] for a in items),
              worlds=sum(a["changed"]>0 for a in items),correct=sum(a["correct"] for a in items),
              final_weight=fmean(a["speech"]["weight"] for a in items))
    return out

def summarize(rows):
    require([x["seed"] for x in rows]==list(range(FIRST,FIRST+N)),"lost world")
    a,c,data={}, {}, {}
    differences={}
    for panel in PANELS:
        matrix=[r["panels"][panel] for r in rows]
        table=data[panel]={}
        for m in ("quiet",*VARIANTS):
            z=table[m]=aggregate([v[m] for v in matrix])
            if m in ("quiet","typed"):continue
            d=subvec(matrix,m,"quiet")
            a[panel+"."+m]=test(d,SPAN,FAMILIES["contact"])
            z["break_even"]=-sum(d)/z["counts"]["asked"] if sum(d)<0 and z["counts"]["asked"] else None
        for m,n in (("guided","fixed"),("large","small"),("large","receipt")):
            d=subvec(matrix,m,n)
            c[f"{panel}.{m}-{n}"]=test(d,SPAN,FAMILIES["models"])
            if m=="guided":differences[panel]=d
    for group in ("patrol","desk"):
        d=[x-y for x,y in zip(differences[group+".flip"],differences[group+".normal"],strict=True)]
        c[group+".flip_effect"]=test(d,SPAN,FAMILIES["models"])
    require(len(c)==14 and len(a)==28,"missing comparisons")
    return dict(worlds=N,steps=sum(x["steps"] for x in rows),
                duty_cost=sum(x["desk_attempts"] for x in rows),panels=data,contact=a,models=c)

def main():
    p=ArgumentParser()
    p.add_argument("action",choices=("pilot","freeze","study","verify","score","cold"))
    p.add_argument("--workers",type=int,default=1)
    o=p.parse_args()
    if o.action=="pilot":
        info,=load_rows(HERE/".runtime/dev/dlg.gz")
        print("checked",read_one(info["spec"],info["row"])["steps"])
        return
    seal=contract(o.action=="freeze")
    print(seal,flush=True)
    if o.action=="study":
        WORK.mkdir(parents=True,exist_ok=True)
        with ProcessPoolExecutor(o.workers) as pool:
            for i,x in enumerate(pool.map(job,((s,seal) for s in specs())),1):
                if i%4==0 or i==1:print("day",i,N,x,flush=True)
        if not ARCHIVE.exists():save_rows(ARCHIVE,materialize())
        if not SMALL.exists():save_rows(SMALL,verified(seal))
    if o.action=="cold":
        row=next(load_rows(ARCHIVE))
        spec=next(specs())
        require(row["spec"]==list(spec) and row["seal"]==seal and
                jsonline(row["result"])==jsonline(run(spec)),"cold mismatch")
        verify_or_save(HERE/"dialogue236_cold.json",dict(first=spec,seal=seal,
                    archive=digest(ARCHIVE),steps=row["result"]["steps"]))
        print("cold matched")
    if o.action=="verify":
        for x,y in zip(verified(seal),load_rows(SMALL),strict=True):require(x==y,"replay drift")
    if o.action in ("verify","study","score"):
        data=summarize(list(load_rows(SMALL)))
        data.update(archive=digest(ARCHIVE) if ARCHIVE.exists() else json.loads(RESULT.read_bytes())["archive"],
                    seal=seal,rows=digest(SMALL))
        verify_or_save(RESULT,data)
        print(data["worlds"],data["steps"])
if __name__=="__main__":main()
