"""Rebuild offer eligibility and check the post-grading cue restrictions."""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter
import json
from struct import iter_unpack

from analysis225 import finalize
from calendar226 import numeric
from check225 import measured,score,replay
from check_duration226 import Reconstruction
from data219 import HERE,digest,jsonline
from duration226 import TAGS
from factor_verify225 import Reader,mask
from horizon224 import unpack
from lab225 import require,readback
from proof226 import verify
import bench226 as b
import cue226 as u


def accepted(name,reason):
    if reason=="related":
        return name in {"full","linked"}
    if reason=="other":
        return name in {"full","other"}
    if reason=="duration":
        return name!="none"
    raise ValueError(reason)


def application(name,plan,submitted,scores):
    require(0<=submitted<1<<20 and not (submitted&~plan["before"]),"outside ledger")
    proposed,applied=0,0
    by_station={}
    for day,s,code,_,_,_ in scores:
        require(day==plan["t"],"out of time")
        if submitted>>s&1:
            require(s not in by_station,"duplicate")
            proposed|=1<<s
            reason=TAGS[code]
            if accepted(name,reason):
                applied|=1<<s
                by_station[s]=reason
    require((proposed,applied)==(submitted,plan["released"]),"wrong filter",name,plan["t"])
    return by_station


def examine(name,initial,ticks,prefix,path,data):
    offers=[v for v, in iter_unpack("<I",b64decode(data["offers"],validate=True))]
    require(len(offers)==u.POST,"missing offers")
    seq=list(b.plans(data,path))
    auditor=Reader(initial)
    book=Reconstruction()
    evidence=[]
    seen=0
    count=Counter(new=0,wrong=0,correct=0,original=0,released=0,visible=0)
    for j,(act,day) in enumerate(zip(prefix+path,ticks,strict=True)):
        mapping=auditor.versions.book
        site=auditor.state[0]
        actual=day[2]
        if j>=u.CUT:
            k=j-u.CUT
            p=seq[k]
            require((p["high"],p["lens"])==(auditor.high(),mask(auditor.scope())),
                    "personal inference")
            proposed=offers[k]
            details=book.permissions(j,dict(p,released=proposed))
            allowed=application(name,p,proposed,details)
            count["original"]+=proposed.bit_count()
            count["released"]+=len(allowed)
            for s,reason in allowed.items():
                if p["mask"]>>s&1:
                    continue
                count["visible"]+=1
                if not (seen>>s&1):
                    result="correct" if mapping[s][0]==actual[s] else "wrong"
                    count["new"]+=1
                    count[result]+=1
                    count[reason+"."+result]+=1
                    seen|=1<<s
        charge=None
        if act[1]&32:
            charge=(j+1,site,mapping.get(site,(None,))[0],actual[site])
            seen&=~(1<<site)
            evidence.append(charge)
        auditor.advance(act,day)
        book.at(j+1,charge)
    final=data["new"]
    verify(evidence,seq,steps=u.N,final=final,teacher=data["teacher"])
    require(count["new"]==count["correct"]+count["wrong"] and
            count["visible"]==final["release"]["visible"] and
            count["released"]==final["release"]["released"] and
            all(book.counts[k]==n for k,n in final["duration"]["tally"].items()),"invalid count")
    return count


def inspect(spec,row):
    seed,pace,_=spec
    base,days,sig,_=numeric(seed)
    ticks=days[:u.N]
    require(row["calendar"]==sig and set(row["arms"])==set(u.ALLOWED),"trial identity")
    head=unpack(row["prefix"],u.CUT)
    state,_,_=replay(head,base,ticks)
    arms={}
    for name in u.ALLOWED:
        data=row["arms"][name]
        path=unpack(data["actions"],u.POST)
        gaps=measured(data,path,head,u.CUT,ticks,state)
        flags=score(gaps)
        flags["S"]=sum(max(g)>=.75 for g in gaps)
        flags["C"]=sum(max(g)==1. for g in gaps)
        arms[name]=dict(values=flags,first=examine(name,base,ticks,head,path,data))
    return dict(seed=seed,pace=pace,arms=arms)


def cold(spec,row):
    require(jsonline(u.run(spec,False))==jsonline(row),"restart",spec)
    for name in ("full","none"):
        prefix,result=u.original(spec,name)
        reference={k:v for k,v in row["arms"][name].items() if k!="offers"}
        require(prefix==row["prefix"] and jsonline(result)==jsonline(reference),
                "plain application changed",spec,name)


def sample(jobs,data):
    n=0
    for spec,row in zip(jobs,data,strict=True):
        if n<4:
            cold(spec,row)
            n+=1
    return dict(lock=u.check(),archive=digest(HERE/(u.NAME+".jsonl.gz")),
                worlds=n,steps=n*u.N*(len(u.ALLOWED)+2))


def dev():
    for spec in u.specs(True):
        job,row=json.loads((HERE/".runtime"/f"cue{spec[0]}.json").read_bytes())
        require(tuple(job)==spec,"wrong sample")
        yield row


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    o=cli.parse_args()
    if o.dev:
        cold(u.specs(True)[0],next(dev()))
        print("independent controls OK")
    else:
        jobs=u.specs()
        finalize("sample_cue226.json",sample(jobs,readback(u.NAME,u.check(),jobs)),o.write)
