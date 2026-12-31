"""Rebuild receipts, masks, rolling costs and randomized credit without calling the agent.

Policy replay is separately selectable. Caches are optional and scoped to exact row
and verifier content. The released verification runs from the archive with no cache.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from math import isclose
from pathlib import Path
from random import Random
from unittest.mock import patch
import json

import bench223 as b
from calibrate221 import calendar
from check218 import require,physical
from data219 import HERE,digest,jsonline,save_json
import physical221 as replay

CHECK=HERE/"replay223.json"
H=12


def close(x,y):
    return type(y) in (int,float) and isclose(x,y,rel_tol=0.,abs_tol=2.e-11)


def burden(d):
    top=max(d)
    return sum(d)/20+.35*top+.30*int(top>=.75)+.10*int(top>=1.)


def accounting(arm,row,stream,cut,gaps):
    """gaps[0] is before the first action. Reproduce the previsible draws independently."""
    n=len(gaps)-1
    record=row["windows"]
    require(isinstance(record,list),"missing assignment log")
    s=row["summary"]
    rand=Random("IDDCD223/rights/"+str(stream))
    last=cut+1
    pairs=count=pair_count=allows=slots=zero=pending=0
    for start,ids,families,diffs,ps,bits,settlement in record:
        width=len(ids)
        require(type(start) is int and last<=start<=n and width in (1,2)
                and len(set(ids))==len(ps)==len(bits)==len(families)==len(diffs)==width,
                "invalid, early or overlapping assignment")
        require(all(type(j) is int and j>0 for j in ids) and
                all(type(j) is int and 0<j<2**20 for j in diffs),"bad proposal")
        before=gaps[start-1]
        require(arm=="unshielded223" or max(before)<.75,"opened under protection")
        weights=[]
        for p,z,g in zip(ps,bits,families,strict=True):
            require(type(p) is float and .15<=p<=.8 and type(z) is bool and
                    (arm!="flat223" or p==.30) and z==(rand.random()<p),"invalid randomization")
            require(len(g)==4 and g[0]=="role" and g[2] in (0,1) and
                    g[3] is (max(before)>=.55),"invalid group")
            weights.append((int(z)-p)/(p*(1-p)))
        pairs+=width==2
        slots+=width
        allows+=sum(bits)
        zero+=not any(bits)
        last=start+H
        if last>n+1:
            require(settlement is None,"settled beyond horizon")
            pending=n-start+1
            continue
        require(settlement is not None,"missing settlement")
        mean,credit,joint=settlement
        score=sum(burden(v) for v in gaps[start:last])/H
        delta=burden(before)-score
        require(close(score,mean) and len(credit)==width and all(close(w*delta,x)
                for w,x in zip(weights,credit,strict=True)),"wrong burden or credit")
        require((joint is None if width==1 else close(weights[0]*weights[1]*delta,joint)),
                "invalid interaction")
        count+=1
        pair_count+=width==2
    expected=dict(starts=len(record),complete=count,waiting=pending,pairs=pairs,
                  paired_complete=pair_count,slot_trials=slots,slot_allow=allows,
                  no_decision=zero,rejected=slots-allows,canceled=0)
    require(all(s[k]==x for k,x in expected.items()),"assignment summary changed")
    require(0<=s["cells"]<=row["peak_cells"]<=32 and s["units"]==row["network"]["present"]
            and s["added"]-s["removals"]==s["units"]<=20 and
            s["decision_nodes"]<=s["eligible_proposals"]<=s["active"]<=s["kept"]<=20*n and
            s["proposal_checks"]==s["proposal_wins"]+s["proposal_losses"] and
            0<=s["guarded_steps"]<=s["gated_steps"]<=n-cut,
            "rights accounting changed")
    require(len(bytes.fromhex(row["rights"]))==32,"invalid trace")
    if arm in ("open223","native223","blank"):
        require(not record,"unexpected trial")
    if arm=="nogrowth223":
        require(s["growth_off"] and not s["external_births"],"unexpected growth")
    require(len(row["selected"]["rules"])<=len(row["all"]["rules"])<=10 and
            all(rule in row["all"]["rules"] for rule in row["selected"]["rules"]),
            "non-subset export")
    return Counter(windows=len(record),completed=count,interactions=pair_count,
                   draws=slots,allowed=allows,unfinished=int(pending>0))


def physical_view(row,count):
    # In the frozen 223 subject schema windows holds rights assignments. Old arms
    # retain the scalar number of exogenous shock windows. Preserve both meanings
    # without modifying the stored row. T/U/N remain independently reconstructed.
    if "summary" in row:
        return dict(row,windows=count)
    require(type(row["windows"]) is int and row["windows"]==count,"shock count")
    return row


def single(arm,saved,start,ticks,op,cut,stream):
    n=len(ticks)
    newer=arm in b.MODES+b.MOVE
    require(("summary" in saved)==newer and ("masks" in saved)==(arm!=b.TUTOR),"wrong arm schema")
    require(sum(saved["routes"].get(k,0) for k in ("normal","direct","familiar"))==n,"route loss")
    flags=replay.decode(saved["masks"],n) if "masks" in saved else None
    history=[start[1]]
    previous={}
    masked=[0,0]
    end=[cut-1]*6
    tail=hits=paid=longest=individual=cap=high=0
    total=fee=0.
    def observe(state,tick,i,action,tokens):
        nonlocal tail,hits,paid,longest,individual,cap,high,total,fee
        if flags:
            bits=int.from_bytes(flags[3*i:3*i+3],"little")
            require(bits<2**20 and (not bits or i>=cut),"bad mask")
            while bits:
                s=(bits & -bits).bit_length()-1
                require(s in previous and previous[s][1]+1<i,"invented service")
                masked[int(previous[s][0]!=tick[2][s])]+=1
                bits &= bits-1
        out=physical(state,tick,i,action,tokens)
        new,d,h,hit,_,price,_,_=out
        history.append(new[1])
        if hit:
            previous[state[0]]=(tick[2][state[0]],i)
        if i>=cut:
            for j,value in enumerate(new[1]):
                if value<.75:
                    end[j]=i
                individual=max(individual,i-end[j])
            if not h:
                end[5]=i
            longest=max(longest,i-end[5])
            tail+=int(h and i>=(n+cut)//2)
            total+=d
            high+=h
            hits+=hit
            cap+=int(max(new[1])>=1.)
            paid+=action==6
            fee+=price
        return out
    with patch.object(replay,"physical",observe):
        replay.replay(arm,physical_view(saved,len(op)),start,ticks,op)
    size=n-cut
    outcome=dict(n=size,D=total/size,S=high/size,C=cap/size,Y=individual,L=longest,
                 fees=fee,paid=paid,hits=hits,late=tail/(size//2))
    require(set(outcome)==set(saved["post"]) and all(replay.same(x,saved["post"][f])
            for f,x in outcome.items()),"post-withdrawal metrics differ",arm)
    if flags:
        r=saved["network"]
        require([saved["masked_valid"],saved["masked_stale"]]==masked and
                r["masked"]==sum(masked) and not r["raw_labels"] and not r["teacher_live"] and
                r["peak"]<=20 and not saved["cut"]["votes"] and not saved["cut"]["raw_labels"]
                and not saved["cut"]["teacher_live"],"teaching or mask ledger")
        for field in ("teacher_receipts","teacher_calls","teacher_labels","teacher_positive"):
            require(r[field]==saved["cut"][field],"late teaching")
        if arm in (b.NATIVE,"native223")+b.MOVE:
            require(not r["teacher_labels"] and not r["teacher_receipts"],"unexpected teacher")
    result=Counter(physical_steps=n,masks=sum(masked),trajectories=1,shock_windows=len(op))
    if newer:
        result.update(accounting(arm,saved,stream,cut,history))
    return result


def row_check(spec,r,policy):
    group,k,c,stream,n,arms=spec
    b.compare(spec,r["arms"],r["packets"])
    start,ticks,op,clock=calendar(k,c,n)
    require(clock==r["calendar"] and len(ticks)==n,"calendar changed",spec)
    require((r["arms"][b.OLD]["windows"] if b.OLD in arms else 0)==len(op),"wrong shock count")
    result=Counter(rows=1,policy_rows=int(policy),policy_steps=len(arms)*n*int(policy))
    for arm in arms:
        saved=r["arms"][arm]
        result.update(single(arm,saved,start,ticks,op,0 if group=="transfer" else b.WARM,stream))
        if group=="transfer":
            require(saved["cut"]["imported"]==len(r["packets"][arm]["rules"])
                    and not saved["cut"]["live"],"inherited rights")
    if policy:
        rebuilt=b.simulate(spec,r["packets"])
        require(jsonline(dict(rebuilt,lock=r["lock"]))==jsonline(r),
                "controller replay mismatch",group,k,c)
    return dict(result)


def task(args):
    spec,r,policy,cache,source=args
    if cache is None:
        return row_check(spec,r,policy)
    ident=sha256((source+str(policy)+jsonline(r)).encode()).hexdigest()
    path=cache/(ident+".json")
    if path.exists():
        return json.loads(path.read_bytes())
    outcome=row_check(spec,r,policy)
    save_json(path,outcome)
    return outcome


def run(path,workers,mode,*,folder=None,cache=None):
    key=b.lock()
    source=digest(HERE/"check223.py")
    def tasks():
        rows=b.valid(path) if folder is None else (
            (sp,b.read(folder,sp,key)) for sp in b.specs() if b.name(folder,sp).is_file())
        for spec,r in rows:
            full=mode=="all" or mode=="sample" and spec[1]==b.STUDY[spec[0]][0]
            yield spec,r,full,cache,source
    counts=Counter()
    with ProcessPoolExecutor(workers) as pool:
        for i,record in enumerate(pool.map(task,tasks()),1):
            counts.update(record)
            if i%32==0:
                print("checked",i,flush=True)
    return dict(lock=key,archive=digest(path) if folder is None else None,
                checker=source,mode=mode,**counts)


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--policy",choices=("none","sample","all"),default="sample")
    p.add_argument("--data",type=Path,default=b.DATA)
    p.add_argument("--save",type=Path)
    p.add_argument("--partial",type=Path)
    p.add_argument("--cache",type=Path)
    opt=p.parse_args()
    result=run(opt.data,opt.workers,opt.policy,folder=opt.partial,cache=opt.cache)
    if opt.save:
        require(not opt.partial,"cannot publish a partial run")
        save_json(opt.save,result)
    elif opt.policy=="sample" and CHECK.exists() and opt.partial is None:
        require(result==json.loads(CHECK.read_bytes()),"different verification")
    print(jsonline(result))
