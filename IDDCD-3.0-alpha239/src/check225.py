"""Independent outcome replay plus predeclared diagnostics for Alpha 225.

Scoring below uses the second calendar construction and integer-site physics.
No class under test is called when measuring burden or reentry. Only the
optional --sample switch runs the controllers from scratch to test warm starts.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import Counter,defaultdict,deque
from itertools import groupby
from math import fsum, isfinite
from struct import Struct
from data219 import HERE,digest
from calibrate221 import calendar
from duration223 import calendar as long_calendar
from check218 import require,physical
from horizon224_check import close
from factor_verify225 import Reader,decode,mask
from analysis225 import finalize,frac
from lab225 import readback
import bench225 as b

DETAIL=Struct("<III")
LABELS=("normal","familiar","direct")


def replay(path,root,ticks,cut=0,prior=None):
    """An independent rolling-budget queue, different from the policy's."""
    require((cut==0 and not prior) or (cut>=31 and len(prior)==31),"terminal ledger")
    budgets=[deque() for _ in range(3)]
    check=-100
    state=root
    gaps=[]
    fees=checks=reads=paid=0
    for t,(raw,flags,hid) in enumerate((prior or [])+path,cut-len(prior or [])):
        cmd,spend=raw&7,(raw>>3)&511
        read,pay=(raw>>12)&7,raw>>15
        code=flags&7
        require(flags<64 and code<=4 and (not flags&8 or code in (2,4)) and
                read==(code==3) and pay==(code==4) and (not pay or cmd in (1,2,3))
                and hid<1<<20,"malformed charge",t)
        if code in (2,4):
            require(t-check>=6,"cross-site gap",t)
            check=t
        for q,use,limit in zip(budgets,(cmd==6,read,pay),(2,10,4)):
            if use:
                while q and q[0]<=t-32:
                    q.popleft()
                q.append(t)
                require(len(q)<=limit,"rolling budget breached",t)
        if t<cut:
            continue
        state,_,high,hit,*_=physical(state,ticks[t],t,cmd,spend)
        require((flags>>4)==high+2*hit,"receipt/replay mismatch",t)
        gaps.append(state[1])
        fees+=spend
        checks+=(cmd==6)
        reads+=read
        paid+=pay
    n=len(path)
    return state,gaps,dict(fee=fees/n,checks=checks/n,reads=reads/n,paid=paid/n)


def score(gaps):
    m=list(map(max,gaps))
    n=len(m)
    def longest(series):
        return max((sum(1 for _ in g) for flag,g in groupby(series,lambda x:x>=.75)
                    if flag),default=0)
    return dict(S=sum(v>=.75 for v in m)/n,C=m.count(1.)/n,
                D=fsum(map(sum,gaps))/(5*n),L=longest(m),Y=max(map(longest,zip(*gaps))))


def episodes(path):
    out=Counter(steps=len(path),onsets=0,censored=0,full48=0,recovered12=0,
                recovered48=0,length48=0,severe=0)
    start=0
    for high,group in groupby(path,lambda row:bool(row[1]&16)):
        length=sum(1 for _ in group)
        if high:
            out["onsets"]+=1
            out["severe"]+=length
            out["censored"]+=int(start+length==len(path))
            # 48 *later* steps have to be observable including a possible exit.
            if start+48<len(path):
                out["full48"]+=1
                out["recovered12"]+=int(length<=12)
                out["recovered48"]+=int(length<=48)
                out["length48"]+=min(48,length)
        start+=length
    return out


def compare(read,truth):
    require(set(read)==set(truth) and all(close(read[k],truth[k]) for k in truth),
            "outcome mismatch",read,truth)


def measured(row,path,previous,at,ticks,root):
    _,gaps,charges=replay(path,root,ticks,at,previous[-31:])
    compare(row["metrics"],dict(score(gaps),**charges))
    if len(ticks)==11200:
        require(len(row["segments"])==5,"segment count")
        for j,seg in enumerate(row["segments"]):
            compare(seg,score(gaps[max(0,j*2240-at):(j+1)*2240-at]))
    return gaps


def check_windows(steps,detail,cut):
    """Check forecast origin, 192 future receipts, eligibility counts and losses.

    Individual posterior probabilities are not in this compact ledger.
    In forecast_stats225 the richer intervention archive verifies them directly.
    """
    w=detail["windows"]
    q=detail["info"]
    actual=[bool(v[1]&16) for v in steps]
    sums=[0]
    for x in actual:
        sums.append(sums[-1]+x)
    require(len(w)==q["windows192"] and len(w)+q["pending192"]==q["complete"] and
            q["peak192"]<=15 and q["cells192"]<=22,"long ledger count")
    earliest=cut
    error=[0.]*3
    samples=classes=0
    for start,ids,y,credit,pre,match,base in w:
        at=start-1
        require(at>=earliest and at+192<=len(steps) and
                len(ids)==len(set(ids))==len(credit)==len(pre) in (1,2) and
                match and list(match)==sorted(set(match)) and min(match)>=0 and
                max(match)<2**len(ids),"bad return origin")
        require(close(y,(sums[at+192]-sums[at])/192) and
                close(base,(sums[at]-sums[at-192]+8)/232),"horizon drift")
        for z,f in zip(credit,pre,strict=True):
            require(isfinite(z) and len(f)==5 and all(isfinite(x) for x in f)
                    and max(abs(f[u]) for u in (0,3,4))<=.12,"unbounded forecast")
            for k,p in enumerate((f[0],0.,f[1])):
                error[k]+=(p-z)**2
        earliest=at+12
        samples+=len(ids)
        classes+=len(match)>1
    require(q["projected"]==samples and q["reduced192"]==classes and
            all(close(a,v) for a,v in zip(error,q["errors192"],strict=True)),"forecast ledger")
    return dict(windows=len(w),slots=samples,collapsed=classes)


def versions(root,ticks,steps,detail=None):
    """Rebuild versions and track only the SAME old fact across successive steps."""
    rd=Reader(root)
    cut=b.CUT
    pre={}
    out=Counter(paths=1,steps=len(steps)-cut,restored=0,wrong=0,urgent=0,urgent_wrong=0,
                unchanged=0,refreshed=0,taken_over=0,end_hidden=0)
    if detail is not None:
        raw=b64decode(detail["screens"],validate=True)
        require(len(raw)==DETAIL.size*(len(steps)-cut),"screen bytes")
        ledger=DETAIL.iter_unpack(raw)
        additions=Counter(guarded=0,held=0,added_hold=0,urgent_held=0,coincide=0)
    for t,(rec,tick) in enumerate(zip(steps,ticks,strict=True)):
        hid=rec[2]
        if t>=cut:
            v=rd.versions
            book=v.book
            lens=rd.scope()
            high=rd.high()
            if detail is not None:
                hold,voted,loc=next(ledger)
                require(loc==mask(lens) and hold==mask(s for s in v.active if s not in lens)
                        and (hold|voted)==hid and not (loc&hid),"version or planning mask",t)
                new=hold&~voted
                additions.update(guarded=int(bool(hold)),held=hold.bit_count(),
                      added_hold=new.bit_count(),urgent_held=int(bool(hold) and high),
                      coincide=int(bool(hold) and bool(voted)))
                if new:
                    for s in v.active:
                        if new>>s&1:
                            out["hidden_wrong" if book[s][0]!=tick[2][s] else "hidden_right"]+=1
            if pre:
                for s,old in pre.items():
                    if old!=book[s]:
                        out["refreshed"]+=1
                    elif hid>>s&1:
                        out["unchanged"]+=1
                    elif s in lens:
                        out["taken_over"]+=1
                    else:
                        wrong=int(old[0]!=tick[2][s])
                        out.update(restored=1,wrong=wrong,urgent=int(high),
                                   urgent_wrong=int(high)*wrong)
            pre={s:book[s] for s in book if hid>>s&1} if hid else {}
        rd.advance(rec,tick)
    out["end_hidden"]=len(pre)
    if detail is not None:
        require(all(detail["info"][k]==z for k,z in additions.items()),"shield counter",additions)
        require(additions["added_hold"]==out["hidden_wrong"]+out["hidden_right"],"hold balance")
        out.update(additions)
        out.update(check_windows(steps,detail,cut))
    return out


def examine(spec,row):
    seed,scene,stream,n,group=spec
    arms=b.STUDY[group][-1]
    require(set(arms)==set(row["arms"]),"missing arms")
    detailed=group=="long" or seed%8==0
    calendar_fn=long_calendar if group=="long" else calendar
    initial,ticks,*_=calendar_fn(seed,scene,n)
    require(len(ticks)==n,"calendar size")
    pre=decode(row["prefix"],b.CUT)
    root,_,_=replay(pre,initial,ticks)
    out={}
    for m,data in row["arms"].items():
        path=decode(data["actions"],n-b.CUT)
        measured(data,path,pre,b.CUT,ticks,root)
        rec=episodes(path)
        require(rec["severe"]==round(data["metrics"]["S"]*len(path)),"episodes")
        if detailed and m in (b.FULL,b.BASE,"nohold225"):
            vf=versions(initial,ticks,pre+path,data if m==b.FULL else None)
        else:
            vf=None
        require(("windows" in data)==(m==b.FULL and detailed),"scope")
        out[m]=(rec,vf)
    expected=len(arms)*(n-b.CUT)+len(b.warmups(arms))*b.CUT
    require(expected==sum(row["routes"].get(k,0) for k in LABELS),"count of six-field checks")
    return out


def summarize(data):
    results={}
    for group,methods in data.items():
        results[group]={}
        for m,(a,v) in methods.items():
            line=dict(episodes=dict(a,per_1000=frac(a["onsets"]*1000,a["steps"]),
                        recovery12=frac(a["recovered12"],a["full48"]),
                        recovery48=frac(a["recovered48"],a["full48"]),
                        duration48=frac(a["length48"],a["full48"])))
            if v:
                line["versions"]=dict(v,error=frac(v["wrong"],v["restored"]),
                        per_1000=frac(1000*v["wrong"],v["steps"]),
                        urgent_error=frac(v["urgent_wrong"],v["urgent"]))
            results[group][m]=line
    return results


def check_archive(sample=False):
    seal=b.check()
    aggregate=defaultdict(lambda:defaultdict(lambda:(Counter(),Counter())))
    routes=Counter()
    replayed=special=physical_steps=arms=0
    samples={}
    for i,(spec,r) in enumerate(zip(b.specs(),readback(b.NAME,seal,b.specs()),strict=True),1):
        seed,scene,s,n,group=spec
        if sample:
            if seed==b.STUDY[group][0]:
                b.from_start(spec,r)
                samples[group+"."+scene]=[seed,len(r["arms"])]
                print(group,scene,seed,"from start OK",flush=True)
            continue
        data=examine(spec,r)
        for m,(episodes_,versions_) in data.items():
            a,v=aggregate[scene if group=="guard" else group][m]
            a.update(episodes_)
            if versions_:
                v.update(versions_)
                special+=n
        arms+=len(data)
        physical_steps+=b.CUT+(n-b.CUT)*len(data)
        replayed+=n*len(data)
        routes.update(r["routes"])
        if i%64==0:
            print("check225",i,flush=True)
    if sample:
        require(len(samples)==8 and sum(q[1] for q in samples.values())==70,"samples")
        return dict(lock=seal,archive=digest(HERE/(b.NAME+".jsonl.gz")),unshared=samples)
    require(replayed==19325440 and arms==7376 and
            sum(routes[k] for k in LABELS)==14197248,"study size")
    return dict(lock=seal,archive=digest(HERE/(b.NAME+".jsonl.gz")),trajectories=arms,
                covered_steps=replayed,replayed_with_common_prefix=physical_steps,
                additional_version_steps=special,routes=dict(routes),groups=summarize(aggregate))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--write",action="store_true")
    p.add_argument("--sample",action="store_true")
    args=p.parse_args()
    dest="sample225.json" if args.sample else "check225.json"
    finalize(dest,check_archive(args.sample),args.write)
