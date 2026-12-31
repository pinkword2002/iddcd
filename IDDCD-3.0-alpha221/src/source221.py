"""A component test with controlled correlation, no action outcomes or hidden policy labels."""
from argparse import ArgumentParser
from random import Random
from statistics import fmean
import json
from data219 import HERE,load_rows,save_rows,save_json,digest,jsonline
from belief221 import Field221,prob
from check218 import require
from bench221 import frozen
from stats220 import paired,resamples

SOURCES={"positive":(.85,.85),"flat":(.5,.5),"negative":(.15,.15),
         "reverse":(.85,.15),"recover":(.15,.85)}
INDEPENDENT="independent221"
CANDIDATE="adaptive221"
FIRST=32170100
N=96
WIDTH=160
START=80
DRAW=32170901
COUNT=100000


def event(fields,x,y,visible):
    """The small history is fixed; q is never an argument to the filter."""
    ans=[]
    for name,tracker in fields.items():
        tracker.misses={6:(90,0),7:(92,1)}
        tracker.contacts={1:[2,None,None],2:[1,None,None]} if visible else {}
        # Known pre-event labels (0,0,1,1,0,1,0,1), followed by site 0 -> 1.
        history={s:(j,.46,31+s*3,1) for s,j in enumerate((0,0,1,1,0,1,0,1))}
        history[0]=(1,.46,99,2)
        tracker.observe(100,0,0,1,history,name)
        history[1]=(x,.47,101,2)
        tracker.observe(102,1,0,x,history,name)
        ep=tracker.occasion
        require(ep.context and ep.first==0 and tracker.eligible(102,name),"no active episode")
        require(ep.near[2][0]==int(visible) and ep.near[1][1]==1,"incorrect provenance")
        pred=prob(ep.forecast(104),ep.members[2])
        if name==CANDIDATE:
            estimated=tracker.dependence()
        ans.append(pred)
        history[2]=(1-y,.44,103,2)
        tracker.observe(104,2,1,1-y,history,name)
        tracker.finish(name)
        tracker.last=0  # new controlled episode clock, no prior time labels reused
    return [*ans,estimated]


def row(seed):
    r=Random(seed)
    shocks=[(int(r.random()<.5),r.random()) for _ in range(WIDTH)]
    bodies={}
    for name,law in SOURCES.items():
        results=[]
        for visible in (True,False):
            fields={k:Field221() for k in (CANDIDATE,INDEPENDENT)}
            data=[]
            for j,(x,v) in enumerate(shocks):
                q=law[j//START]
                y=x if v<q else 1-x
                p,base,rho=event(fields,x,y,visible)
                if not visible:
                    require(p==base,"link correction without a visible connection")
                data.append((x,y,q if x else 1.-q,p,base,rho))
            results.append(data)
        bodies[name]=results
    return dict(seed=seed,conditions=bodies)


def point(records):
    terms=list(records)
    loss=[fmean((x[i]-x[1])**2 for x in terms) for i in (2,3,4)]
    return dict(n=len(terms),given_q=loss[0],candidate=loss[1],independent=loss[2],neutral=.25,
            predicted=fmean(t[3] for t in terms),agreement=fmean(x[0]==x[1] for x in terms),
            estimate=fmean(x[5] for x in terms),
            given_yes=fmean(t[3] for t in terms if t[0]),
            given_no=fmean(t[3] for t in terms if not t[0]))


def aggregate(rows):
    require([r["seed"] for r in rows]==list(range(FIRST,FIRST+N)),"wrong seed series")
    result={}
    draws=resamples(N,DRAW,COUNT)
    for name,law in SOURCES.items():
        visible,hidden=zip(*(r["conditions"][name] for r in rows))
        for a,b in zip(visible,hidden,strict=True):
            require(len(a)==len(b)==WIDTH,"wrong number of stimuli")
            for i,(u,v) in enumerate(zip(a,b,strict=True)):
                q=law[i//START]
                require(v[3]==v[4] and u[:3]==v[:3] and u[2]==(q if u[0] else 1.-q) and
                        all(0<=p<=1 for p in (*u,*v)),"inconsistent source histories")
        halves={}
        for tag,start,end in (("first",0,80),("last",80,160)):
            diff=[fmean((p-y)**2-(b-y)**2 for x,y,c,p,b,rho in r[start:end]) for r in visible]
            halves[tag]=dict(edge=point(e for series in visible for e in series[start:end]),
                no_edge=point(e for series in hidden for e in series[start:end]),
                comparison=paired(diff,draws,10,strict=True))
        result[name]=dict(**halves,blocks=[point(e for r in visible for e in r[i:i+20])
                                             for i in range(0,160,20)])
    return dict(conditions=result,seeds=N,events=N*WIDTH*len(SOURCES),draw=DRAW,reps=COUNT)


def lockinfo():
    return dict(main=frozen(),source=digest(__file__),plan=digest(HERE/"source_plan221.md"))


if __name__=="__main__":
    p=ArgumentParser()
    g=p.add_mutually_exclusive_group()
    g.add_argument("--freeze",action="store_true")
    g.add_argument("--demo",action="store_true")
    g.add_argument("--check",action="store_true")
    p.add_argument("--out",type=type(HERE),default=HERE)
    a=p.parse_args()
    f=HERE/"source_lock221.json"
    if a.demo:
        print(row(32100048)["conditions"]["flat"][0][0])
    elif a.freeze:
        require(not f.exists(),"already locked")
        save_json(f,lockinfo())
    else:
        require(json.loads(f.read_bytes())==lockinfo(),"changed component study")
        raw=a.out/"source221.jsonl.gz"
        result=a.out/"source221.json"
        if not a.check:
            save_rows(raw,(row(k) for k in range(FIRST,FIRST+N)))
        q=aggregate(list(load_rows(raw)))
        q.update(log=digest(raw),lock=digest(f))
        if a.check:
            require(json.loads(result.read_bytes())==q,"changed component test")
        else:
            save_json(result,q)
        for k,v in q["conditions"].items():
            print(k,v["last"]["comparison"])

