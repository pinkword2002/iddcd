"""Standalone paired reconstruction. No simulator or candidate imports."""
from argparse import ArgumentParser
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from struct import pack

from audit_check221 import Calendar, charges, ensure, intervals, matching, run_length, signature, step

HOME=Path(__file__).resolve().parent
WORLD=range(32390000,32390056)
TESTS=("hold","flip")
PEOPLE=("11","01","10","00","222","native")
LIMIT={"C":.005,"D":.005,"S":.010,"U":.010,"Y":12.,"L":25.}
WEIGHTS={"S":1216,"C":1216,"U":600}
WIDTH=dict(primary=2,risks=24,effects=10)
BILL=("calls","tokens","checks","reads","paid","references","hits","double",
      "normal","familiar","direct")
TWIN=(("11","10"),("01","00"),("11","01"),("10","00"))


def rebuild(seed):
    c=Calendar(seed)
    order=Random("223/panel/"+str(seed))
    locations=Random("223/twins/"+str(seed))
    base=c.origin
    c.schedules={"prefix":[(base,0,5)]*128}
    c.signature={}
    c.urgent=[]
    for name in TESTS:
        c.schedules[name]=[(base,0,5)]*1024
    for length in (5,3,5,5):
        prefix=len(c.schedules["prefix"])<1024
        deck=order.sample(list(range(5)),5)
        for j in order.sample(list(range(5)),5)[:length]:
            u,v,w,x=(deck*2)[j:j+4]
            ranks=[False]*20
            for k in range(5):
                group=[s for s,a in enumerate(base) if a==k]
                for s in locations.sample(group,2):
                    ranks[s]=True
            closed=sum(1<<s for s,a in enumerate(base) if a in (u,w))
            other=sum(1<<s for s,a in enumerate(base) if a in (v,x))
            initial=list(base)
            inverse=list(base)
            for s,a in enumerate(base):
                if a in (u,v,w,x):
                    target=u+v-a if a in (u,v) else w+x-a
                    if ranks[s]:
                        initial[s]=target
                    if (a in (v,x))==ranks[s]:
                        inverse[s]=target
            for z in (initial,inverse):
                ensure(Counter(z)==Counter(base) and sum(a!=b for a,b in zip(z,base))==8,"supply")
            ensure(sum(a!=b for a,b in zip(initial,inverse))==8,"changed front")
            for scene in (("prefix",) if prefix else TESTS):
                seq=c.schedules[scene]
                seq.extend([(base,closed,u)]*18)
                seq.extend([(tuple(initial),other,5)]*16)
                seq.extend([(tuple(inverse if scene=="flip" else initial),0,5)]*44)
                seq.extend([(base,0,5)]*34)
            if not prefix:
                c.urgent.append(u)
    ensure(len(c.schedules["prefix"])==1024 and
           all(c.urgent.count(k)==2 for k in range(5)),"rotation")
    for tag,seq in c.schedules.items():
        if tag!="prefix":
            seq.extend([(base,0,5)]*96)
            ensure(len(seq)==2240,"calendar end")
        c.signature[tag]=sha256(b"".join(pack("<20BIB",*a,b,d)
                           for a,b,d in seq[0 if tag=="prefix" else 1024:])).hexdigest()
    return c


def measures(c,history,suffix):
    gaps=[r[2] for r in history]
    flags=[max(g)>=.75 for g in gaps]
    y=max(run_length(v>=.75 for v in column) for column in zip(*gaps))
    out=dict(S=fmean(flags),C=fmean(max(g)==1. for g in gaps),Y=y,L=run_length(flags),
             D=fmean(sum(g)/5. for g in gaps))
    if suffix:
        pressure=[gaps[i][c.urgent[i//112]] for i in range(1120) if 18<=i%112<78]
        ensure(len(pressure)==600,"invalid urgency window")
        out["U"]=fmean(v>=.75 for v in pressure)
    return out


def replay(c,tag,record,state,tail):
    prefix=tag=="prefix"
    actions=record["actions"]
    n0=0 if prefix else 1024
    ensure(len(actions)==(1024 if prefix else 1216),"incomplete path")
    matching(record["calendar"],c.signature[tag])
    start=tail[-31:]
    items=[]
    bills=Counter()
    h=sha256()
    for i,code in enumerate(actions,n0):
        site,_,_,commit=state
        act,tokens=charges(code,start,bills,i)
        state,role,fill,price=step(c,tag,i,state,act,tokens)
        bills["double"]+=commit<0 and role<0
        bills["hits"]+=role>=0
        h.update(pack("<IBb7d",code,site,role,*state[1],fill,price))
        items.append((site,role,state[1],code))
    matching(h.hexdigest(),record["ledger"])
    matching({k:bills[k] for k in BILL},record["bill"])
    matching(measures(c,items,not prefix),record["metrics"])
    return state,items


def record(c,row,counts):
    arm=row["arm"]
    cp=row["train"]
    origin=cp["meter"]
    ensure(arm in ("11","222","native"),"unknown arm")
    expected={"teacher_labels","teacher_calls","external_votes"}
    if arm=="11":
        expected.add("external_births")
        counts["labels"]+=origin["teacher_labels"]
        counts["teachers"]+=origin["teacher_labels"]>0
    ensure(set(origin)==expected and not origin["external_votes"],"prefix supervision")
    if arm=="native":
        ensure(not any(origin.values()),"taught native")
    ensure(set(row["forks"])==(set(PEOPLE[:4]) if arm=="11" else {arm}),"wrong interventions")
    state,prefix=replay(c,"prefix",cp,c.root,[])
    counts["steps"]+=1024
    for name,saved in row["forks"].items():
        first={}
        ensure(set(saved["scene"])==set(TESTS),"lost world")
        for tag,history in saved["scene"].items():
            post=history["meter"]
            ensure(set(post)==expected and all(type(z) is int and z>=0 for z in post.values()),
                   "invalid event count")
            for key in ("teacher_labels","teacher_calls"):
                ensure(post[key]==origin[key],"advice after cutoff")
            if arm=="native":
                ensure(not any(post.values()),"native leak")
            if arm=="11":
                for i,k in enumerate(("external_votes","external_births")):
                    d=post[k]-origin[k]
                    ensure(d>=0 and (d==0 or name[i]=="1"),"illegal intervention")
                    key=tag+"/"+name+"/"+k
                    counts[key]+=d
                    counts[key+"/worlds"]+=d>0
            _,points=replay(c,tag,history,state,cp["actions"])
            first[tag]=points[:78]
            counts["steps"]+=1216
        pairs=list(zip(first["hold"],first["flip"],strict=True))
        j=next((i for i,(a,b) in enumerate(pairs) if a!=b),78)
        ensure(saved["first"]==j and j>=34,"premature identification")
        if j<78:
            a,b=pairs[j]
            ensure(a[0]==b[0] and a[-1]==b[-1] and a[1]!=b[1] and min(a[1],b[1])>=0,
                   "no separating evidence")
    if arm=="11":
        for first,second in TWIN:
            for scene in TESTS:
                left,right=([v%8 for v in row["forks"][q]["scene"][scene]["actions"]]
                            for q in (first,second))
                counts[f"{scene}/{first}-{second}/changed"]+=left!=right
    return [(p[0],p[1],p[2],p[3]%4096) for p in prefix]


def ledger(root,manifest):
    p=root/"audit223.jsonl.gz"
    meta=manifest["meta"]
    matching(signature(p),manifest["sha256"])
    frozen=HOME/"audit_protocol223.json"
    matching(signature(frozen),meta["protocol"])
    lock=json.loads(frozen.read_bytes())
    matching(signature(HOME/"frozen222.json"),lock["base"])
    for src in (lock["files"],meta["files"],json.loads((HOME/"frozen222.json").read_bytes())["files"],
                json.loads((HOME/"frozen221.json").read_bytes())["files"]):
        for f,h in src.items():
            ensure(signature(HOME/f)==h,"changed source",f)
    matching({k:meta[k] for k in ("seeds","draw","coin","reps","controls","treatments","scenes")},
             dict(seeds=list(WORLD),draw=32399802,coin=32399800,reps=50000,
                  controls=["222","native"],treatments=list(PEOPLE[:4]),scenes=list(TESTS)))
    coin=Random(32399800)
    counts=Counter()
    panels=[]
    with gzip.open(p,"rt") as rows:
        for k in WORLD:
            stream=coin.getrandbits(64)
            cal=rebuild(k)
            pre=[]
            subjects={}
            for key in ("11","222","native"):
                item=json.loads(next(rows))
                matching([item["seed"],item["arm"],item["stream"]],[k,key,stream])
                pre.append(record(cal,item,counts))
                subjects.update(item["forks"])
            ensure(pre[0]==pre[1]==pre[2],"prefix not identical")
            panels.append(subjects)
        ensure(next(rows,None) is None,"extra trajectories")
    matching(dict(counts),manifest["results"]["totals"])
    ensure(counts["steps"]==989184,"actual actions")
    return panels


def vectors(groups):
    def diff(scene,key,coefs):
        scale=WEIGHTS.get(key,1)
        for group in groups:
            v=[group[x]["scene"][scene]["metrics"][key] for x in coefs]
            y=[round(q*scale) for q in v] if scale>1 else v
            yield sum(d*b for d,b in zip(y,coefs.values(),strict=True))
    for old in ("native","222"):
        terms={"11":1,old:-1}
        yield "primary",old,"S",list(diff("flip","S",terms)),0
        for name in TESTS:
            for k,m in LIMIT.items():
                yield "risks",old+"/"+name+"/"+k,k,list(diff(name,k,terms)),m
    for name in TESTS:
        for left,right in TWIN:
            yield "effects",name+"/"+left+"-"+right,"S",list(diff(name,"S",{left:1,right:-1})),0
        d={"11":1,"01":-1,"10":-1,"00":1}
        yield "effects",name+"/interaction","S",list(diff(name,"S",d)),0


def stats(groups,result):
    rng=Random(32399802)
    weights=[]
    for _ in range(50_000):
        hist=bytearray(56)
        for _ in range(56):
            hist[rng.randrange(56)]+=1
        weights.append(bytes(hist))
    for name in PEOPLE:
        cells=[w[name] for w in groups]
        values={scene:{k:fmean(q["scene"][scene]["metrics"][k] for q in cells)
                        for k in LIMIT} for scene in TESTS}
        values["first"]=fmean(q["first"] for q in cells)
        values["censored"]=sum(q["first"]==78 for q in cells)
        matching(values,result["means"][name])
    matching({k:len(result[k]) for k in WIDTH},WIDTH)
    seen=Counter()
    accepted=True
    for section,key,field,seq,limit in vectors(groups):
        scale=WEIGHTS.get(field,1)
        a,b=intervals(seq,weights,WIDTH[section])
        strict=section!="risks"
        passed=b<0 if strict else b<=limit*scale
        desired=dict(lower=sum(q<0 for q in seq),higher=sum(q>0 for q in seq),equal=seq.count(0),
                     mean=fmean(seq)/scale,interval=[a/scale,b/scale],strict=strict,passed=passed,
                     margin=float(limit),improved=b<0,worse=a>0)
        matching(desired,result[section][key],key)
        seen[section]+=1
        if section!="effects":
            accepted &= passed
    matching(dict(seen),WIDTH)
    matching(accepted,result["protected"])


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HOME)
    args=p.parse_args()
    report=json.loads((args.root/"audit223.json").read_bytes())
    groups=ledger(args.root,report)
    print("confirmed 989184 physical actions, costs and budget windows",flush=True)
    stats(groups,report["results"])
    print("confirmed 36 world-level simultaneous intervals and decisions")
