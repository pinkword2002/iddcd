"""Alpha 220 closed-loop competition. Sampling, controls and thresholds are fixed in plan220.md."""
from argparse import ArgumentParser
from base64 import b64encode
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from random import Random
from statistics import fmean
import zlib

from bench216 import check
from bench218 import trajectory,validate as check218
from bench219 import make as make219,Observer,MODES as M219,SCENES
from data219 import HERE,digest,load_rows,save_json,save_rows,jsonline
from kernel220 import study_id
from mind220 import Individual220,MODES
from rival220 import Rival220
from stats220 import resamples,paired,prematch,difference,REPS

OWN="adaptive220"
EXTERNAL=("adaptive219","adaptive218","mute12","rival219","rival220","shadow")
# The bit weights are 4 for need coordination, 2 for service recovery, 1 for route rechecking.
FACTOR=("adaptive219","repair220","rescue220","bothonly220","oldboth220","oldreturn220",
        "oldmap220",OWN)
OTHER=("unprotected220","static220","noage220","nolearn220","passive220","noforecast220","noguide220")
INTERNAL=FACTOR[1:-1]+OTHER
BASE=(OWN,)+EXTERNAL+INTERNAL
LONG=(OWN,"adaptive219","repair220","unprotected220")
PHASES=("main","longrun","extended")
SEEDS=(tuple(range(2201000,2201128)),tuple(range(2203000,2203128)),tuple(range(2204000,2204016)))
LENGTH=(1024,10000,100000)
METRICS=("gap","severe","longest","single","cap")
MARGINS=dict(gap=0.,severe=0.,longest=25.,single=12.,cap=.005)
BENCH_FILES=("rival220.py","rival219.py","rival218.py","audit217.py","audit216.py","bench216.py",
             "bench217.py","bench218.py","bench219.py","bench220.py","data219.py","stats220.py")
DEFAULT_FIELDS=("gap","severe","longest","single","cap","worst","excess","service","paid",
                "reads","cross","tokens","fees","double_miss","moves")


def arms(group):
    return LONG if group=="extended" else BASE


def tag(group):
    if group not in PHASES:
        raise ValueError("unknown horizon")
    return group+"220"


def jobs(group):
    j=PHASES.index(group)
    rng=Random(2209511+j)
    return [(seed,scene,rng.getrandbits(64),LENGTH[j]) for seed in SEEDS[j] for scene in SCENES]


def make(mode,stream):
    if mode in MODES:
        return Individual220(714,mode,stream=stream)
    if mode=="rival220":
        return Rival220(714,stream=stream)
    return make219(mode,stream)


class Record(Observer):
    def __init__(self,mode,n):
        super().__init__(mode)
        self.new=self.new or mode in MODES
        self.ages=[0]*5
        self.peaks=[0]*5
        self.cap=self.worst=self.excess=0
        self.blocks=[]
        self.marks=bytearray()
        self.extended=n==100000
        self.now=[0.,0,0,0,0]
        self.run=0

    def collect(self,n,a,o,r,cmd,z,*,signal,high,reads):
        super().collect(n,a,o,r,cmd,z,signal=signal,high=high,reads=reads)
        maximum=max(r.gaps)
        self.cap+=maximum==1.
        self.worst+=maximum
        self.excess+=max(0.,maximum-.75)
        for j,g in enumerate(r.gaps):
            self.ages[j]=self.ages[j]+1 if g>=.75 else 0
            if self.ages[j]>self.peaks[j]:
                self.peaks[j]=self.ages[j]
        if self.mode in MODES:
            check(a.age220==tuple(self.ages),"severe ages drift")
            x=a._report220
            check(x["start"]==n and (not x["screen"] or x["changed"]==(x["neutral"]!=x["priority"])),
                  "ranking drift",n)
            if x["alias"] is not None:
                prior,applied,goal,age=x["alias"]
                check(prior!=cmd==applied and cmd in (1,2,3) and age>0 and
                      self.mode not in ("oldmap220","oldboth220","rescue220","replay220"),"bad recheck",n)
            self.marks.append((x["alias"][0] if x["alias"] else 0)|
                              int(x["screen"])<<2|int(x["changed"])<<3)
        if self.extended:
            self.now[0]+=sum(r.gaps)/5
            self.now[1]+=high
            self.now[2]+=maximum==1.
            self.run=(self.run+1) if high else 0
            self.now[3]=max(self.run,self.now[3])
            self.now[4]=max(self.now[4],min(max(self.ages),1+(n-1)%10000))
            if n%10000==0:
                # For block maxima, truncate runs at *both* block edges.
                self.blocks.append(dict(end=n,gap=self.now[0]/10000,severe=self.now[1]/10000,
                       cap=self.now[2]/10000,longest=self.now[3],single=self.now[4]))
                self.now=[0.,0,0,0,0]
                self.run=0

    def finish(self,row):
        ledger=super().finish(row)
        n=len(self.lanes[0])
        row.update(cap=self.cap/n,capped=self.cap,single=max(self.peaks),
                   by_need=self.peaks,worst=self.worst/n,excess=self.excess/n)
        if self.extended:
            row["blocks"]=self.blocks
        if self.mode in MODES:
            row["progress220"]=self.next.progress220()
            row["marks"]=b64encode(zlib.compress(self.marks,6)).decode("ascii")
        return ledger


def check_arm(m,v,n):
    check218("adaptive218" if m in MODES+M219 else m,v,n)
    check(v["capped"]/n==v["cap"] and 0.<=v["cap"]<=v["severe"]<=1. and
          0.<=v["excess"]<=.25 and v["gap"]<=v["worst"]+1e-12<=1.+1.1e-12,"severity")
    peaks,totals=v["by_need"],v["severe_by_need"]
    check(len(peaks)==len(totals)==5 and max(peaks)==v["single"]<=v["longest"] and
          all(0<=a<=b<=v["high"] for a,b in zip(peaks,totals)) and sum(totals)>=v["high"],"individual duration")
    if m in MODES+M219:
        x=v["progress219"]
        check(x["completed"]+x["pending"]==x["invited"]==v["timing"]["invited"] and
              0<=x["pending"]<=2 and x["authorized"]==v["cross"] and x["cancelled"]==0 and
              0<=x["second_authorized"]<=x["second"]<=x["alternatives"]<=x["invited"] and
              x["probability_shift"]==v["timing"]["probability_shift"],"forecast entries")
    if m in MODES:
        a=v["progress220"]
        check(0<=a["changed"]<=a["screened"]<=n and
              0<=a["disproved"]<=a["aliases"]<=v["moves"] and
              0<=a["index"]<=20 and 0<=a["active"]<=20 and
              0<=a["learned"]<=12 and 0<=a["movements"]<=60 and
              a["reopened"]==a["same"]+a["new_role"]+a["new_use"] and
              a["returns"]==a["reopened"]+a["failed_again"] and
              a["returns"]+a["active"]==v["double_miss"] and
              0.<=a["brier_sum"]<=a["returns"] and 0.<=a["prior_sum"]<=a["returns"],"220 totals",m)
        if m in ("unprotected220","bothonly220","repair220","rescue220","replay220"):
            check(a["changed"]==0,"protected in ablation")
        if m=="passive220":
            check(not v["cross"] and not v["progress219"]["invited"],"checks off")
    if m in ("rival220","rival219"):
        check(v["paid"]==v["reads"]==v["cross"]==0,"simple policy budget")
    if n==100000:
        b=v["blocks"]
        check([q["end"] for q in b]==list(range(10000,n+1,10000)),"block timing")
        for metric in ("gap","severe","cap"):
            check(abs(fmean(x[metric] for x in b)-v[metric])<3e-12,"block counts")
        check(all(0<=q["single"]<=q["longest"]<=v["longest"] and q["single"]<=v["single"]
                  and q["longest"]<=10000*q["severe"]+1e-9 for q in b),"block durations")


def trial(job,modes=BASE):
    seed,scene,stream,n=job
    records,ledger={},{}
    for m in modes:
        log=Record(m,n)
        row=trajectory(seed,scene,m,stream,n,factory=make,observer=log)
        ledger[m]=log.finish(row)
        check_arm(m,row,n)
        records[m]=row
    return dict(seed=seed,scene=scene,stream=stream,arms=records,ledger=ledger)


def validate(row,job,modes):
    check((row["seed"],row["scene"],row["stream"])==job[:3] and
          set(row["arms"])==set(row["ledger"])==set(modes),"mismatched design")
    for m,v in row["arms"].items():
        check_arm(m,v,job[3])


def summary(rows,modes,n):
    result={}
    for scene in ("all",*SCENES):
        table=result[scene]={}
        for m in modes:
            a=[r["arms"][m] for r in rows if scene=="all" or r["scene"]==scene]
            v=table[m]={k:fmean(q[k] for q in a) for k in DEFAULT_FIELDS}
            for k,div in (("need",1.),("severe_by_need",n),("by_need",1.)):
                v[k]=[fmean(q[k][i]/div for q in a) for i in range(5)]
            v["worst_tenth"]={f:fmean(sorted([q[f] for q in a],reverse=True)[:ceil(len(a)/10.)])
                              for f in METRICS}
            v["counts"]={k:sum(q[k] for q in a) for k in ("reads","cross","paid","moves","double_miss")}
            if m in MODES:
                xs=[q["progress220"] for q in a]
                values={k:sum(q[k] for q in xs) for k in
                  ("changed","screened","disproved","aliases","returns","reopened","same","new_role",
                   "new_use","failed_again","brier_sum","prior_sum")}
                v["counts"].update(values)
                for key,score in (("brier_sum","brier"),("prior_sum","prior_brier")):
                    v[score]=values[key]/values["returns"] if values["returns"] else None
            if n==10000:
                v["periods"]=[dict(end=1000*(i+1),
                       gap=fmean(q["periods"][i]["loss"]/1000 for q in a),
                       severe=fmean(q["periods"][i]["high"]/1000 for q in a)) for i in range(10)]
            if n==100000:
                v["blocks"]=[dict(end=10000*(i+1),**{k:fmean(q["blocks"][i][k] for q in a)
                            for k in METRICS}) for i in range(10)]
    return result


def comparisons(blocks,competitors,draws,*,trend=False):
    result={}
    for m in competitors:
        out=result[m]={}
        for f in METRICS:
            def val(row):
                if not trend:
                    return row[f]
                x=row["blocks"]
                return (x[-1][f]+x[-2][f]-x[0][f]-x[1][f])*.5
            ds=difference(blocks,OWN,m,val)
            out[f]=paired(ds,draws,len(competitors)*len(METRICS),
                          MARGINS[f] if not trend else 0.,strict=f in ("gap","severe"))
    return result


def summarize(rows,group):
    idx=PHASES.index(group)
    tasks=jobs(group)
    modes=arms(group)
    n=LENGTH[idx]
    for row,job in zip(rows,tasks,strict=True):
        validate(row,job,modes)
    means=summary(rows,modes,n)
    blocks=prematch(rows,modes,len(SCENES))
    reps=resamples(len(blocks),2209911+idx)
    ext=EXTERNAL if group!="extended" else LONG[1:]
    comp=comparisons(blocks,ext,reps)
    passed=[v["passed"] for m in ext for v in comp[m].values()]
    analysis={}
    if group!="extended":
        extra=comparisons(blocks,modes[len(ext)+1:],reps)
        comp.update(extra)
        analysis["protected"]={m:q["severe"]["improved"] and q["single"]["improved"] and
                  q["gap"]["interval"][1]<=.005 for m,q in extra.items()}
        analysis["extra_check"]=analysis["protected"]["passive220"] and comp["passive220"]["gap"]["improved"]
        analysis["per_need"]={}
        for m in ("adaptive219","repair220","unprotected220"):
            cmp=analysis["per_need"][m]={}
            for f,div in (("need",1),("severe_by_need",n)):
                cmp[f]=[paired(difference(blocks,OWN,m,lambda v:v[f][i]/div),reps,30,strict=True)
                        for i in range(5)]
    else:
        analysis["trend"]=comparisons(blocks,ext,reps,trend=True)
    return dict(arms=list(modes),seeds=len(blocks),steps=n,worlds=len(rows),
                actions=n*len(rows)*len(modes),means=means,comparisons=comp,
                external_all=all(passed),external_passed=sum(passed),external_total=len(passed),
                draws=REPS,**analysis)


def fingerprint():
    return sha256(jsonline([study_id(),[(x,digest(HERE/x)) for x in BENCH_FILES]]).encode()).hexdigest()


def load(out,group):
    return list(load_rows(Path(out)/(tag(group)+".jsonl.gz")))


def calculate(group,out,workers):
    tasks=jobs(group)
    modes=arms(group)
    cache=out/".runtime"/tag(group)/fingerprint()
    cache.mkdir(parents=True,exist_ok=True)
    complete={}
    missing=[]
    for i,job in enumerate(tasks):
        path=cache/f"{i}.jsonl.gz"
        if path.is_file():
            [row]=load_rows(path)
            validate(row,job,modes)
            complete[i]=row
        else:
            missing.append(i)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows=pool.map(trial,(tasks[i] for i in missing),(modes for i in missing))
        for i,row in zip(missing,rows,strict=True):
            save_rows(cache/f"{i}.jsonl.gz",[row])
            complete[i]=row
            if len(complete)%5==0:
                print(group,len(complete),len(tasks),flush=True)
    check(cache.name==fingerprint(),"study sources changed during run")
    rows=[complete[i] for i in range(len(tasks))]
    save_rows(out/(tag(group)+".jsonl.gz"),rows)
    return rows


def main():
    p=ArgumentParser()
    p.add_argument("--group",choices=PHASES,default="main")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--recount",action="store_true")
    args=p.parse_args()
    rows=load(args.out,args.group) if args.recount else calculate(args.group,args.out,args.jobs)
    result=summarize(rows,args.group)
    path=args.out/(tag(args.group)+".json")
    if args.recount:
        check(result==json.loads(path.read_bytes()),"different statistics")
    else:
        save_json(path,result)
    print(args.group,result["actions"],result["external_passed"],result["external_total"])

if __name__=="__main__":
    main()
