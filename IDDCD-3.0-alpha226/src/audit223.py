"""Independent pre-candidate challenge. Formal import is lazy and occurs only after lock."""
from argparse import ArgumentParser
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch

from audit221 import (CLEAR, Habitat212, NoWorld, Shock, SITES212, Witness,
                      clone, fingerprint, physical_hash, play, record_calls, require)
from audit222 import BILLS, score
from bench222 import verify_lock
from data219 import HERE, digest, load_rows, save_json, save_rows
from mind222 import Individual222
from signals221 import cached
from stats220 import paired, resamples

SEEDS = range(32390000, 32390056)
PILOTS = range(32399000, 32399016)
COIN, DRAW, REPS = 32399800, 32399802, 50000
LEARN, POST, ROUND = 1024, 1216, 112
SCENES = ("hold", "flip")
ARMS = ("11", "222", "native")
RIGHTS = ("11", "01", "10", "00")
MARGINS = dict(S=.010, C=.005, D=.005, L=25., Y=12., U=.010)
BASE = "4357015094159a43daa89bf3b5d8e0c3f845203ff90fe1b6ad107d2662529e06"
INPUTS = ("audit_plan223.md", "audit223.py", "audit_check223.py", "test_audit223.py",
          "audit222.py", "audit221.py", "audit_check221.py", "bench222.py")
LOCK, DATA, REPORT = "audit_protocol223.json", "audit223.jsonl.gz", "audit223.json"


def protocol():
    require(verify_lock()==BASE, "base change")
    return dict(base=BASE, files={f:digest(HERE/f) for f in INPUTS})


def check():
    require(protocol()==json.loads((HERE/LOCK).read_bytes()), "protocol drift")
    return digest(HERE/LOCK)


def stamp():
    key=check()
    todo=["mind223.py"]
    files={}
    prior=json.loads((HERE/"frozen221.json").read_bytes())["files"]
    while todo:
        f=todo.pop()
        if f in files or f in prior:
            continue
        files[f]=digest(HERE/f)
        if f.endswith(".py"):
            names=[]
            for item in ast.walk(ast.parse((HERE/f).read_text(encoding="utf8"))):
                if isinstance(item,ast.ImportFrom) and item.module:
                    names.append(item.module+".py")
                if isinstance(item,ast.Import):
                    names.extend(x.name+".py" for x in item.names)
                if isinstance(item,ast.Constant) and isinstance(item.value,str):
                    if item.value.endswith(".json"):
                        names.append(item.value)
            todo.extend(n for n in names if Path(n).name==n and (HERE/n).is_file())
    return dict(protocol=key,files=files,seeds=list(SEEDS),draw=DRAW,coin=COIN,
                reps=REPS,controls=list(ARMS[1:]),treatments=list(RIGHTS),scenes=list(SCENES))


def stream(seed):
    require(seed in SEEDS or seed in PILOTS,"seed outside allocation")
    formal=seed in SEEDS
    r=Random(COIN if formal else COIN+1)
    for _ in range(1+seed-(SEEDS.start if formal else PILOTS.start)):
        k=r.getrandbits(64)
    return k


def calendar(seed,law):
    roles=Random(f"223/panel/{seed}")
    places=Random(f"223/twins/{seed}")
    groups={k:[s for s in SITES212 if law[s][0]==k] for k in range(5)}
    train=[(128,law,CLEAR)]
    tests={k:[] for k in SCENES}
    urgent=[]
    for block in range(4):
        order=roles.sample(range(5),5)
        for off in roles.sample(range(5),5)[:3 if block==1 else 5]:
            u,v,w,x=(order[(off+i)%5] for i in range(4))
            forward={u:v,v:u,w:x,x:w}
            half={s for items in groups.values() for s in places.sample(items,2)}
            shut=Shock(frozenset(groups[u]+groups[w]),u)
            second=Shock(frozenset(groups[v]+groups[x]))
            def mask(flip):
                new={s:(forward.get(k,k) if (s in half)^(flip and k in (u,w)) else k,b)
                     for s,(k,b) in law.items()}
                require(sum(law[s]!=new[s] for s in law)==8 and
                        all(sum(a==k for a,_ in new.values())==4 for k in groups),"imbalanced")
                return new
            pre=mask(False)
            def period(plan,change):
                plan.extend(((18,law,shut),(16,pre,second),(44,change,CLEAR),(34,law,CLEAR)))
            if block<2:
                period(train,pre)
            else:
                period(tests["hold"],pre)
                period(tests["flip"],mask(True))
                urgent.append(u)
    for v in tests.values():
        v.append((96,law,CLEAR))
    return train,tests,urgent


def make(seed,arm):
    if arm=="11":
        from mind223 import Individual223
        return Individual223(714,mode="adaptive223",stream=stream(seed),teacher_steps=LEARN)
    return Individual222(714,mode={"222":"adaptive222","native":"native222"}[arm],
                         stream=stream(seed),teacher_steps=LEARN)


def meter(a,name):
    m=NoWorld.call(a.report222)
    v={k:m[k] for k in ("teacher_calls","teacher_labels","external_votes")}
    if name in RIGHTS:
        v["external_births"]=NoWorld.call(a.report223)["external_births"]
    require(not m["teacher_live"] and not m["raw_labels"] and not m["teacher_rejections"] and
            all(type(i) is int and i>=0 for i in v.values()),"uncut teacher or invalid counter")
    require(name!="native" or not any(v.values()),"native source exposed")
    return v


def path(state,tag,periods,calls,cut=None,urgent=None):
    a,w,ledger=state
    before=ledger.bill.counts.copy()
    frames=[]
    identity=sha256()
    for n,law,shock in periods:
        frames.extend(play(state,law,shock,n,calls)[0])
        identity.update(fingerprint(law,shock)*n)
        if cut:
            now=meter(a,tag)
            require(now["teacher_labels"]==cut["teacher_labels"] and
                    now["teacher_calls"]==cut["teacher_calls"],"source resumed")
            for k,key in enumerate(("external_votes","external_births")):
                if tag in RIGHTS:
                    require(now[key]>=cut[key] and (tag[k]=="1" or now[key]==cut[key]),
                            "power leak",tag,key)
    metrics=score(frames)
    if urgent:
        metrics["U"]=sum(frames[j*ROUND+i].gaps[u]>=.75 for j,u in enumerate(urgent)
                         for i in range(18,78))/600
    require(len(frames)==(LEARN if not cut else POST) and a.t==w.t,"clock drift")
    bill={k:ledger.bill.counts[k]-before[k] for k in BILLS}
    return dict(actions=[x.code for x in frames],ledger=physical_hash(frames),metrics=metrics,
                bill=bill,meter=meter(a,tag),calendar=identity.hexdigest()),frames


def separation(first,second):
    for i in range(78):
        x,y=first[i],second[i]
        if x!=y:
            require(i>=34 and (x.code,x.site,x.fee)==(y.code,y.site,y.fee)
                    and min(x.need,y.need)>=0 and x.need!=y.need,"noncausal difference",i)
            return i
    return 78


def trial(seed,arm):
    state=make(seed,arm),Habitat212(seed,"pristine"),Witness()
    learn,tests,urgent=calendar(seed,state[1].law.copy())
    forks={}
    with cached(),patch.object(Habitat212,"__getattribute__",NoWorld.read),record_calls() as calls:
        NoWorld.test(state[1])
        cp,_=path(state,arm,learn,calls)
        cut=cp["meter"]
        require(not cut["external_votes"],"premature vote")
        for name in (RIGHTS if arm=="11" else (arm,)):
            runs,frames={},{}
            for c,plan in tests.items():
                child=clone(*state)
                if name in RIGHTS:
                    if name[0]=="0":
                        NoWorld.call(child[0].disable_external_votes)
                    if name[1]=="0":
                        NoWorld.call(child[0].disable_external_development)
                require(meter(child[0],name)==cut,"changed counter")
                runs[c],frames[c]=path(child,name,plan,calls,cut,urgent)
            forks[name]=dict(scene=runs,first=separation(frames["hold"],frames["flip"]))
        require(state[0].t==LEARN and meter(state[0],arm)==cut,"shared state")
    return dict(seed=seed,arm=arm,stream=stream(seed),train=cp,forks=forks)


def sample(seed):
    return (trial(seed,"222"),trial(seed,"native"))


def contrast(x,idx,family,allow=None,scale=1):
    # Frequency outcomes are integer totals until after bootstrap and interpolation.
    z=paired(x,idx,family,(allow or 0.)*scale,strict=allow is None)
    for k in ("mean","margin"):
        z[k]/=scale
    z["interval"]=[v/scale for v in z["interval"]]
    return z


def summarize(source):
    worlds=[]
    counts=Counter()
    raw=iter(source)
    pairs=(("11","01"),("10","00"),("11","10"),("01","00"))
    for seed in SEEDS:
        panel={}
        train=[]
        for arm in ARMS:
            row=next(raw)
            require((row["seed"],row["stream"],row["arm"])==(seed,stream(seed),arm),"wrong row")
            train.append([z&4095 for z in row["train"]["actions"]])
            panel.update(row["forks"])
            counts["steps"]+=LEARN+len(row["forks"])*POST*2
            if arm=="11":
                cut=row["train"]["meter"]
                counts["labels"]+=cut["teacher_labels"]
                counts["teachers"]+=cut["teacher_labels"]>0
        require(train[0]==train[1]==train[2],"unmatched training")
        for c in SCENES:
            for name in RIGHTS:
                post=panel[name]["scene"][c]["meter"]
                for k in ("external_votes","external_births"):
                    n=post[k]-cut[k]
                    counts["/".join((c,name,k))]+=n
                    counts["/".join((c,name,k,"worlds"))]+=n>0
            for a,b in pairs:
                first,second=[panel[k]["scene"][c] for k in (a,b)]
                different=any((i&7)!=(j&7) for i,j in zip(first["actions"],second["actions"],strict=True))
                counts["/".join((c,a+"-"+b,"changed"))]+=different
        worlds.append(panel)
    require(next(raw,None) is None,"extra rows")
    idx=resamples(len(SEEDS),DRAW,REPS)
    means={}
    primary,risks,effects={},{},{}
    for a in (*RIGHTS,*ARMS[1:]):
        means[a]={c:{k:fmean(w[a]["scene"][c]["metrics"][k] for w in worlds)
                     for k in MARGINS} for c in SCENES}
        means[a]["first"]=fmean(w[a]["first"] for w in worlds)
        means[a]["censored"]=sum(w[a]["first"]==78 for w in worlds)
    def delta(a,b,c,k="S"):
        d={"S":POST,"C":POST,"U":600}.get(k,1)
        def value(w,x):
            v=w[x]["scene"][c]["metrics"][k]
            return round(v*d) if d>1 else v
        return [value(w,a)-value(w,b) for w in worlds]
    for b in ARMS[1:]:
        primary[b]=contrast(delta("11",b,"flip"),idx,2,scale=POST)
        for c in SCENES:
            for k,limit in MARGINS.items():
                risks[f"{b}/{c}/{k}"]=contrast(delta("11",b,c,k),idx,24,limit,
                                               {"S":POST,"C":POST,"U":600}.get(k,1))
    for c in SCENES:
        for a,b in pairs:
            effects[f"{c}/{a}-{b}"]=contrast(delta(a,b,c),idx,10,scale=POST)
        interaction=[x-y for x,y in zip(delta("11","01",c),delta("10","00",c),strict=True)]
        effects[c+"/interaction"]=contrast(interaction,idx,10,scale=POST)
    return dict(means=means,totals=dict(counts),primary=primary,risks=risks,effects=effects,
                protected=all(v["passed"] for d in (primary,risks) for v in d.values()))


def main():
    p=ArgumentParser()
    p.add_argument("--root",type=Path,default=HERE)
    p.add_argument("--cache",type=Path)
    op=p.add_mutually_exclusive_group()
    op.add_argument("--lock",action="store_true")
    op.add_argument("--prepare",action="store_true")
    op.add_argument("--run",action="store_true")
    opt=p.parse_args()
    if opt.lock:
        require(not (HERE/LOCK).exists(),"already locked")
        save_json(HERE/LOCK,protocol())
        return
    lock=check()
    if opt.prepare:
        require(opt.cache and not opt.cache.exists(),"specify new cache")
        def controls():
            for i,seed in enumerate(SEEDS,1):
                for row in sample(seed):
                    yield dict(row,lock=lock)
                if i%8==0:
                    print("controls",i,flush=True)
        save_rows(opt.cache,controls())
        return
    version=stamp()
    archive,record=opt.root/DATA,opt.root/REPORT
    if opt.run:
        require(not archive.exists() and not record.exists(),"new directory required")
        def records():
            bank=load_rows(opt.cache) if opt.cache else None
            for i,seed in enumerate(SEEDS,1):
                yield trial(seed,"11")
                if bank is not None:
                    for a in ARMS[1:]:
                        row=next(bank)
                        require(row.pop("lock")==lock and row["seed"]==seed and row["arm"]==a,
                                "mismatched controls")
                        yield row
                else:
                    yield from sample(seed)
                if i==1 or i%4==0:
                    print("completed",i,flush=True)
            if bank is not None:
                require(next(bank,None) is None,"control tail")
        save_rows(archive,records())
    result=summarize(load_rows(archive))
    require(stamp()==version,"version changed")
    report=dict(meta=version,sha256=digest(archive),results=result)
    if opt.run:
        save_json(record,report)
    else:
        require(json.loads(record.read_bytes())==report,"summary mismatch")
    print(result["primary"],result["protected"])


if __name__=="__main__":
    main()
