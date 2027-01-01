"""Action-only, numeric verifier for the Alpha 221 competition (no study imports).

It knows the public experimental protocol, compact record format and integer
physics from check218. It never invokes the subject, Habitat, world221 or the
calendar generator under test. The frozen study stores only a digest of the
percept-dependent causal path. Checking that path additionally requires a
policy rerun, offered separately by verify221.py.
"""
from argparse import ArgumentParser
from base64 import b64decode
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import permutations
from math import isclose
from pathlib import Path
from random import Random
from struct import Struct
import json
import zlib

from check218 import calendar,physical,road_layout,require,SCENES,SITES,DRIFT
from data219 import HERE,digest,load_rows,save_json

SIG=Struct("<20BIB")
TICK=Struct("<HBB10d")
SHORT=Struct("<HB")

def spells(seed,case,rooms,roles,n):
    turns,lead={3_600:(1,200),10_000:(3,200),100_000:(31,400)}[n]
    clear=frozenset()
    yield lead,roles,clear,-1,-1
    rng=Random(f"transfer220/calendar/{seed}")
    width=Random(f"221/varied/{seed}")
    district=Random(f"221/movable/{seed}")
    for epoch in range(turns):
        key=district.randrange(4294967296) if epoch and case=="renewal" else seed
        point=Random(f"transfer220/district/{key}").randrange(20)
        groups=[[] for _ in DRIFT]
        for q in [0]+[j for i in range(1,10) for j in (i,-i)]+[10]:
            s=rooms[(point+q)%20]
            groups[roles[s]].append(s)
        keys=list(permutations(range(5),2))
        rng.shuffle(keys)
        breaks=[24]*10+[56]*10
        rng.shuffle(breaks)
        for (u,v),rest in zip(keys,breaks,strict=True):
            silent=case=="unmarked"
            yield 24,roles,clear if silent else frozenset(groups[u]+groups[v]),-1 if silent else u,-1
            if case in ("mixed","unmarked","renewal"):
                kind=width.choice(["single","near","split","wide"])
                length=width.choice([0,7,19,33,59,77,96])
            elif case=="pulses":
                kind,length="wide",12
            elif case=="stable":
                kind,length="single",0
            else:
                kind,length=case[:-2],int(case[-2:])
            take={"single":[0],"near":[0,1],"split":[0,3],"wide":[0,1,2,3]}[kind]
            changed=list(roles)
            for i in take:
                changed[groups[u][i]]=v
                changed[groups[v][i]]=u
            times=4 if case=="pulses" else 1
            for j in range(times):
                if length:
                    yield length,tuple(changed),clear,-1,-1 if j else u
                reset=96//times-length
                if reset:
                    yield reset,roles,clear,-1,-1 if length else u
            yield rest,roles,clear,-1,-1
    yield lead,roles,clear,-1,-1


def reconstruct(seed,case,steps):
    if case in SCENES:
        state,clock=calendar(seed,case,steps)
        return state,clock,{},None
    roads=Random(f"map/pristine/{seed}")
    rules=Random(f"rules/pristine/{seed}")
    signals=Random(f"signals/pristine/{seed}")
    rooms=list(SITES)
    roads.shuffle(rooms)
    mapping=road_layout(rooms,roads)
    initial=(rooms[0],tuple(rules.uniform(.11,.4) for _ in DRIFT),(0,)*20,0)
    base=list(range(5))*4
    rules.shuffle(base)
    buttons=tuple(4+rules.randrange(2) for _ in SITES)
    rules.randint(1,3)
    trace,openings=[],{}
    h=sha256()
    rates=DRIFT
    for count,roles,blocked,extra,j in spells(seed,case,rooms,tuple(base),steps):
        h.update(SIG.pack(*roles,sum(2**s for s in blocked),5 if extra<0 else extra)*count)
        if j>=0:
            openings[len(trace)]=j
        drift=None
        for _ in range(count):
            if trace and len(trace)%127==0:
                rates=tuple(v*rules.uniform(.72,1.36) for v in DRIFT)
                drift=None
            if drift is None:
                drift=tuple(v+.02 if i==extra else v for i,v in enumerate(rates))
            x=[signals.random() for _ in range(21)]
            aid=x[0]<.51 and x[13]<.84 and x[14]<.54
            trace.append((mapping,buttons,roles,blocked,drift,x[15]<.18,aid,.40+.17*x[16],x[17]<.044))
    require(len(trace)==steps and len(openings)=={3600:20,10000:60,100000:620}[steps],"invalid calendar")
    return initial,tuple(trace),openings,h.hexdigest()



def same(value,expected):
    if isinstance(expected,(tuple,list)):
        return isinstance(value,(tuple,list)) and len(value)==len(expected) and all(
            same(v,e) for v,e in zip(value,expected))
    if type(expected)==float:
        return type(value) in (float,int) and isclose(value,expected,rel_tol=0.,abs_tol=5.e-12)
    return value==expected


def decode(encoded,steps):
    q=zlib.decompressobj()
    raw=q.decompress(b64decode(encoded,validate=True),3*steps+1)
    require(q.eof and not q.unused_data and not q.unconsumed_tail and len(raw)==3*steps,
            "damaged or padded stream")
    return raw


def replay(arm,row,state,ticks,openings):
    n=len(ticks)
    raw=decode(row["actions"],n)
    # Check rolling limits by distances between uses. A lookup can cost
    # multiple units in the archived shadow reference.
    window=[[0]*32 for _ in range(3)]
    totals=[0,0,0]
    peaks=[0,0,0]
    maxes=[2,224 if arm=="shadow" else 10,4]
    last=-10
    memory=[None]*20
    first=0
    D=excess=fee=0.
    samples=saturated=longest=single=0
    ends=[-1]*6
    high_count=[0]*5
    mass=[0.]*5
    blocks=[[0.,0,0] for _ in range(10)]
    position=sha256()
    tokens_paid=lookups=paid=moves=hits=cross=role=started=0
    wait=rest=urgent=0.
    current=-1
    stop=-1
    pending=False
    for i,((mark,bits),tick) in enumerate(zip(SHORT.iter_unpack(raw),ticks,strict=True)):
        action=mark&7
        tokens=(mark>>3)&511
        reads=(mark>>12)&7
        launched=mark>>15
        event=bits&7
        inspect=(bits>>3)&1
        s=state[0]
        if (event>4 or bits>63 or launched!=(event==4) or
            (inspect and event not in (2,4)) or (launched and action not in (1,2,3)) or
            (arm in ("shadow","mute12") and event) or
            (arm!="shadow" and reads!=int(event==3))):
            raise ValueError(("actions and allocations disagree",arm,i))
        if event in (2,4):
            require(i-last>=6,"verification spacing",arm,i)
            last=i
        role+=inspect
        started+=inspect*launched
        paid+=action==6
        moves+=action in (1,2,3)
        tokens_paid+=tokens
        lookups+=reads
        cross+=launched
        for k,x in enumerate((int(action==6),reads,launched)):
            totals[k]+=x-window[k][i%32]
            window[k][i%32]=x
            if totals[k]>peaks[k]:
                require(totals[k]<=maxes[k],"over budget",arm,i)
                peaks[k]=totals[k]
        state,value,high,hit,_,cost,add,_=physical(state,tick,i,action,tokens)
        if bits>>4!=high+2*hit:
            raise ValueError(("receipt discrepancy",arm,i))
        gap=state[1]
        position.update(TICK.pack(mark,bits,s,*gap,*add))
        if hit:
            job=tick[2][s]
            if not first and memory[s] is not None and memory[s]!=job:
                first=i+1
            memory[s]=job
            hits+=1
        D+=value
        samples+=high
        peak=max(gap)
        saturated+=peak>=1.
        fee+=cost
        if peak>.75:
            excess+=peak-.75
        if high:
            longest=max(longest,i-ends[5])
        else:
            ends[5]=i
        for j,d in enumerate(gap):
            mass[j]+=d
            if d<.75:
                ends[j]=i
            else:
                high_count[j]+=1
                single=max(single,i-ends[j])
        part=blocks[i//(n//10)]
        part[0]+=value
        part[1]+=high
        part[2]+=peak>=1.
        if i in openings:
            current=openings[i]
            stop=i+32
            pending=True
        if i<stop:
            if add[current]>0.:
                pending=False
            wait+=pending
            urgent+=gap[current]
            rest+=sum(x for j,x in enumerate(gap) if j!=current)/4.
    blocks=[[v/(n//10) for v in slot] for slot in blocks]
    count=len(openings)
    computed=dict(first=first,physical=position.hexdigest(),D=D/n,S=samples/n,L=longest,Y=single,
            C=saturated/n,high=samples,cap=saturated,excess=excess/n,need=[x/n for x in mass],
            need_high=high_count,blocks=blocks,D0=blocks[0][0],D9=blocks[-1][0],
            S0=blocks[0][1],S9=blocks[-1][1],trend=blocks[-1][1]-blocks[0][1],peak=peaks,
            windows=count,T=wait/count if count else None,U=urgent/(32*count) if count else None,
            N=rest/(32*count) if count else None,moves=moves,hits=hits,paid=paid,reads=lookups,
            cross=cross,tokens=tokens_paid,fees=fee,role_offers=role,role_checks=started)
    for key,value in computed.items():
        require(same(row[key],value),"reconstruction",arm,key,row[key],value)
    return raw



def manifest(stage):
    p=HERE/"frozen221.json"
    lock=json.loads(p.read_bytes())
    contract=lock["protocol"][stage]
    start,n,steps,cases,methods=contract
    generator=Random("IDDCD/221/allocations/"+stage)
    build=digest(p)
    for k in range(start,start+n):
        stream=generator.getrandbits(64)
        for case in cases:
            yield k,stream,case,steps,methods,build


def verify_game(pair):
    spec,row=pair
    k,stream,case,steps,methods,build=spec
    require((row["seed"],row["stream"],row["case"],row["steps"],row["build"])==
            (k,stream,case,steps,build) and set(row["arms"])==set(methods),
            "unexpected scenario",k,case)
    initial,clock,window,signature=reconstruct(k,case,steps)
    require(signature==row["calendar"],"unmatched scenario",k,case)
    history={}
    for method,record in row["arms"].items():
        try:
            history[method]=replay(method,record,initial,clock,window)
        except Exception as mismatch:
            raise AssertionError(("replay failure",k,case,method)) from mismatch
    n=row["arms"]["adaptive220"]["first"] or steps
    for m,h in history.items():
        if m in ("local","confirm") or (m.endswith("221") and m not in ("nocross221","noassist221")):
            require(h[:n*3]==history["adaptive220"][:n*3],"too early",m,k,case)
    return (k,case,len(methods),steps*len(methods),len(window)*len(methods),
            sha256(b"".join(history[m] for m in sorted(methods))).hexdigest())


def verify_file(stage,path,workers=1):
    from itertools import islice
    h=sha256()
    games=periods=paths=actions=0
    jobs=zip(manifest(stage),load_rows(path),strict=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        while rows:=list(islice(jobs,4*workers)):
            for seed,case,count,times,windows,hashcode in pool.map(verify_game,rows):
                h.update(f"{seed}/{case}/{hashcode}\n".encode())
                games+=1
                paths+=count
                actions+=times
                periods+=windows
                if games%50==0 or games==1:
                    print(stage,games,actions,flush=True)
    return dict(stage=stage,games=games,paths=paths,steps=actions,windows=periods,
                action_digest=h.hexdigest(),file=digest(path))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("stage",choices=("matrix","retention","sustained","all"))
    p.add_argument("--data",type=Path,default=HERE,help="folder with .jsonl.gz")
    p.add_argument("--out",type=Path,default=HERE)
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--check",action="store_true")
    opts=p.parse_args()
    for name in (("matrix","retention","sustained") if opts.stage=="all" else (opts.stage,)):
        result=verify_file(name,opts.data/(name+"221.jsonl.gz"),opts.jobs)
        dest=opts.out/(name+"_physical221.json")
        if opts.check:
            require(json.loads(dest.read_bytes())==result,"physical archive differs")
        else:
            save_json(dest,result)
        print(result,flush=True)

