"""Reconstruct the physical and risk ledgers without loading a controller or simulator.

Only integers, delivered actions, public seed and independent calendar laws are used.
No training, controller-side estimates or cached rollouts are consulted.
"""
from argparse import ArgumentParser
from base64 import b64decode
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import exp,fsum,isclose
from pathlib import Path
from random import Random
import zlib

from check218 import calendar,physical,same,require,SCENES
from census219 import lanes,peak
from data219 import HERE,digest,load_rows,save_json

BASE=("adaptive220","adaptive219","adaptive218","mute12","rival219","rival220","shadow",
      "repair220","rescue220","bothonly220","oldboth220","oldreturn220","oldmap220",
      "unprotected220","static220","noage220","nolearn220","passive220","noforecast220","noguide220")
EXT=("adaptive220","adaptive219","repair220","unprotected220")
STAGES=("main","longrun","extended")

def expected(group):
    idx=STAGES.index(group)
    count,first,n=((128,2201000,1024),(128,2203000,10000),(16,2204000,100000))[idx]
    rng=Random(2209511+idx)
    return [(k,s,rng.getrandbits(64),n) for k in range(first,first+count) for s in SCENES]


def broad(last,t):
    # A recent service limits the claim of a common interruption.
    history={s:(k,y) for k,s,y in last if t-k<18}
    recent=max([k for k,bad in history.values() if not bad],default=-1)
    logodds=0.
    for k,bad in history.values():
        if k==t or (bad and k<recent):
            continue
        logodds+=(1.47 if bad else -.55)*2.**(-(t-k)/11.)
    return 1./(1.+exp(-min(2.75,max(-2.75,logodds))))>=.72


class Evidence:
    def __init__(self,m,q,n):
        self.mode=m
        self.recheck=m not in ("oldmap220","oldboth220","rescue220","replay220")
        self.data=q["progress220"]
        decoder=zlib.decompressobj()
        self.mark=decoder.decompress(b64decode(q["marks"],validate=True),n+1)
        require(decoder.eof and not decoder.unused_data and len(self.mark)==n,"intent stream")
        self.edges={}
        self.roles={}
        self.down={}
        self.tail=deque(maxlen=18)
        self.last=-1
        self.mass={}
        self.first=None
        self.alias=self.disproved=self.screen=self.changed=0
        self.ok=self.wrong=self.unknown=self.failed=0
        self.err=self.err0=0.

    def step(self,i,s,a,after,trial,hit,closed,role):
        z=self.mark[i]
        prior=z&3
        self.screen+=int(bool(z&4))
        self.changed+=int(bool(z&8))
        if z>=16 or z&8 and not z&4 or prior and (a not in (1,2,3) or prior==a):
            raise AssertionError(("impossible logged intention",i))
        t=i+1
        if a in (1,2,3):
            src=prior or a
            dest=self.edges.get((s,src))
            if self.recheck and dest:
                expected=src
                seen=dest[1]
                for alt in (1,2,3):
                    item=self.edges.get((s,alt))
                    if item and item[0]==dest[0] and item[1]<seen:
                        expected,seen=alt,item[1]
                require(a==expected,"incorrect duplicate-edge priority",i)
            if prior:
                require(self.recheck and dest and self.edges[(s,a)][0]==dest[0],
                        "unwitnessed recheck",i)
                self.alias+=1
                self.disproved+=int(dest[0]!=after)
            self.edges[s,a]=(after,t)
        elif a in (4,5):
            if not trial and s in self.down:
                at,k,common,_=self.down[s]
                dt=t-at
                key=(k>=2,common,int(dt>12)+int(dt>36))
                mass,success=self.mass.get(key,(0.,0.))
                release=common and self.last>at
                duration=7 if release else 16 if common else 38
                p0=1.-(.3 if release else 1.)*(.63 if k==1 else .9*min(1.,.42+.28*k))*2.**((1-dt)/duration)
                rate=(success+5.*p0)/(mass+5.)
                p=min(1.,max(.08,p0+(rate-p0)*2.**(-max(dt-37,0)/40.)))
                self.first=(key,p,p0)
            if not closed:
                return
            self.tail.append((t,s,not hit))
            old=self.down.pop(s,None)
            if old is not None:
                require(self.first is not None,"no pre-retry prediction")
                key,p,p0=self.first
                mass,success=self.mass.get(key,(0.,0.))
                self.mass[key]=(.96*mass+1.,.96*success+hit)
                self.err+=(hit-p)**2
                self.err0+=(hit-p0)**2
                self.failed+=not hit
                self.ok+=hit and old[-1]==role
                self.wrong+=hit and old[-1] is not None and old[-1]!=role
                self.unknown+=hit and old[-1] is None
            self.first=None
            if hit:
                self.roles[s]=role
                self.last=t
            else:
                count=1 if old is None or t-old[0]>56 else min(4,old[1]+1)
                self.down[s]=(t,count,broad(self.tail,t),self.roles.get(s))

    def finish(self,streak):
        q=self.data
        require(tuple(q["streaks"])==tuple(streak),"streak end")
        items=dict(aliases=self.alias,disproved=self.disproved,screened=self.screen,changed=self.changed,
                   same=self.ok,new_role=self.wrong,new_use=self.unknown,failed_again=self.failed,
                   reopened=self.ok+self.wrong+self.unknown,returns=self.failed+self.ok+self.wrong+self.unknown,
                   active=len(self.down),learned=len(self.mass),movements=len(self.edges))
        for k,v in items.items():
            require(q[k]==v,"counter",k,v,q[k])
        for k,v in (("brier_sum",self.err),("prior_sum",self.err0)):
            require(isclose(q[k],v,abs_tol=1.e-11,rel_tol=1.e-13),"prediction sum",k,v,q[k])


def rebuild(context,m,q,blob):
    state,ticks=context
    n=len(ticks)
    cmds,lo,info,stations=lanes(blob,n)
    sig=bytes((x>>4)&7 for x in info)
    require(max(sig)<=4 and sha256(cmds).hexdigest()==q["actions"] and
            sha256(sig).hexdigest()==q["signals"],m,"action or authorization digest")
    reads=bytes((x>>1)&7 for x in info)
    checks=bytes(x==4 for x in sig)
    fees=bytes(x==6 for x in cmds)
    peaks=[peak(x) for x in (fees,reads,checks)]
    require(peaks==q["peak_budget"] and peaks[0]<=2 and peaks[2]<=4 and
            (m=="shadow" or peaks[1]<=10),m,"rolling peaks")
    require(sum(reads)==q["reads"] and sum(checks)==q["cross"] and sum(fees)==q["paid"],
            m,"resource ledger")
    if m not in ("mute12","rival219","rival220","shadow"):
        require(bytes(x==3 for x in sig)==reads and
                sig.count(4)+sig.count(2)==q["progress"]["offered"]["cross"] and
                sig.count(3)+sig.count(1)==q["progress"]["offered"]["recall"],"rolling intentions")
    else:
        require(max(sig)==0,"unexpected assignment")
    evidence=Evidence(m,q,n) if m.endswith("220") and m!="rival220" else None
    total=charge=high=hits=longest=run=miss=tokens=moves=0
    helpful=excess=overflow=demand=0.
    debt=[0.]*5
    by_need=[0.]*5
    severe=[0]*5
    streak=[0]*5
    upper=[0]*5
    capped=worst=severity=subloss=subhigh=subcap=subrun=subpeak=subsingle=0
    last=-6
    for i,(action,tick) in enumerate(zip(cmds,ticks,strict=True)):
        b=info[i]
        nt=lo[i]+((b>>7)<<8)
        tokens+=nt
        s=state[0]
        ready=state[2][s]<=i
        trial=state[3]<0
        if sig[i] in (2,4):
            require(i>0 and stations[i-1]&96==64 and (stations[i-1]&31)==s and
                    (sig[i]!=4 or action in (1,2,3)) and i-last>=6,"misplaced check")
            last=i
        before=state[1]
        state,gap,h,hit,closed,fee,y,cost=physical(state,tick,i,action,nt)
        if evidence:
            evidence.step(i,s,action,state[0],trial,hit,closed,tick[2][s] if hit else None)
        if stations[i]!=s+32*hit+64*trial+128*ready or h!=(b&1):
            raise AssertionError((m,i,"incorrect status"))
        for j,d in enumerate(state[1]):
            inc=tick[4][j]+cost[j]
            usable=min(before[j]+inc,y[j])
            demand+=inc
            helpful+=usable
            by_need[j]+=usable
            excess+=y[j]-usable
            overflow+=max(0.,before[j]+inc-y[j]-1.)
            debt[j]+=d
            severe[j]+=int(d>=.75)
            streak[j]=streak[j]+1 if d>=.75 else 0
            if streak[j]>upper[j]:
                upper[j]=streak[j]
        mx=max(state[1])
        worst+=mx
        severity+=max(0.,mx-.75)
        capped+=mx==1.
        charge+=fee
        total+=gap
        high+=h
        run=run+1 if h else 0
        longest=max(longest,run)
        hits+=hit
        miss+=closed-hit
        moves+=action in (1,2,3)
        if n>=10000:
            subloss+=gap
            subhigh+=h
        if n==10000 and (i+1)%1000==0:
            p=q["periods"][i//1000]
            require(p["end"]==i+1 and p["high"]==subhigh and
                    p["reads"]==sum(reads[i-999:i+1]) and
                    p["cross"]==sum(checks[i-999:i+1]),"period counts")
            same(p["loss"],subloss)
            subloss=subhigh=0
        if n==100000:
            subcap+=mx==1.
            subrun=subrun+1 if h else 0
            subpeak=max(subpeak,subrun)
            subsingle=max(subsingle,min(i%10000+1,max(streak)))
            if (i+1)%10000==0:
                p=q["blocks"][i//10000]
                same(p["gap"],subloss/10000)
                require((p["end"],p["severe"],p["cap"],p["longest"],p["single"])==
                        (i+1,subhigh/10000,subcap/10000,subpeak,subsingle),"extended periods")
                subcap=subrun=subpeak=subsingle=subloss=subhigh=0
    if evidence:
        evidence.finish(streak)
    for field,count in (("gap",total),("service",hits),("cap",capped),("severe",high),
                        ("worst",worst),("excess",severity)):
        same(count/n,q[field])
    same(charge,q["fees"])
    for x,z in zip(debt,q["need"],strict=True):
        same(x/n,z)
    require((high,longest,max(upper),miss,tokens,moves,capped)==
            (q["high"],q["longest"],q["single"],q["double_miss"],q["tokens"],q["moves"],q["capped"]),
            m,"physical totals")
    require(q["severe_by_need"]==severe and q["by_need"]==upper and
            abs((sum(state[1])-sum(context[0][1]))-(demand-helpful-overflow))<1.e-9*n,
            "need flow mismatch")
    return dict(steps=n,high=high,longest=longest,single=max(upper),capped=capped,severe_by_need=severe,
                delivered=helpful+excess,used=helpful,spill=overflow,demand=demand,
                discarded=excess,used_by_need=by_need,hits=hits,tokens=tokens,fees=charge)


def reconstruct(task):
    row,job,roster=task
    k,s,stream,n=job
    require((row["seed"],row["scene"],row["stream"])==(k,s,stream),"incomplete blocks")
    require(set(row["arms"])==set(row["ledger"])==set(roster),"roster")
    context=calendar(k,s,n)
    return {arm:rebuild(context,arm,row["arms"][arm],row["ledger"][arm]) for arm in roster}


def collect(src,group,workers):
    roster=EXT if group=="extended" else BASE
    plan=expected(group)
    path=src/(group+"220.jsonl.gz")
    tasks=((row,item,roster) for row,item in zip(load_rows(path),plan,strict=True))
    results=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,r in enumerate(pool.map(reconstruct,tasks),1):
            results.append(r)
            if i%40==0:
                print(group,i,len(plan),flush=True)
    steps=len(plan)*plan[0][-1]
    table={}
    for m in roster:
        trials=[r[m] for r in results]
        table[m]=dict(steps=steps,
            sums={k:sum(x[k] for x in trials) for k in ("high","longest","single","hits","tokens","capped")},
            worst={k:max(x[k] for x in trials) for k in ("longest","single")},
            severe_by_need=[sum(x["severe_by_need"][j] for x in trials) for j in range(5)],
            per_tick={k:fsum(x[k] for x in trials)/steps for k in
                      ("used","demand","spill","discarded","fees","delivered")},
            used_by_need=[fsum(x["used_by_need"][j] for x in trials)/steps for j in range(5)])
    return dict(archive=digest(path),trajectories=len(plan)*len(roster),
                steps=steps*len(roster),table=table)

if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--jobs",type=int,default=3)
    p.add_argument("--data",type=Path,default=HERE)
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--group",choices=STAGES)
    p.add_argument("--check",action="store_true")
    opts=p.parse_args()
    for group in ((opts.group,) if opts.group else STAGES):
        result=collect(opts.data,group,opts.jobs)
        target=opts.out/("physical_"+group+"220.json")
        if opts.check:
            require(json.loads(target.read_bytes())==result,"physical census")
        else:
            save_json(target,result)
        print(group,"physically replayed",result["steps"],flush=True)
