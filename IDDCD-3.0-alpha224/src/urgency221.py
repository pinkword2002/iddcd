"""Match the three proposal rankings to a fixed natural history, without changing it."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json

import fork221 as branches
from audit220 import NoWorld
from bench221 import frozen
from check218 import require
from data219 import HERE,load_rows,save_rows,save_json,digest,jsonline
from extra221 import N,assignments,work,read_one
from mind221 import Individual221
from prev212 import Habitat212
from scenarios221 import setup,FACTOR
from stats220 import paired,resamples

DRAW=32159002
B=100_000
LOCK=HERE/"urgency_lock221.json"
SCENES=branches.SCENARIOS
SPAN=20*96


class Watch(Individual221):
    """Public log of only the current proposal. No feedback from the scorer."""
    slate=None
    def _relief219(self,o,d,paths,frontier,ranked,local,cache,rates,pressure):
        super()._relief219(o,d,paths,frontier,ranked,local,cache,rates,pressure)
        x=self._report220
        require(self.slate is None,"multiple rankings in one decision")
        if not x["screen"]:
            return
        neutral=x["neutral"]
        protected=x["priority"]
        actual=max(ranked,key=lambda y:y[0])[1]
        brake=self._report221["brake"]
        require((protected==actual and brake is None) or (
                 brake and (brake["before"],brake["after"])==(protected,actual)),
                "unidentified ranking stage")
        def read(site):
            if site is None:
                return None,None,0
            return site,cache[site].role,len(paths[site])
        self.slate=tuple(map(read,(neutral,protected,actual)))


def score(slate,t,calendar):
    if slate is None:
        return "---"
    def label(target):
        site,job,moves=target
        if job is None:
            return "?"
        require(site is not None and 0<=moves<=6 and t+moves<len(calendar),"invalid claim")
        return "C" if calendar[t+moves].law[site][0]==job else "W"
    return "".join(map(label,slate))


def scene(seed,stream,tag):
    a=Watch(714,stream=stream)
    w,parts=setup(seed,tag,N)
    spans=[]
    calendar=[]
    for period in parts:
        if period.opening is not None:
            spans.append(len(calendar))
        calendar.extend([period]*period.count)
    require(len(calendar)==N and len(spans)==20 and
            all(r-l>=96 for l,r in zip(spans,spans[1:])),"bad block")
    call=set(spans)
    previous=-N
    counts=Counter()
    changes=[]
    pair=Counter()
    path=[]
    with patch.object(Habitat212,"__getattribute__",NoWorld.read):
        for t,period in enumerate(calendar):
            if t in call:
                previous=t
                seen=False
            a.slate=None
            path.append(branches.tick(w,a,period))
            if t-previous<96:
                key=score(a.slate,t,calendar)
                counts[key]+=1
                if a.slate and a.slate[1][0]!=a.slate[2][0]:
                    pair[key]+=1
                    if not seen:
                        changes.append(t+1)
                        seen=True
    require(sum(counts.values())==SPAN,"partial block")
    return dict(counts=dict(counts),switched=dict(pair),first=changes,
                natural=sha256(jsonline(path).encode()).hexdigest())


def run(seed,stream):
    return dict(actions=len(SCENES)*N,scenes={s:scene(seed,stream,s) for s in SCENES})


def alignment(rows,base):
    checked=matched=0
    for item,archived in zip(rows,load_rows(base),strict=True):
        require((item["seed"],item["stream"])==(archived["seed"],archived["stream"]),
                "mismatching subjects")
        for k in SCENES:
            ref=archived["scenes"][k]
            observed=item["scenes"][k]
            require(ref["natural"]==observed["natural"],"logging changed action",item["seed"],k)
            changed=[e["t"] for e in ref["events"] if e["kind"]=="brake"]
            require(observed["first"]==changed,"wrong first replacement")
            checked+=1
            matched+=len(changed)
    return dict(aligned=checked,firsts=matched,fork=digest(base))


def totals(rows,cases):
    joint=Counter()
    swapped=Counter()
    for row in rows:
        for name in cases:
            m=row["scenes"][name]
            joint.update(m["counts"])
            swapped.update(m["switched"])
    n=len(rows)*len(cases)*SPAN
    require(sum(joint.values())==n and all(len(k)==3 and (k=="---" or set(k)<=set("CW?"))
            and v>=swapped[k]>=0 for k,v in joint.items()) and set(swapped)<=set(joint),
            "invalid rating")
    result=dict(n=n,unranked=joint["---"],joint=dict(joint),changed=sum(swapped.values()),
                switched=dict(swapped))
    for i,k in enumerate("NPB"):
        result[k]={label:sum(v for key,v in joint.items() if key[i]==label) for label in "CW?"}
        result[k]["new"]=sum(v for key,v in joint.items() if key[0]!="W" and key[i]=="W")
    return result


def summary(rows):
    counts={"eight":totals(rows,FACTOR)}
    for s in SCENES:
        counts[s]=totals(rows,[s])
    cluster=[totals([r],FACTOR) for r in rows]
    scale=10_000/(SPAN*len(FACTOR))
    def contrast(target,base,metric):
        adjust=[z[target][metric]-z[base][metric] for z in cluster]
        p=paired(adjust,resamples(len(rows),DRAW,B),7,strict=True)
        return dict(mean=p["mean"]*scale,interval=[x*scale for x in p["interval"]],
                    lower=p["lower"],higher=p["higher"],equal=p["equal"])
    compare={a+b+"_"+c:contrast(a,b,c) for a,b in ("PN","BP","BN") for c in "WC"}
    compare["BP_new"]=contrast("B","P","new")
    return dict(seeds=len(rows),actions=sum(r["actions"] for r in rows),draw=DRAW,resamples=B,
              opportunities=SPAN*len(SCENES)*len(rows),counts=counts,comparison=compare,
              amplification=compare["PN_W"]["interval"][0]>0,
              mitigation=max(compare[k]["interval"][1] for k in ("BP_W","BP_new"))<0,
              correct_preserved=compare["BP_C"]["interval"][0]>=0)


def inputs():
    return dict(main=frozen(),files={p:digest(HERE/p) for p in (
                "urgency221.py","urgency_plan221.md","fork_lock221.json","fork221.py","extra221.py")})


def main():
    p=ArgumentParser()
    g=p.add_mutually_exclusive_group()
    for name in ("demo","check","freeze","sample"):
        g.add_argument("--"+name,action="store_true")
    p.add_argument("--jobs",type=int,default=1)
    p.add_argument("--scratch",type=Path,default=HERE/".runtime"/"urgency")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--fork",type=Path,default=HERE/"fork221.jsonl.gz")
    args=p.parse_args()
    if args.demo:
        sample=scene(32100077,49,"pulses")
        ref=branches.trial(32100077,49,"pulses")
        require(sample["natural"]==ref["natural"] and sample["first"]==
            [e["t"] for e in ref["events"] if e["kind"]=="brake"],"replay failed")
        print(sample)
        return
    if args.freeze:
        require(not LOCK.exists(),"already locked")
        save_json(LOCK,inputs())
        print(digest(LOCK))
        return
    require(inputs()==json.loads(LOCK.read_bytes()),"unexpected source")
    build=digest(LOCK)
    path=args.out/"urgency221.jsonl.gz"
    report=args.out/"urgency221.json"
    plans=assignments("fork")
    if args.sample:
        r=next(load_rows(path))
        seed,stream=plans[0]
        scene_one="pulses"
        require(r["seed"]==seed and r["stream"]==stream and
             r["scenes"][scene_one]==scene(seed,stream,scene_one),"different rankings")
        print("same proposals",seed,scene_one)
        return
    if not args.check:
        args.scratch.mkdir(parents=True,exist_ok=True)
        paths=[args.scratch/f"{k}.jsonl.gz" for k,s in plans]
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            tasks=[(run,a,build,u) for u,a in zip(paths,plans,strict=True)]
            for i,(identity,steps) in enumerate(pool.map(work,tasks),1):
                print(i,len(tasks),steps,identity[:8],flush=True)
        save_rows(path,(read_one(u,build,a) for u,a in zip(paths,plans,strict=True)))
    rows=list(load_rows(path))
    require([(r["seed"],r["stream"]) for r in rows]==plans and
            all(r["build"]==build for r in rows),"different cohort")
    result=dict(source=digest(path),build=build,**alignment(rows,args.fork),**summary(rows))
    if args.check:
        require(result==json.loads(report.read_bytes()),"different rankings or statistics")
    else:
        save_json(report,result)
    print(digest(report),flush=True)


if __name__=="__main__":
    main()
