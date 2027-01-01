"""Post-plan, action-only reconstruction of Alpha 223 selector evidence.

Uses the frozen 221 field, 222 proposal generator and 222 teacher. Recomputes
the two votes and the new selector independently without importing rival223.
This checks vote traces along recorded actions, not the cause of those actions.
"""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack
from types import SimpleNamespace as Namespace
import json

from belief221 import Field221
from calibrate221 import calendar
from check218 import require, physical
from data219 import HERE,digest,load_rows,save_json,jsonline
from network222 import Network222
from physical221 import decode
from prev212 import SITES212
from rival222 import Teacher222

START,LENGTH=1024,2240


def match(rule,x):
    return any(all((x[j]<=cut)==bool(left) for j,cut,left in arm) for arm in rule)


def cast(net,x,scores,control):
    magnitude=[0.]*4
    ids=[0]*4
    for p in net.nodes.values():
        if not p.live:
            continue
        arms=[c for c,q in zip(p.clauses,p.regions) if q.live] if p.regions else p.clauses
        if not match(arms,x):
            continue
        w=(p.good*.53-p.bad*.47)/(p.good+p.bad+3.)
        w=max(.01,w if p.sign else -w)
        i=p.source*2+p.sign
        if w>magnitude[i]:
            magnitude[i],ids[i]=w,p.uid
    a,b,c,d=magnitude
    m=(max(b,d)+.2*min(b,d))-(max(a,c)+.2*min(a,c))
    group=None
    if (m>.06)!=(b-a>.06):
        group=int(m>.06)+2*(x[1]<=24)+4*(x[5]<=24)
        if control and scores[group]<=0.:
            m=b-a
            ids[2:]=[0,0]
    return tuple(ids),m,group


def replay(row,mode="rival223"):
    arm=row["arms"][mode]
    code=decode(arm["actions"],LENGTH)
    masks=decode(arm["masks"],LENGTH)
    field=Field221()
    net=Network222("adaptive222")
    teacher=Teacher222() if mode!="native222" else None
    state,ticks,_,_=calendar(row["seed"],row["case"],LENGTH)
    scores=[0.]*8
    cells=[0]*8
    book={}
    count=Counter()
    trail=sha256()
    for t,((mark,_),tick) in enumerate(zip(iter_unpack("<HB",code),ticks,strict=True)):
        if t==START:
            require(teacher is None and net.packet()==arm["export"],"rule packet",t)
        site=state[0]
        old=book[site][0] if site in book else None
        feature=net.memory.encode(t,book[site]) if site in book else None
        restricted=field.occasion.base if field.eligible(t,"adaptive222") else ()
        decisions=[]
        masked=0
        prediction=None
        witnessed=None
        if t>=START and net.memory.recent:
            for j,entry in book.items():
                if j in restricted or entry[2]+1>=t:
                    continue
                ids,weight,k=cast(net,net.memory.encode(t,entry),scores,mode=="rival223")
                if any(ids):
                    decisions.append((SITES212[j],ids,weight))
                if weight>.06:
                    masked|=1<<j
                if j==site:
                    prediction=weight>.06
                    witnessed=k
                if k is not None:
                    count["contests"]+=1
                    count["accepted"]+=scores[k]>0
        trail.update(repr((t,tuple(decisions))).encode())
        require(masked==int.from_bytes(masks[3*t:3*t+3],"little"),
                "mask mismatch",row["seed"],row["case"],mode,t)
        command=mark&7
        result=physical(state,tick,t,command,(mark>>3)&511)
        updated,_,_,hit,done,_,intake,cost=result
        receipt=Namespace(action=command,gaps=updated[1],expense=cost,intake=intake,
                          site=site,after=Namespace(site=updated[0]))
        if hit:
            new=intake.index(max(intake))
            book[site]=(new,None,t,None)
            if feature is not None:
                k=cast(net,feature,scores,mode=="rival223")[2]
                if k is not None:
                    y=int(new!=old)
                    aug=k&1
                    if witnessed is not None:
                        require(k==witnessed,"post-outcome recoding")
                        count["graded_disagreement"]+=1
                        count["actual_accepted"]+=scores[k]>0.
                        for label,choice in (("local",1-aug),("aug",aug),("chosen",prediction)):
                            count["loss_"+label]+=47 if choice else 100*y
                    scores[k]=.94*scores[k]+(y-.47 if aug else .47-y)
                    cells[k]+=1
                    count["wins"]+=int(y==aug)
            net.feedback(t+1,site,old,new,feature,prediction)
            if teacher:
                teacher.observe(t+1,site,old,new)
        else:
            net.advance(t+1)
        field.step(t+1,state[1],receipt,old,book,done and not hit,"adaptive222")
        if teacher:
            if not (t+1)%4 and net.memory.recent:
                advice=teacher.mask(t+1,book)
                net.demonstrate(t+1,[(net.memory.encode(t+1,e),int(s in advice))
                                     for s,e in book.items()])
            if t+1==START:
                net.sever(t+1)
                teacher=None
        state=updated
    require(trail.hexdigest()==arm["trace"],"trajectory vote hash",mode,row["seed"],row["case"])
    if mode=="rival223":
        expected=dict(contests=count["contests"],accepted=count["accepted"],
                      opportunities=sum(cells),external_wins=count["wins"],
                      cells=cells,scores=scores)
        require(arm["meter"]==expected,"selector evidence",row["seed"],row["case"])
    count["opportunities"]=sum(cells)
    return dict(count)


def analyze(file):
    rows=[]
    totals=Counter()
    severity=defaultdict(Counter)
    for r in load_rows(file):
        for mode,a in r["arms"].items():
            data=decode(a["actions"],LENGTH)
            severity[r["seed"]][mode]+=sum((flag>>4)&1 for flag in data[3*START+2::3])
        v=replay(r)
        totals.update(v)
        rows.append(dict(seed=r["seed"],case=r["case"],tallies=v))
    require(len(rows)==56 and len(severity)==14,"cohort")
    # Secondary descriptive check of the interval endpoints, using integer
    # severe-step counts for all proffered decisions. No refitting or screening.
    import random
    rng=random.Random(32381977)
    draws=[bytes(rng.randrange(14) for _ in range(14)) for _ in range(50000)]
    comparisons={}
    for mode in ("adaptive222","native222"):
        ds=[s["rival223"]-s[mode] for _,s in sorted(severity.items())]
        sample=sorted(sum(map(ds.__getitem__,q)) for q in draws)
        den=len(ds)*(LENGTH-START)*4
        ends=[]
        for q in (1,79):
            k,j=divmod(q*(len(sample)-1),80)
            ends.append(((80-j)*sample[k]+j*sample[k+1])/(80*den))
        comparisons[mode]=dict(steps=ds,mean=sum(ds)/den,interval=ends,
                               improved=ends[1]<0,lower=sum(v<0 for v in ds))
    primary=json.loads(file.with_name("rival223.json").read_text())["primary"]
    for m,e in comparisons.items():
        require(e["improved"]==primary[m]["improved"] and e["lower"]==primary[m]["lower"]
                and abs(e["mean"]-primary[m]["mean"])<1.e-13
                and all(abs(a-b)<1.e-13 for a,b in zip(e["interval"],primary[m]["interval"],strict=True)),
                "primary S mismatch")
    return dict(source=digest(Path(__file__)),archive=digest(file),rows=rows,
                totals=dict(totals),steps=len(rows)*LENGTH,integer=comparisons,
                loss={label:totals["loss_"+label]/(100*totals["graded_disagreement"])
                      for label in ("aug","local","chosen")})


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--save",action="store_true")
    opt=p.parse_args()
    result=analyze(opt.out/"rival223.jsonl.gz")
    path=opt.out/"rival223_trace.json"
    if opt.save:
        require(not path.exists(),"refusing to replace stored check")
        save_json(path,result)
    else:
        require(result==json.loads(path.read_text()),"changed selector trace")
    print(result["steps"],jsonline(result["totals"]),jsonline(result["loss"]))
