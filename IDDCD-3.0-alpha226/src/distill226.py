"""Separate, post-selection, observational study. See distill226_plan.md.

Use F logs after the independent bridge physical check. The student only sees
actual receipts and scheduled 20-bit lessons. The evaluator attaches ongoing
teacher forecasts and physical labels in a separate pass after all predictions.
"""
from argparse import ArgumentParser
from collections import Counter
from statistics import fmean
import json

from analysis225 import finalize, inference, resamples
from calibrate221 import calendar
from check218 import physical
from data219 import HERE, digest, jsonline, load_rows, save_rows
from hazard226 import Empirical
from horizon224 import unpack
from lab225 import bind,contract,readback,require
from lesson226 import Shadow, CUT, HORIZONS, FIELDS, encode, SHUFFLE
import bridge226 as b

NAME = "distill226"
END = b.N-max(HORIZONS)
DRAW, REPS = 32669994,50000
LOSS = ("T-N","S-N","S-M","S-R","S-T","S-half","A-N","A-S")
MATCH = ("S-M","S-R","S-N","centered")


def check(freeze=False):
    studies = dict(bridge=b.check(),time=digest(HERE/"hazard226_lock.json"),
                   count=b.WORLDS,receipt_clock=CUT,end=END,shuffle=SHUFFLE,
                   groups=FIELDS,forecast=LOSS,fidelity=MATCH,draw=DRAW,reps=REPS)
    return bind(NAME,contract(("bridge226_lock.json","hazard226.py","hazard226.json",
             "distill226_plan.md","lesson226.py","distill226.py","distill_check226.py",
             "recovery226.py","hazard226_lock.json","analysis225.py","check218.py",
             "calibrate221.py","horizon224.py","check_bridge226.py"),studies),freeze)


def public_history(spec,row):
    seed,scene,_ = spec
    origin,days,*_ = calendar(seed,scene,b.N)
    receipts = []
    actions = unpack(row["prefix"],CUT)+unpack(row["arms"]["F"]["actions"],b.POST)
    for j,((cost,flag,_),day) in enumerate(zip(actions,days,strict=True)):
        station=origin[0]
        origin,_,bad,hit,_,_,supply,_=physical(origin,day,j,cost&7,(cost>>3)&511)
        require(flag>>4==bad+2*hit,"mistimed feedback")
        if hit:
            role=supply.index(max(supply))
            require(role==day[2][station],"delivery")
            receipts.append((j+1,station,role))
    return receipts,days


def prefix(charges):
    agent,oracle = Shadow(),Empirical()
    records=[]
    for t in range(1,CUT+1):
        observed=charges.get(t)
        agent.tick(observed)
        oracle.tick(observed)
        if agent.wants():
            records.append(agent.teach(encode(oracle.predict(observed[0],HORIZONS))))
    saved=agent.seal()
    require(not agent.sheet and not agent.scores and len(records)<=CUT//4,"lesson budget")
    return agent,dict(training=records,**saved)


def detached(agent,charges):
    queries=[]
    for t in range(CUT+1,END+1):
        agent.tick(charges.get(t))
        q=agent.predict()
        if q:
            queries.append(q)
    return queries


def predict(receipts):
    charges = {t:(s,k) for t,s,k in receipts}
    require(len(charges)==len(receipts),"duplicate date")
    agent,entry = prefix({t:y for t,y in charges.items() if t<=CUT})
    entry["test"]=detached(agent,{t:y for t,y in charges.items() if t>CUT})
    # No teaching object survives inside the student. Run the reference anew.
    source=Empirical()
    queries={q["t"]:q for q in entry["test"]}
    for t in range(1,END+1):
        source.tick(charges.get(t))
        if t in queries:
            q=queries[t]
            ep=source.active[q["site"]]
            require(ep.start==t and ep.old==q["old"],"episode alignment")
            q["T"]=list(source.predict(q["site"],HORIZONS))
    return entry


def label(row,ticks):
    for q in row["test"]:
        window=ticks[q["t"]:q["t"]+max(HORIZONS)]
        require(len(window)==max(HORIZONS),"short outcome window")
        values=[day[2][q["site"]]!=q["old"] for day in window]
        q["truth"]=[int(all(values[:h])) for h in HORIZONS]


def metrics(block):
    keys="NSTAMR"
    labels = [point for q in block for point in q["truth"]]
    data = {k:[p for q in block for p in q[k]] for k in keys}
    def sq(x,y):
        return fmean((v-w)**2 for v,w in zip(x,y,strict=True))
    def center(x):
        means=[fmean(x[i::5]) for i in range(5)]
        return [v-means[i%5] for i,v in enumerate(x)]
    truth={k:sq(x,labels) for k,x in data.items()}
    fidelity={k:sq(x,data["T"]) for k,x in data.items()}
    center_error={k:sq(center(data[k]),center(data["T"])) for k in "SM"}
    loss={k:truth[k[0]]-(truth[k[2]] if k!="S-half" else
                       (truth["T"]+truth["N"])*.5) for k in LOSS}
    match={k:fidelity["S"]-fidelity[k[2]] if k!="centered" else
                      center_error["S"]-center_error["M"] for k in MATCH}
    return dict(loss=loss,match=match,truth=truth,fidelity=fidelity,center=center_error)


def outputs(jobs,worlds):
    from distill_check226 import check as independent
    for i,(job,world) in enumerate(zip(jobs,worlds,strict=True),1):
        receipts,ticks=public_history(job,world)
        row=predict(receipts)
        label(row,ticks)
        # Refuse a mutating checker.
        raw=jsonline(row)
        independent(receipts,row,ticks)
        require(raw==jsonline(row),"reconstruction edited data")
        yield dict(seed=job[0],record=row)
        if not i%16:
            print(NAME,i,flush=True)


def analyze(data,pilot=False):
    fit=Counter()
    names=Counter()
    tests=[]
    excluded=[]
    for item in data:
        seed,r=item["seed"],item["record"]
        n=len(r["training"])
        fit.update(worlds=1,lessons=n,queries=len(r["test"]),changed=r["altered"],
                   movable=r["moved"],eligible=r["eligible"],used=r["adopt"],
                   proxy_labels=len(r["proxy"]),grouped=r["rule"] is not None,
                   sham_grouped=r["sham_rule"] is not None)
        names["mean" if r["rule"] is None else FIELDS[r["rule"]]]+=1
        if not r["test"]:
            excluded.append(seed)
            continue
        tests.append(dict(seed=seed,**metrics(r["test"])))
    ids=[x["seed"] for x in tests]
    draw=resamples(len(ids),DRAW,512 if pilot else REPS)
    families = {}
    for goal,labels in (("loss",LOSS),("match",MATCH)):
        families[goal]={k:inference(ids,[x[goal][k] for x in tests],None,draw,12)
                        for k in labels}
    summary = {name:{key:fmean(x[name][key] for x in tests) for key in tests[0][name]}
               for name in ("truth","fidelity","center")}
    keep=all(families["loss"][k]["improved"] for k in ("T-N","S-N","S-half"))
    structure=all(families["match"][k]["improved"] for k in ("S-M","S-R","centered"))
    return dict(worlds=fit["worlds"],counts=fit,rules=names,excluded=excluded,
                structure=structure,above_half=keep,**summary,**families,world_scores=tests)


def run(write=False):
    seal=check()
    jobs=b.specs()
    source=HERE/(b.NAME+".jsonl.gz")
    previous=json.loads((HERE/"bridge226.json").read_bytes())
    require(previous["archive"]==digest(source) and previous["lock"]==b.check()
            and previous["worlds"]==b.WORLDS,"missing physical checks")
    raw=HERE/(NAME+".jsonl.gz")
    def study():
        return outputs(jobs, readback(b.NAME,b.check(),jobs))
    if write and not raw.exists():
        save_rows(raw,study())
    else:
        for x,y in zip(study(),load_rows(raw),strict=True):
            require(jsonline(x)==jsonline(y),"changed shadow forecast",x["seed"])
    info=analyze(load_rows(raw))
    info.update(lock=seal,archive=digest(raw),parent=digest(source))
    finalize(NAME+".json",info,write)


if __name__=="__main__":
    cli=ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--freeze",action="store_true")
    cli.add_argument("--write",action="store_true")
    cmd=cli.parse_args()
    if cmd.freeze:
        print(check(True))
    elif cmd.dev:
        from check_bridge226 import dev
        result=analyze(outputs(b.specs(True),dev()),True)
        print(result["counts"],result["truth"])
    else:
        run(cmd.write)
