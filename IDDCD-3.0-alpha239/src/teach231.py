"""Standalone deliberate training, recorded prior and test on new receipts."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
import argparse, json

from rival222 import Teacher222
from rival226 import Anchor226
from rival227 import Witness227
from inherit231 import LANGUAGE, Returns231, roles231, size, ALL

HERE=Path(__file__).resolve().parent
FILES=("teach231.py","inherit231.py","design231.md","rival222.py","rival226.py","rival227.py")
BATCH={"train":(33100000,40),"valid":(33101000,20),"test":(33102000,40)}

def sha(raw):
    return sha256(raw).hexdigest()

def encode(obj):
    return (json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False)+"\n").encode()

def check(name,blob,write):
    f=HERE/name
    if write and not f.exists():
        with f.open("xb") as h:h.write(blob)
    if f.read_bytes()!=blob:
        raise RuntimeError(name+" drift")

def contract(write=False):
    z=encode({"design":BATCH,"steps":640,"files":{f:sha((HERE/f).read_bytes()) for f in FILES}})
    check("teach231_lock.json",z,write)
    return sha(z)

def sequence(seed,shift):
    r=Random(seed)
    world=[i%5 for i in range(20)]
    r.shuffle(world)
    old=world.copy()
    change=51
    for t in range(1,641):
        if t==change:
            if r.random() < (.35 if shift else .58):
                world=old.copy()
            else:
                a,b,c=r.sample(range(5),3)
                mapping={a:b,b:a} if not shift else {a:b,b:c,c:a}
                world=[mapping.get(x,x) for x in world]
            change+=r.randrange(5,21) if shift else r.randrange(9,33)
        if r.random()<(.12 if shift else .32):
            yield t,None,None
        else:
            v=r.randrange(20)
            yield t,v,world[v]

def simulate(seed,shift):
    ref,a,b=Teacher222(),Anchor226(),Witness227()
    chart=Returns231()
    book={}
    own_count=[[0]*5 for _ in range(20)]
    paid=0
    labels=[]
    sig=sha256()
    for t,s,k in sequence(seed,shift):
        sig.update(bytes((s if s is not None else 99,k if k is not None else 99)))
        if s is not None:
            paid+=1
            tally=own_count[s]
            top=max(tally)
            modal=tally.index(top) if tally.count(top)==1 else None
            prior=book[s][0] if s in book else None
            for w in (a,b,ref):
                w.observe(t,s,prior,k)
            chart.receive(t,s,prior,k,modal)
            tally[k]+=1
            book[s]=(k,None,t-1,0)
        base=ref.mask(t,book)
        first=a.mask(t,book)
        expert=b.mask(t,book)
        for site in sorted(base-first):
            labels.append((chart.cues(t),book[site][0],int(site not in expert)))
    return labels,paid,sig.hexdigest()

def stats(label,num,shift=False):
    normal,sham=Counter(),Counter()
    records=[]
    for i in range(num):
        seed=label+i
        rows,n,h=simulate(seed,shift)
        normal.update(rows)
        y=[r[-1] for r in rows]
        Random("sham231:"+str(seed)).shuffle(y)
        sham.update((e,k,z) for (e,k,obj),z in zip(rows,y,strict=True))
        records.append([seed,h,n,len(y),sum(y)])
    return normal,sham,records

def losses(tape):
    grouped={}
    for (trace,k,y),w in tape.items():
        grouped.setdefault(trace,[]).append((k,y,w))
    def mis(rule):
        loss=0
        for trace,labels in grouped.items():
            scope=roles231(rule,trace)
            loss+=sum(w for k,y,w in labels if (scope>>k)&1!=y)
        return loss
    return [mis(x) for x in LANGUAGE]

def pick(values):
    return min(range(len(values)),key=lambda i:(values[i],size(LANGUAGE[i]),i))

def run(dev=False):
    sig=None if dev else contract()
    dat={}
    for j,(part,(start,n)) in enumerate(BATCH.items()):
        real,sham,records=stats(33109000+j*8 if dev else start,3 if dev else n,part=="test")
        dat[part]=dict(personal=records,n=sum(real.values()),positive=sum(z[-1] for z in records),
                       errors=losses(real),control=losses(sham))
    z={}
    for tag,key in (("real","errors"),("permuted","control")):
        train=dat["train"][key]
        idx=pick(train)
        val=dat["valid"]["errors"]
        passed=val[idx]<min(val[0],val[1])
        z[tag]=dict(id=idx,rule=list(LANGUAGE[idx]),valid=passed,ties=train.count(min(train)),
                    miss=[v["errors"][idx] for v in dat.values()])
    out=LANGUAGE[z["real"]["id"]] if z["real"]["valid"] else ALL
    return dict(lock=sig,rows=dat,fit=z,active=list(out),
                trials=sum(z[2] for v in dat.values() for z in v["personal"]))

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("mode",choices=("dev","lock","write","check"))
    m=cli.parse_args().mode
    if m=="lock":
        print(contract(True))
    else:
        result=run(m=="dev")
        print(result["fit"],[(p,r["n"],r["positive"]) for p,r in result["rows"].items()])
        if m!="dev":
            output=encode(result)
            check("teach231.json",output,m=="write")
            text=("# Generated by teach231.py. Residual scope, never a grant.\n"
                  +"SCOPE231 = "+repr(tuple(result["active"]))+"\n"
                  +"CERT231 = "+repr(sha(output))+"\n")
            check("prior231.py",text.encode(),m=="write")
