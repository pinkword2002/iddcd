"""Match expected approvals before evaluating timing on already-paired fork outcomes."""
from argparse import ArgumentParser
from math import exp,fsum
from pathlib import Path
from statistics import fmean
import json
from check218 import require
from data219 import HERE,load_rows,digest,save_json,jsonline
from extra221 import assignments,check_source
from fork221 import SCENARIOS,H,COLS
from stats220 import paired,resamples

LOCK=HERE/"timing_lock221.json"
DRAW=32159003
REPS=100000
COEFS=("P-U","P-F","F-U")
MARKS=tuple((h,m) for h in (12,32) for m in ("D","S","evidence","expense"))


def identity():
    return dict(fork=check_source("fork"),plan=digest(HERE/"timing_plan221.md"),code=digest(__file__))


def probability(score,offset):
    z=max(-24.,min(24.,390.*(.012*(score-.19))+offset))
    return .1+.8/(1.+exp(-z))


def assignment(ms):
    p=[r["p"] for r in ms]
    require(p and all(.1<=v<=.9 for v in p),"invalid probability")
    scores=[e["score"] for e in ms]
    target=fsum(p)
    n=len(p)
    u=[fmean(p)]*n
    def weights(b):
        return [probability(x,b) for x in scores]
    if min(scores)==max(scores):
        f=u
    elif abs(fsum(weights(0))-target)<1.e-13:
        f=weights(0)
    else:
        lo,hi=-48.,48.
        for _ in range(70):
            mid=(lo+hi)/2
            if fsum(weights(mid))<target:
                lo=mid
            else:
                hi=mid
        f=weights((lo+hi)/2)
    if max(abs(a-b) for a,b in zip(f,p))<1.e-13:
        f=p
    require(abs(fsum(f)-target)<1.e-11 and abs(fsum(u)-target)<1.e-11,"unmatched allocation")
    return dict(P=p,F=f,U=u)


def score(events):
    # Only the invitation probability and score enter the matched references.
    prop=assignment([{"p":e["meta"]["p"],"score":e["meta"]["score"]} for e in events])
    n=len(events)
    d={}
    for h,m in MARKS:
        j,l=H.index(h),COLS.index(m)
        change=[e["pair"][0][j][l]-e["pair"][1][j][l] for e in events]
        mean=fmean(change)
        delta={}
        for k in COEFS:
            a,b=prop[k[0]],prop[k[2]]
            delta[k]=fsum((x-y)*(v-mean) for x,y,v in zip(a,b,change,strict=True))
        require(abs(delta["P-F"]+delta["F-U"]-delta["P-U"])<1.e-11,"nonadditive")
        d[f"{h}_{m}"]=delta
    return dict(n=n,expected=fsum(prop["P"]),chosen=sum(e["meta"]["chosen"] for e in events),
                abs_move={k:fsum(abs(a-b) for a,b in zip(prop[k[0]],prop[k[2]]))
                         for k in COEFS},net=d)


def summarize(rows):
    pairs=[]
    for r,(seed,stream) in zip(rows,assignments("fork"),strict=True):
        require(r["seed"]==seed and r["stream"]==stream and set(r["scenes"])==set(SCENARIOS),
                "wrong fork")
        blocks=[]
        for scene in SCENARIOS:
            events=[e for e in r["scenes"][scene]["events"] if e["kind"]=="probe"]
            if events:
                blocks.append(score(events))
        if blocks:
            pairs.append(blocks)
    n=len(pairs)
    flat=[b for blocks in pairs for b in blocks]
    count=sum(b["n"] for b in flat)
    require(n>=2 and count>0,"insufficient invitations")
    tests={}
    for k in COEFS:
        tests[k]={}
        for h,m in MARKS:
            item=f"{h}_{m}"
            observations=[fsum(b["net"][item][k] for b in blocks)/sum(b["n"] for b in blocks)
                          for blocks in pairs]
            v=paired(observations,resamples(n,DRAW,REPS),24,strict=True)
            lo,hi=v["interval"]
            tests[k][item]={t:v[t] for t in ("mean","interval","lower","higher","equal")}
            tests[k][item]["beneficial"]=lo>0 if m=="evidence" else hi<0
    return dict(n=n,draw=DRAW,reps=REPS,opportunities=count,groups=len(flat),
          can_redistribute=sum(b["n"] for b in flat if b["n"]>1),
          expected=fsum(b["expected"] for b in flat),actual=sum(b["chosen"] for b in flat),
          distance={k:fsum(b["abs_move"][k] for b in flat)/count for k in COEFS},tests=tests)


def main():
    p=ArgumentParser()
    g=p.add_mutually_exclusive_group()
    g.add_argument("--freeze",action="store_true")
    g.add_argument("--check",action="store_true")
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    o=p.parse_args()
    if o.freeze:
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,identity())
        print(digest(LOCK))
        return
    require(identity()==json.loads(LOCK.read_bytes()),"source changed")
    source=o.data/"fork221.jsonl.gz"
    main=json.loads((o.data/"fork221.json").read_bytes())
    require(digest(source)==main["source"] and main["build"]==check_source("fork"),"history drift")
    out=o.out/"timing221.json"
    result=dict(build=digest(LOCK),source=main["source"],**summarize(load_rows(source)))
    require(result["opportunities"]==main["relevant"]["probe"]["opportunities"],"missing invitation")
    if o.check:
        require(jsonline(result)==jsonline(json.loads(out.read_bytes())),"different result")
    else:
        save_json(out,result)
    print(result["opportunities"],digest(out))


if __name__=="__main__":
    main()
