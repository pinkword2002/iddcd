"""Predeclared seed-paired estimates for Alpha 221. Standard-library only.

The portable result set holds every per-seed row, including the physical
fingerprints and intervention counters. No initialization of a world or
access to original simulator parameters is required to repeat the analysis.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from math import ceil, fsum
from pathlib import Path
from statistics import fmean
import json

from check218 import require
from data219 import HERE,save_json,load_rows,save_rows,digest,jsonline
from stats220 import paired,resamples
from physical221 import manifest,decode

CAND="adaptive221"
COMPETITORS=("adaptive220","local","confirm","rival221")
AUX=("mute12","unprotected220","repair220","shadow")
MEASURES=("D","S","L","Y","C")
RISK=dict(S=.010,D=.005,L=25,Y=12,C=.005,D9=.005,S9=.010,trend=.010)
COHORT={"matrix":32119001,"retention":32129001,"sustained":32139001}
REPS=100_000
DETAIL=MEASURES+("D0","D9","S0","S9","trend","T","U","N","excess","moves","hits","fees",
        "reads","paid","tokens","cross","role_offers","role_checks")
ADAPT=("episodes","changes","corroborated","repeats","displaced","opposed_cue","linked",
       "remote","association","learned","attentive","mask_steps","revised","damped",
       "reranked","offers","started","unknown","kept","rejected")


def aslight(raw,spec):
    seed,stream,case,steps,methods,build=spec
    require((raw["seed"],raw["stream"],raw["case"],raw["steps"],raw["build"])==
        (seed,stream,case,steps,build) and set(raw["arms"])==set(methods),"unexpected sample")
    for arm,record in raw["arms"].items():
        codes=decode(record.pop("actions"),steps)
        record["action_digest"]=sha256(codes).hexdigest()
        require(abs(record["S"]-record["high"]/steps)<1.e-13 and
                abs(record["C"]-record["cap"]/steps)<1.e-13 and
                abs(fmean(record["need"])-record["D"])<5.e-12,"bad summary")
    return raw


def reduce_archive(name,folder,out):
    f=folder/(name+"221.jsonl.gz")
    write=out/(name+"_seeds221.jsonl.gz")
    save_rows(write,(aslight(record,task) for record,task in zip(load_rows(f),manifest(name),strict=True)))
    return dict(archive=digest(f),seeds=digest(write))


def getrows(name,folder):
    rows={}
    for raw,spec in zip(load_rows(folder/(name+"_seeds221.jsonl.gz")),manifest(name),strict=True):
        seed,stream,case,steps,methods,build=spec
        require((raw["seed"],raw["stream"],raw["case"],raw["steps"],raw["build"])==
            (seed,stream,case,steps,build) and set(raw["arms"])==set(methods),"different cohort")
        rows.setdefault(seed,{})[case]=raw["arms"]
    return rows


def mean(v):
    return fmean(v) if v else None


def ratio(a,b):
    return a/b if b else None


def describe(cohort,cases,methods):
    out={}
    for m in methods:
        lines=[[row[s][m] for s in cases] for row in cohort.values()]
        entries=[r for line in lines for r in line]
        avg={c:mean([r[c] for r in entries if r[c] is not None]) for c in DETAIL}
        avg["need"]=[fmean(r["need"][j] for r in entries) for j in range(5)]
        avg["need_high"]=[fmean(r["need_high"][j] for r in entries) for j in range(5)]
        avg["deciles"]=[[fmean(r["blocks"][j][ix] for r in entries) for ix in range(3)]
                           for j in range(10)]
        avg["tail"]={}
        for c in MEASURES:
            burden=[(fmean(y[c] for y in line),k) for line,k in zip(lines,cohort)]
            worst=sorted(burden,reverse=True)[:ceil(len(burden)/10)]
            avg["tail"][c]=dict(n=len(worst),mean=fmean(val for val,_ in worst),
                       maximum=worst[0][0],seed=worst[0][1])
        if entries[0]["progress"] is not None:
            avg["controller"]={k:fmean(r["progress"][k] for r in entries) for k in ADAPT}
            # Fractions here are across site-ticks, not averaged over unrelated
            # denominators. Report the raw denominator even for zero events.
            counts={k:sum(r["evidence"][k] for r in entries) for k in
                    ("revoked","false_revoked","correct","wrong","missed","preserved")}
            revoked=counts["revoked"]
            available=revoked+counts["missed"]+counts["preserved"]
            positive=revoked-counts["false_revoked"]+counts["missed"]
            claims=counts["correct"]+counts["wrong"]
            avg["site_ticks"]=dict(**counts,total=available,transposed=claims,stale=positive,
                false_fraction=ratio(counts["false_revoked"],revoked),
                transposed_error=ratio(counts["wrong"],claims),
                miss_fraction=ratio(counts["missed"],positive))
        out[m]=avg
    return out


def exact_metric(row,c,n):
    if c in ("S","C"):
        return row["high" if c=="S" else "cap"],n
    if c in ("S9","trend"):
        d=n//10
        last=round(row["S9"]*d)
        return (last-round(row["S0"]*d) if c=="trend" else last),d
    return row[c],1


def deltas(group,methods,labels,dimensions,steps):
    """Return integer contrasts for counts and lengths until *after* resampling."""
    result={}
    for label,(plus,minus) in labels.items():
        result[label]={}
        for other in methods:
            delta={}
            for c in dimensions:
                values=[]
                require(not minus or len(plus)==len(minus),"unbalanced contrasts")
                for p in group.values():
                    partial=[]
                    for subset,sign in ((plus,1),(minus,-1)):
                        for s in subset:
                            a,scale=exact_metric(p[s][CAND],c,steps)
                            b,_=exact_metric(p[s][other],c,steps)
                            partial.append(sign*(a-b))
                    values.append(fsum(partial) if c in ("D","D9") else sum(partial))
                delta[c]=(values,len(plus)*scale)
            result[label][other]=delta
    return result


def families(stage,cohort):
    start,n,steps,cases,arms=json.loads((HERE/"frozen221.json").read_bytes())["protocol"][stage]
    others=[m for m in arms if m!=CAND]
    groups={}
    def register(tag,labels,methods,dimensions,kind):
        tests=deltas(cohort,methods,labels,dimensions,steps)
        size=len(methods)*len(labels)*len(dimensions)
        for label,contrasts in tests.items():
            for model,measures in contrasts.items():
                for metric,(x,scale) in measures.items():
                    strict=(kind=="superior" and (metric=="S" or
                              (metric=="D" and model in ("passive221","early221","later221"))))
                    margin=0. if strict or kind=="diagnostic" else RISK[metric]
                    groups.setdefault(tag,[]).append(
                         (label,model,metric,x,COHORT[stage],size,margin,strict,kind,scale))
        require(len(groups[tag])==size,"family size")
    if stage=="matrix":
        factors=tuple(cases[:8])
        require(factors==tuple(k+str(t) for k in ("single","near","split","wide")
                    for t in (12,48)),"factor order")
        extra=[m for m in others if m not in COMPETITORS+AUX]
        require(len(extra)==11,"wrong number of internal mechanisms")
        register("outside",{"factor":(factors,())},COMPETITORS+AUX,MEASURES,"superior")
        register("inside",{"factor":(factors,())},extra,MEASURES,"superior")
        for key in ("S","D","Y"):
            register("scene_"+key,{s:((s,),()) for s in cases},COMPETITORS,(key,),"limit")
        diffs={"duration":(factors[1::2],factors[::2]),"spread":(factors[6:8],factors[:2]),
               "geography":(factors[4:6],factors[2:4])}
        register("contrasts",diffs,COMPETITORS,("D","S"),"diagnostic")
    elif stage=="retention":
        register("retention",{"all":(cases,())},others,MEASURES,"limit")
    else:
        for key in MEASURES+("D9","S9","trend"):
            register("long_"+key,{s:((s,),()) for s in cases},others,(key,),"limit")
    return groups


def infer(args):
    label,model,metric,x,rng,size,margin,strict,kind,scale=args
    p=paired(x,resamples(len(x),rng,REPS),size,margin*scale,strict=strict)
    lo,hi=(z/scale for z in p["interval"])
    p.update(mean=p["mean"]/scale,interval=[lo,hi],margin=margin,
             passed=hi<margin if strict else hi<=margin,improved=hi<0.,worse=lo>0.)
    if kind=="diagnostic":
        p.update(passed=None,strict=None,margin=None)
    return dict(label=label,model=model,metric=metric,**p,
            worst=max(x)/scale,best=min(x)/scale,worst_index=x.index(max(x)),best_index=x.index(min(x)))


def summarize(name,folder,workers):
    source=folder/(name+"_seeds221.jsonl.gz")
    cohort=getrows(name,folder)
    start,n,steps,cases,arms=json.loads((HERE/"frozen221.json").read_bytes())["protocol"][name]
    result=dict(n=n,steps=steps,policies=arms,calendars=cases,first=start,
              subject_actions=n*steps*len(cases)*len(arms),
              seed_sha256=digest(source),frozen=digest(HERE/"frozen221.json"),
              resamples=REPS,draw=COHORT[name],
              description={scene:describe(cohort,[scene],arms) for scene in cases},families={})
    result["description"]["all"]=describe(cohort,cases,arms)
    if name=="matrix":
        result["description"]["factor"]=describe(cohort,cases[:8],arms)
    groups=families(name,cohort)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for tag,jobs in groups.items():
            rows=list(pool.map(infer,jobs))
            passed=sum(1 for x in rows if x["passed"])
            tested=sum(x["passed"] is not None for x in rows)
            result["families"][tag]=dict(size=len(rows),passed=passed,tested=tested,
                                          eligible=(passed==tested if tested else None),cells=rows)
            print(name,tag,passed,tested,flush=True)
    result["all_gates_met"]=all(x["eligible"] is not False for x in result["families"].values())
    return result


def main():
    p=ArgumentParser()
    p.add_argument("stage",choices=(*COHORT,"all"))
    p.add_argument("--data",type=Path,default=HERE,help="raw trajectories for extraction")
    p.add_argument("--out",type=Path,default=HERE,help="seed records and estimates")
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--check",action="store_true",help="recompute from compact records and compare")
    p.add_argument("--from-seeds",action="store_true",help="omit raw extraction")
    opt=p.parse_args()
    for name in (COHORT if opt.stage=="all" else (opt.stage,)):
        output=opt.out/(name+"_stats221.json")
        if not (opt.check or opt.from_seeds):
            print(reduce_archive(name,opt.data,opt.out),flush=True)
        stats=summarize(name,opt.out,opt.jobs)
        if opt.check:
            require(json.loads(output.read_bytes())==stats,"different summary",name)
        else:
            save_json(output,stats)

if __name__=="__main__":
    main()

