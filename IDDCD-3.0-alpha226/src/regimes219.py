"""Confirm a post-hoc setting contrast, then randomize the temporal pattern of downtime."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import fmean
from unittest.mock import patch
import json

import bench218
from bench216 import check
from bench219 import Observer, make, bounds, draws
from census219 import lanes, rebuild
from check218 import calendar, physical
from data219 import HERE, digest, save_json, save_rows, load_rows
from prev212 import SITES212
from scenes217 import World217

SAMPLES=(tuple(range(2197700,2197828)),tuple(range(2197900,2197964)))
NATURAL=("burst","patch")
SCHEDULES=("local_block","local_shuffle","all_block","all_shuffle")
ARMS=(("adaptive219","adaptive218","passive219","passive218"),
      ("adaptive219","routeoff219","passive219","passive218"))
CONTRAST=({"full":("adaptive219","adaptive218"),"R":("passive219","passive218")},
          {"R":("passive219","passive218"),"A":("adaptive219","routeoff219"),
           "V":("adaptive219","passive219")})
WARM=160
BLOCK=80
REPEAT=20
ALL=tuple(range(20))
BASE=(1024,WARM+BLOCK*REPEAT)


def plans(which):
    rng=Random(2197940 if which==0 else 2197950)
    tasks=[]
    for k in SAMPLES[which]:
        if not which:
            tasks.extend((k,s,rng.getrandbits(64),BASE[0]) for s in NATURAL)
        else:
            stream=rng.getrandbits(64)
            tasks.extend((k,s,stream,BASE[1]) for s in SCHEDULES)
    return tasks


@lru_cache(maxsize=3)
def design(k):
    # Character-labelled generators are separate from the numeric bootstrap and
    # assignment seeds. Each pair uses precisely the same within-block permutation.
    r=Random("IDDCD219/balanced/"+str(k))
    conditions=[[] for _ in SCHEDULES]
    for _ in range(REPEAT):
        perm=r.sample(ALL,20)
        groups=[tuple(sorted(perm[j:j+5])) for j in range(0,20,5)]
        down,shift=r.randrange(4),r.randrange(80)
        blocks=[((i+shift)%BLOCK)//20 for i in range(BLOCK)]
        local=[groups[q] for q in blocks]
        shared=[ALL if q==down else () for q in blocks]
        order=r.sample(range(BLOCK),BLOCK)
        for seq,original in ((local,conditions[0]),(shared,conditions[2])):
            original.extend(seq)
        conditions[1].extend(local[j] for j in order)
        conditions[3].extend(shared[j] for j in order)
    return tuple(((),)*WARM+tuple(sequence) for sequence in conditions)


def verify_design(sets):
    check(len(sets)==4 and all(len(r)==BASE[1] and not any(r[:WARM]) for r in sets),
          "different warmup")
    for start in range(WARM,BASE[1],BLOCK):
        conditions=[table[start:start+BLOCK] for table in sets]
        for j,seq in enumerate(conditions):
            check(Counter(i for down in seq for i in down)==Counter({i:20 for i in ALL}),
                  "station not balanced")
            sizes=Counter(map(len,seq))
            check(sizes==({5:80} if j<2 else {20:20,0:60}),"unequal downtime")
        a,b,c,d=conditions
        check(Counter(zip(a,c))==Counter(zip(b,d)),"permutations")
        check(sum(x!=y for x,y in zip(a,a[-1:]+a[:-1]))==4 and
              sum(x!=y for x,y in zip(c,c[-1:]+c[:-1]))==2,"broken blocked intervals")


class BalancedWorld(World217):
    def __init__(self,seed,scene):
        super().__init__(seed,"clean")
        self.interruptions=design(seed)[SCHEDULES.index(scene)]
        self.regime=scene

    def step(self,action,tokens=0):
        self._fault=SITES212.index(self.site) in self.interruptions[self.t]
        return super().step(action,tokens)


def trial(task):
    k,s,stream,n=task
    controlled=s in SCHEDULES
    cls=BalancedWorld if controlled else World217
    data={}; traces={}
    with patch.object(bench218,"World217",cls):
        for arm in ARMS[controlled]:
            log=Observer(arm)
            r=bench218.trajectory(k,s,arm,stream,n,factory=make,observer=log)
            traces[arm]=log.finish(r)
            data[arm]=r
    return dict(task=list(task),arms=data,ledger=traces)


def check_row(row):
    k,s,stream,n=row["task"]
    controlled=s in SCHEDULES
    arms=ARMS[controlled]
    check(set(row["arms"])==set(arms)==set(row["ledger"]),"study roster")
    initial,clock=calendar(k,"clean" if controlled else s,n)
    if controlled:
        schedules=design(k)
        verify_design(schedules)
        interruptions=schedules[SCHEDULES.index(s)]
        clock=tuple(t[:3]+(blocked,)+t[4:] for t,blocked in zip(clock,interruptions,strict=True))
    out={}
    for m in arms:
        stats=row["arms"][m]
        bench218.validate("adaptive218" if m.endswith("219") else m,stats,n)
        rebuild((initial,clock),m,stats,row["ledger"][m])
        check(not m.startswith("passive") or not stats["cross"],"unexpected check")
        if not controlled:
            out[m]=dict(D=stats["gap"],S=stats["severe"],L=stats["longest"],cross=stats["cross"])
            continue
        state=initial
        cmd,lo,flags,_=lanes(row["ledger"][m],n)
        loss=0.
        run=longest=high=checks=0
        for i,tick in enumerate(clock):
            state,D,h,*_=physical(state,tick,i,cmd[i],lo[i]+256*(flags[i]>>7))
            if i<WARM:
                continue
            loss+=D
            high+=h
            run=run+1 if h else 0
            longest=max(longest,run)
            checks+=int(((flags[i]>>4)&7)==4)
        out[m]=dict(D=loss/(n-WARM),S=high/(n-WARM),L=longest,cross=checks,
                    warm=sha256(bytes(cmd[:WARM])+bytes(lo[:WARM])+bytes(flags[:WARM])).hexdigest())
    return dict(task=row["task"],metrics=out)


def effect(values):
    if len(values)==2:
        a,b=values
        return dict(burst=a,patch=b,interaction=a-b)
    a,b,c,d=values
    return dict(local_block=a,local_shuffle=b,all_block=c,all_shuffle=d,
                local_interaction=a-b,all_interaction=c-d,interaction=(a-b)-(c-d))


def summarize(rows,c):
    check([tuple(item["task"]) for item in rows]==plans(c),"regime population")
    seeds=SAMPLES[c]; scenes=SCHEDULES if c else NATURAL
    data={(r["task"][0],r["task"][1]):r["metrics"] for r in rows}
    if c:
        for k in seeds:
            for m in ARMS[c]:
                check(len({data[k,s][m]["warm"] for s in scenes})==1,"different paths before intervention")
    table={s:{m:{t:fmean(data[k,s][m][t] for k in seeds) for t in ("D","S","L","cross")}
              for m in ARMS[c]} for s in scenes}
    boot=draws(len(seeds),2197951 if c else 2197941)
    family=21 if c else 6
    tests={}
    for label,(a,b) in CONTRAST[c].items():
        v=[effect([data[k,s][a]["D"]-data[k,s][b]["D"] for s in scenes]) for k in seeds]
        group=tests[label]={}
        for key in v[0]:
            values=[z[key] for z in v]
            ci=bounds(values,boot,family)
            group[key]=dict(mean=fmean(values),interval=ci,
                            direction="higher" if ci[0]>0 else "lower" if ci[1]<0 else "open")
    check(sum(len(x) for x in tests.values())==family,"family size")
    return dict(arms=list(ARMS[c]),n=len(seeds),worlds=len(rows),actions=len(rows)*len(ARMS[c])*BASE[c],
                scored=len(rows)*len(ARMS[c])*(BASE[c]-(WARM if c else 0)),
                table=table,contrasts=tests,family=family)


def batch(function,items,parallel):
    with ProcessPoolExecutor(max_workers=parallel) as pool:
        for j,item in enumerate(pool.map(function,items),1):
            if j%16==0:
                print(function.__name__,j,flush=True)
            yield item


def main():
    p=ArgumentParser()
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    path=args.out/"regimes219.jsonl.gz"
    dest=args.out/"regimes219.json"
    if not args.check:
        save_rows(path,batch(trial,plans(0)+plans(1),args.jobs))
    rows=list(batch(check_row,load_rows(path),args.jobs))
    first=len(plans(0))
    r0=summarize(rows[:first],0); r1=summarize(rows[first:],1)
    test=r0["contrasts"]["full"]
    result=dict(archive=digest(path),actions=r0["actions"]+r1["actions"],original=r0,controlled=r1,
                reversal=(test["burst"]["direction"]=="higher" and test["patch"]["direction"]=="lower"))
    if args.check:
        check(result==json.loads(dest.read_bytes()),"regime summary")
    else:
        save_json(dest,result)
    print(result["actions"],"steps verified",result["reversal"],flush=True)


if __name__=="__main__":
    main()
