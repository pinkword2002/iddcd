"""An independent, locked test of early transfer warnings before the first external vote."""
from argparse import ArgumentParser
from base64 import b64encode,b64decode
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import fsum
from pathlib import Path
from random import Random
from unittest.mock import patch
import json
from zlib import compress,decompress

from audit_rights223 import Network222
from calibrate221 import calendar
from check218 import require,physical
from data219 import HERE,digest,jsonline,load_rows,save_rows,save_json
from physical221 import SHORT,decode
from rights224 import risk_reason
from signals221 import cached
from stats223 import percentile,integer_pair
from fractions import Fraction as F
import bench224 as b
import check223
import check224

DONOR = 32441000
FIRST = 32442000
COUNT = 96
LENGTH = 2240
PREFIX = 768
K = 384
SUFFIX = LENGTH-PREFIX
REPS = 50000
SEED = 32449123
ARMS = ("allow","silent","gate","adaptive")
DATA = HERE/"prospect224.jsonl.gz"
LOCK = HERE/"prospect224_lock.json"
REPORT = HERE/"prospect224.json"
FOLDER = HERE/".runtime"/"prospective224"


def lock():
    return dict(primary=b.verify_lock(),cohort=[DONOR,FIRST,COUNT,LENGTH,PREFIX,K,REPS,SEED],
                files={n:digest(HERE/n) for n in ("prospect224.py","prospect224_plan.md",
                      "audit_rights223.py","check223.py","stats223.py")})


def check():
    require(json.loads(LOCK.read_bytes())==lock(),"out-of-date protocol")
    return digest(LOCK)


def specs(dev=False):
    r=Random("224/prospective/risk-sample")
    for j in range(2 if dev else COUNT):
        yield (32400070+j if dev else DONOR+j,32400072+j if dev else FIRST+j,
               r.getrandbits(64),r.getrandbits(64),("cycle","relay")[j%2])


def warning(codes):
    require(len(codes)==2*K and all(0<=u<=z<=10 for z,u in zip(codes[::2],codes[1::2])),
            "unexpected forecast exposure")
    n=sum(codes[::2])
    failures=sum(codes[1::2])
    return dict(n=n,failures=failures,alarm=(n>=12 and 4*failures>=n))


def later(row):
    code=decode(row["actions"],LENGTH)[3*PREFIX:]
    return sum((k>>4)&1 for k in code[2::3])


def branch(seed,scene,stream,packet,name):
    m="all" if name=="adaptive" else "unsafe"
    a=b.agent(m,stream,packet)
    g=a.network222
    g.disabled=True
    trace=bytearray()
    original=a.decide
    def act(o,d,**kw):
        if a.t==PREFIX and a.pending is None:
            flag=warning(trace)
            g.disabled=name=="silent" or name=="gate" and flag["alarm"]
        command=original(o,d,**kw)
        if K<=a.t<PREFIX:
            seen=[p for i,p in g.nodes.items() if p.source and g.rights[i]&4]
            trace.extend([len(seen),sum(risk_reason(p,g.profile[p.uid],a.t) is not None for p in seen)])
            require(not g.block and not any(g.rights[p.uid]&8 for p in seen),"early vote")
        return command
    with patch.object(b,"agent",return_value=a),patch.object(a,"decide",act):
        row=b.trial(seed,scene,stream,LENGTH,m,{m:packet})
    return row,bytes(trace)


def simulate(spec):
    src,k,ss,rs,c=spec
    with cached():
        donor=b.trial(src,"pair",ss,LENGTH,b.OWN)
        packet=donor["packet224"]["all"]
        arms={}
        measures=set()
        for name in ARMS:
            row,signals=branch(k,c,rs,packet,name)
            arms[name]=row
            measures.add(signals)
    require(len(measures)==1,"predecision history changed")
    log,=measures
    return dict(spec=spec,donor=donor,packet=packet,arms=arms,
                exposure=b64encode(compress(log)).decode(),warning=warning(log),
                high={m:later(arm) for m,arm in arms.items()})


def blind_score(state,ticks,row,packet):
    """An earlier-generation learner and numeric receipts. No access to controller values."""
    g=Network222("solo222")
    g.transplant(0,packet)
    service={}
    trace=bytearray()
    code=decode(row["actions"],LENGTH)
    for t,((cmd,_),tick) in enumerate(zip(SHORT.iter_unpack(code[:PREFIX*3]),ticks[:PREFIX],strict=True)):
        if t>=K:
            tests=0
            bad=0
            if g.memory.recent:
                for unit in g.nodes.values():
                    if unit.source and unit.live:
                        tests+=1
                        sample=list(unit.history)[-6:]
                        n=len(sample)
                        signed=(100*sum(y for x,y in sample)-47*n)*(2*unit.sign-1)
                        bad+=int(n>=4 and 2*signed<-9*(n+2))
            trace.extend([tests,bad])
        where=state[0]
        state,_,_,hit,_,_,amount,_=physical(state,tick,t,cmd&7,(cmd>>3)&511)
        if hit:
            role=amount.index(max(amount))
            known=service.get(where)
            features=g.memory.encode(t,known) if known else None
            g.feedback(t+1,where,known[0] if known else None,role,features,None)
            service[where]=(role,None,t,None)
        else:
            g.advance(t+1)
    return bytes(trace)


def examine(spec,row,deep):
    src,k,ss,rs,c=spec
    require(tuple(row["spec"])==spec and set(row["arms"])==set(ARMS) and
            row["packet"]==row["donor"]["packet224"]["all"],"key or packet mismatch")
    units=row["arms"]
    initial,ticks,op,_=calendar(k,c,LENGTH)
    series=[decode(x["actions"],LENGTH)[:3*PREFIX] for x in units.values()]
    require(len(set(series))==1,"unmatched outcomes before prediction")
    codes=decompress(b64decode(row["exposure"]))
    require(row["warning"]==warning(codes),"forecast discrepancy")
    if deep:
        require(blind_score(initial,ticks,units["allow"],row["packet"])==codes,
                "independent risk screen differs",k)
    reference="silent" if row["warning"]["alarm"] else "allow"
    require(units["gate"]["actions"]==units[reference]["actions"] and
            units["gate"]["rights"]==units[reference]["rights"],"warning intervention mismatch")
    require(not units["silent"]["windows"],"disabled votes returned")
    require(row["high"]=={m:later(v) for m,v in units.items()},"affected duration")
    for name,x in units.items():
        require(x["cut"]["imported"]==len(row["packet"]["rules"]) and not x["cut"]["live"] and
                not x["network"]["teacher_receipts"] and all(w[0]>PREFIX for w in x["windows"]),
                "cold start integrity")
    if deep:
        for key,x in [*units.items(),("donor",row["donor"])]:
            name=b.OWN if key=="donor" else "all" if key=="adaptive" else "unsafe"
            def verifier(m,record,stream,cut,gaps):
                return check224.accounting(name,record,stream,cut,gaps)
            with patch.object(check223,"accounting",verifier):
                if key=="donor":
                    check223.single("adaptive223",x,*calendar(src,"pair",LENGTH)[:3],1024,ss)
                else:
                    check223.single("filtered",x,initial,ticks,op,0,rs)
    return dict(seed=k,case=c,**row["warning"],**row["high"])


def weighted_auc(ranks,y,weights):
    # Twice the concordant count, with ties contributing one.
    count=seen=positives=pos=neg=0
    last=None
    for i in ranks:
        x,truth=y[i]
        if x!=last:
            count+=pos*(2*seen+neg)
            seen+=neg
            pos=neg=0
            last=x
        if truth:
            positives+=weights[i]
            pos+=weights[i]
        else:
            neg+=weights[i]
    count+=pos*(2*seen+neg)
    den=2*positives*(seen+neg)
    return None if not den else count/den


def analyze(lines):
    n=len(lines)
    points=[(F(x["failures"],x["n"] or 1),100*(x["allow"]-x["silent"])>SUFFIX) for x in lines]
    order=sorted(range(n),key=lambda j:points[j][0])
    rand=Random(SEED)
    draws=[bytes(rand.randrange(n) for _ in range(n)) for _ in range(REPS)]
    auc=weighted_auc(order,points,[1]*n)
    values=[]
    for d in draws:
        w=[0]*n
        for j in d:
            w[j]+=1
        z=weighted_auc(order,points,w)
        if z is not None:
            values.append(z)
    values.sort()
    alpha=F(1,160)
    ci=[float(percentile(values,q)) for q in (alpha,1-alpha)] if len(values)>=160 else None
    count=Counter(("t" if x["alarm"]==truth else "f")+("p" if x["alarm"] else "n")
                  for x,(_,truth) in zip(lines,points,strict=True))
    contrast={}
    for a,h in (("gate","allow"),("gate","silent"),("adaptive","allow")):
        contrast[a+"-"+h]=integer_pair([x[a]-x[h] for x in lines],SUFFIX,draws,4)
    def ratio(a,d):
        return a/d if d else None
    return dict(auc=auc,interval=ci,unusable=REPS-len(values),
                informative=bool(ci and ci[0]>.5 and len(values)>=.99*REPS),
                positives=sum(r[1] for r in points),exposed=sum(x["n"]>0 for x in lines),
                alarms=sum(x["alarm"] for x in lines),confusion={k:count[k] for k in ("tp","fp","tn","fn")},
                ppv=ratio(count["tp"],count["tp"]+count["fp"]),
                sensitivity=ratio(count["tp"],count["tp"]+count["fn"]),
                rate={k:fsum(x[k] for x in lines)/(n*SUFFIX) for k in ARMS},
                tests=contrast,steps=n*5*LENGTH,per_pair=lines)


def shard(job):
    spec,folder,label=job
    f=folder/(str(spec[1])+".gz")
    if not f.is_file():
        row=simulate(spec)
        save_rows(f,[dict(row,lock=label)])
    row,=load_rows(f)
    require(row["lock"]==label,"different version")
    examine(spec,row,True)
    return f


def run(folder,out,workers,dev=False):
    tag=check() if not dev else "dev"
    with ProcessPoolExecutor(workers) as pool:
        jobs=((spec,folder,tag) for spec in specs(dev))
        rows=[]
        for j,path in enumerate(pool.map(shard,jobs),1):
            rows.append(path)
            if not j%8 or dev:
                print(j,path.name,flush=True)
    if not dev:
        require(tag==check(),"changed while running")
        save_rows(out,(next(load_rows(f)) for f in rows))


def recheck(path,deep):
    tag=check()
    metrics=[]
    for spec,r in zip(specs(),load_rows(path),strict=True):
        require(r["lock"]==tag,"wrong record")
        metrics.append(examine(spec,r,deep))
    return dict(lock=tag,archive=digest(path),**analyze(metrics))


if __name__=="__main__":
    ap=ArgumentParser()
    ap.add_argument("mode",choices=("test","freeze","run","check","fast"))
    ap.add_argument("--workers",type=int,default=1)
    ap.add_argument("--folder",type=Path,default=FOLDER)
    ap.add_argument("--data",type=Path,default=DATA)
    ap.add_argument("--report",type=Path,default=REPORT)
    a=ap.parse_args()
    if a.mode=="test":
        run(a.folder/"dev",a.data,a.workers,True)
    elif a.mode=="freeze":
        if not LOCK.exists():
            save_json(LOCK,lock())
        print(check())
    else:
        if a.mode=="run":
            require(not a.data.exists() and not a.report.exists(),"fresh outputs required")
            run(a.folder,a.data,a.workers)
        r=recheck(a.data,a.mode=="check")
        if a.mode=="run":
            save_json(a.report,r)
        else:
            require(json.loads(a.report.read_bytes())==r,"changed warning results")
        print(jsonline({k:v for k,v in r.items() if k!="per_pair"}))
