"""Independent physical and rule checks on the ordered substitution experiment."""
from argparse import ArgumentParser
from collections import Counter
import json

from analysis225 import finalize
from calibrate221 import calendar
from check225 import measured, replay
from check_duration226 import Reconstruction
from data219 import HERE, digest, jsonline
from factor_verify225 import Reader, mask
from horizon224 import unpack
from lab225 import readback, require
import bench226 as b
import bridge226 as v
import proof226 as pr


def summary(test):
    return dict(correct=test.correct,checked=test.checked,confidence=test.confidence,
                grants=test.grants,revoked=test.revoked,live=test.live)


def track(arm,origin,row,initial,ticks,marks):
    """Rebuild the masks from receipt cohorts, including the unvoted clock."""
    whole = arm in "NF"
    plans = list(b.plans(row,marks[v.CUT:])) if whole else []
    reader = Reader(initial)
    hist,orders = [],[]
    for j,(act,day) in enumerate(zip(marks,ticks,strict=True)):
        if j>=v.CUT:
            orders.append((reader.high(),mask(reader.scope())))
        s = reader.state[0]
        if act[1]&32:
            hist.append((j+1,s,reader.versions.book.get(s,(None,))[0],day[2][s]))
        reader.advance(act,day)
    hits = {e.t:e for e in pr._hits(hist,v.N)}
    visits = {e[0]:e for e in hist}
    audit = Counter()
    if whole:
        mode = "noopen226" if arm=="N" else b.FULL
        pr.verify(hist,plans,steps=v.N,final=row["new"],teacher=row["teacher"],mode=mode)
        record = Reconstruction()
        for i in range(1,v.N+1):
            if i>v.CUT:
                p = plans[i-v.CUT-1]
                require((p["high"],p["lens"])==orders[i-v.CUT-1],"wrong local inference")
                if arm=="F":
                    record.permissions(i-1,p)
                else:
                    require(not p["released"],"embargo violated")
                audit["granted"] += int(bool(p["rights"]&8))
                audit["acted"] += bool(p["released"])
            if arm=="F":
                record.at(i,visits.get(i))
        if arm=="F":
            require(all(record.counts[k]==v for k,v in row["new"]["duration"]["tally"].items()),
                    "duration evidence")
        return audit
    if arm in "XG":
        clock,_,test,entry,_,network = pr._training(hits,v.CUT,b.FULL,None)
        pr._compare(origin,dict(**entry,**summary(test)),"extraction")
        pr._compare(row["teacher"],network,"labels")
    else:
        clock = pr._Clock((2,0,24,6)) if arm=="T" else None
        for t,event in hits.items():
            if t<=v.CUT and clock:
                clock.update(event)
    for j,(high,lens) in enumerate(orders,v.CUT):
        hidden = clock.mask(j)&~lens if clock else 0
        if arm=="G":
            granted = bool(clock and test.live and (not high or test.confidence>=.50))
            audit["granted"] += granted
            audit["veto_nonempty"] += bool(hidden and not granted)
            if not granted:
                hidden = 0
        require(hidden==marks[j][2],"mask mismatch",arm,j,hidden,marks[j][2])
        audit["acted"] += bool(hidden)
        if j+1 in hits and clock:
            if arm=="T":
                clock.update(hits[j+1])
            else:
                test.observe(clock,hits[j+1],True)
    if arm in "XG":
        pr._compare(row["transfer"],dict(**entry,**summary(test)),"student")
    return audit


def contrast(paths,burden,a,b):
    left,right = paths[a],paths[b]
    i = next((j for j,(x,y) in enumerate(zip(left,right,strict=True),1) if x[2]!=y[2]),None)
    d = next((j for j,(x,y) in enumerate(zip(left,right,strict=True),1) if x[0]%8!=y[0]%8),None)
    require(d is None or (i is not None and i<=d),"action changed before mask",a,b)
    require(d or burden[a]==burden[b],"outcome without changed action",a,b)
    return dict(first_mask=i,first_action=d,difference=burden[a]-burden[b],same=left==right)


def inspect(spec,row):
    seed,case,_ = spec
    start,ticks,*_ = calendar(seed,case,v.N)
    head = unpack(row["prefix"],v.CUT)
    state,_,_ = replay(head,start,ticks)
    require(set(row["arms"])==set(v.ARMS),"arms")
    paths,burden,account = {},{},{}
    for arm in v.ARMS:
        r = row["arms"][arm]
        path = unpack(r["actions"],v.POST)
        paths[arm] = path
        gaps = measured(r,path,head,v.CUT,ticks,state)
        burden[arm] = sum(max(q)>=.75 for q in gaps)
        account[arm] = track(arm,row["origin"],r,start,ticks,head+path)
    exact = tuple(row["origin"]["expr"] or ())==(2,0,24,6)
    if exact:
        require(paths["T"]==paths["X"],"changed exact transfer",seed)
    if not row["origin"]["expr"]:
        require(paths["P"]==paths["X"]==paths["G"],"no rule",seed)
    pairs = {k:contrast(paths,burden,k[0],k[2]) for k in v.CONTRASTS if k!="X-half"}
    require(sum(pairs[k]["difference"] for k in ("X-T","G-X","N-G","F-N"))==
            pairs["F-T"]["difference"],"replacement identity")
    return dict(seed=seed,case=case,counts=burden,paths=pairs,events=account,
                exact=exact,admitted=row["origin"]["expr"] is not None,
                tied=row["origin"]["ties"]>1)


def sample(jobs,data):
    n=0
    for job,row in zip(jobs,data,strict=True):
        if n<len(b.CASES):
            require(jsonline(v.simulate(job,False))==jsonline(row),"cold mismatch",job)
            n+=1
    return dict(lock=v.check(),archive=digest(HERE/(v.NAME+".jsonl.gz")),worlds=n,
                physical=n*v.COLD)


def dev():
    for spec in v.specs(True):
        stored,row = json.loads((HERE/".runtime"/f"bridge{spec[0]}.json").read_bytes())
        require(tuple(stored)==spec,"wrong pilot")
        yield row


if __name__=="__main__":
    cli = ArgumentParser()
    cli.add_argument("--dev",action="store_true")
    cli.add_argument("--write",action="store_true")
    a=cli.parse_args()
    if a.dev:
        for spec,row in zip(v.specs(True),dev(),strict=True):
            print(spec[0],inspect(spec,row)["counts"],flush=True)
    else:
        jobs = v.specs()
        finalize("sample_bridge226.json",sample(jobs,readback(v.NAME,v.check(),jobs)),a.write)
