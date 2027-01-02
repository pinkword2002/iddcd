"""Controller-free audit. Only imports the old numeric checker and the manifest.

Independent clock, workload, decimal parser, outage and role assignment.
No simulator, policy or transfer adapter imports.
"""
from base64 import b64decode
from bisect import bisect_right
from collections import Counter, deque
from decimal import Decimal
from hashlib import sha256
from itertools import accumulate, groupby
from math import fsum
from random import Random
from struct import Struct
import csv
import gzip
import json

from check218 import DRIFT, physical, require, road_layout, same
from .plan import (ARCHIVE, ARMS, AUDIT, DATA, FIRST, N, SOURCE_SHA, TASKS,
                   digest, draw, save, verify_lock)

WIRE = Struct("<HBI")
VECTOR = Struct("<5d")
PERIODS = dict(weather=(46,141), earlier=(142,253), later=(254,365))


def records():
    require(digest(DATA)==SOURCE_SHA, "bad input")
    raw = {}
    with DATA.open(encoding="ascii", newline="") as f:
        for r in csv.DictReader(f):
            h = (int(r["day"])-1)*24 + int(r["hr"])
            require(h not in raw and 0<=h<8760,"clock")
            fields = []
            for k,s in zip(("temp","hum","windspeed","casual","registered"),
                           (100,100,10000,1,1),strict=True):
                x = Decimal(r[k])*s
                require(int(x)==x,"source precision")
                fields.append(int(x))
            require(sum(fields[3:])==int(r["bikers"]), "rental totals")
            raw[h] = tuple(fields)+(r["weathersit"]!="clear",)
    require(len(raw)==8645, "source coverage")
    return raw


def period(raw,name,dev=False):
    a,b = (1,45) if dev else PERIODS[name]
    return [raw.get(i) for i in range((a-1)*24,b*24)]


def calendar(seed,name,rows):
    """Build the same world from numeric indices and past records."""
    m = Random(f"map/pristine/{seed}")
    r = Random(f"rules/pristine/{seed}")
    z = Random(f"signals/pristine/{seed}")
    order = list(range(20))
    m.shuffle(order)
    roads = road_layout(order,m)
    root = (order[0],tuple(r.uniform(.11,.4) for _ in DRIFT),(0,)*20,0)
    base = list(range(5))*4
    r.shuffle(base)
    buttons = tuple(r.randrange(2)+4 for _ in base)
    r.randint(1,3)
    rates = DRIFT
    phases = [(tuple(base),frozenset(),-1)]*len(rows)
    edits = []
    for j in range(96,len(rows),96):
        prev = list(filter(None,rows[j-24:j]))
        n = len(prev)
        if n<12:
            continue
        if name=="weather":
            damp = sum(row[1] for row in prev)
            wind = sum(row[2] for row in prev)
            origin = (damp//(10*n))%5
            step = 1+(wind//(400*n))%4
            count = 1+int(damp>=60*n)+2*int(wind>=1800*n)
            level = sum(row[5] for row in prev)
        else:
            newcomers = sum(row[3] for row in prev)
            total = newcomers+sum(row[4] for row in prev)
            origin = (total//(40*n))%5
            step = 1+(10*newcomers//max(1,total))%4
            count = 1+int(total>=65*n)+int(total>=125*n)+int(100*newcomers>=10*max(1,total))
            level = sum(row[3]+row[4]>=150 for row in prev)
        other = (origin+step)%5
        back = origin
        if name=="third":
            back = (other+1)%5
            if back==origin:
                back = (back+1)%5
        swap = {origin:other,other:back}
        if name=="third":
            swap[back] = origin
        seen = Counter()
        shifted = list(base)
        for s,k in enumerate(base):
            if k in swap and seen[k]<count:
                shifted[s] = swap[k]
            seen[k] += 1
        span = 18+6*min(level//5,4)
        blocked = frozenset(i for i,k in enumerate(base) if k in (origin,other))
        edits.append([j,origin,other,back,count,span])
        for t in range(j,min(j+24,len(rows))):
            phases[t] = tuple(base),blocked,origin
        for t in range(j+24,min(j+24+span,len(rows))):
            phases[t] = tuple(shifted),frozenset(),-1
    ticks = []
    for t,(role,blocked,u) in enumerate(phases):
        if t and not t%127:
            rates = tuple(a*r.uniform(.72,1.36) for a in DRIFT)
        x = [z.random() for _ in range(21)]
        work = x[0]<.51 and x[13]<.84 and x[14]<.54
        rate = tuple(v+.02*(k==u) for k,v in enumerate(rates))
        ticks.append((roads,buttons,role,blocked,rate,x[15]<.18,work,.40+.17*x[16],x[17]<.044))
    return root,ticks,edits


def workload(data):
    """Prefix sums and independently calculated inclusive window boundaries."""
    hours = [j for j,r in enumerate(data) if r]
    indexes = [(bisect_right(hours,t-24),bisect_right(hours,t)) for t in range(len(data))]
    sums = [list(accumulate((data[j][k] for j in hours),initial=0)) for k in range(5)]
    times = list(accumulate(hours,initial=0))
    return indexes,sums,times


def track(x,n):
    raw = b64decode(x["path"],validate=True)
    require(len(raw)==WIRE.size*n,"bad trace")
    return list(WIRE.iter_unpack(raw))


def score(gaps):
    top = [max(d) for d in gaps]
    def longest(xs):
        return max((sum(1 for _ in run) for ok,run in groupby(xs,lambda x:x>=.75)
                    if ok),default=0)
    return dict(S=sum(x>=.75 for x in top)/len(top),
                C=top.count(1.)/len(top),D=fsum(map(sum,gaps))/(5*len(gaps)),
                L=longest(top),Y=max(map(longest,zip(*gaps))))


def replay(record,start,ticks,work):
    """Each row includes a full hash of unrounded post-action physical states."""
    n = len(ticks)
    state = start
    path = track(record,n)
    queues = [deque() for _ in range(3)]
    seen = -100
    fees = Counter()
    shp = sha256()
    book = sha256()
    gaps = []
    cursor,done,sums = [0]*5,[0]*5,[0]*5
    lag = 0
    for t,(raw,flags,hid) in enumerate(path):
        cmd,tokens,read,launch = raw&7, (raw>>3)&511, (raw>>12)&7, raw>>15
        code = flags&7
        require(0<=hid<1<<20 and 0<=flags<64 and code<=4 and (not flags&8 or code in (2,4))
                and read==(code==3) and launch==(code==4)
                and (not launch or cmd in (1,2,3)), "invalid flag",t)
        if code in (2,4):
            require(t-seen>=6,"cross-site clock",t)
            seen = t
        for q,use,limit in zip(queues,(cmd==6,read,launch),(2,10,4),strict=True):
            if use:
                while q and q[0]+32<=t:
                    q.popleft()
                q.append(t)
                require(len(q)<=limit,"rolling budget",t)
        tick = ticks[t]
        pay = tick[2][state[0]]
        if work:
            limits,totals,times = work
            left,right = limits[t]
            i = max(cursor[pay],left)
            if i>=right:
                tick = tick[:3]+(tick[3]|{state[0]},)+tick[4:]
        state,_,severe,hit,*_ = physical(state,tick,t,cmd,tokens)
        require(flags>>4==severe+2*hit,"action and delivery differ",t)
        if work and hit:
            j = min(i+12,right)
            require(j>i,"empty service")
            cursor[pay] = j
            value = totals[pay][j]-totals[pay][i]
            waited = (j-i)*t - (times[j]-times[i])
            sums[pay] += value
            done[pay] += j-i
            lag += waited
            book.update(("%d,%d,%d,%d,%d\n" % (t,pay,j-i,value,waited)).encode())
        fees.update(steps=1,success=hit,checks=int(cmd==6),reads=read,launch=launch,tokens=tokens)
        gaps.append(state[1])
        shp.update(VECTOR.pack(*state[1]))
    if work:
        end = [right-max(left,c) for c in cursor]
        expired = [right-d-e for d,e in zip(done,end,strict=True)]
        require(record["jobs"]==dict(issued=right*5,done=done,expired=expired,end=end,
                sums=sums,batches=fees["success"],lag=lag,ledger=book.hexdigest()),
                "local ledger, throughput or deadline mismatch")
    else:
        require(record["jobs"] is None,"unexpected work")
    require(record["physical"]==shp.hexdigest(),"physical trajectory mismatch")
    for k,part in (("score",gaps),("early",gaps[:512]),("later",gaps[512:])):
        for metric,value in score(part).items():
            same(record[k][metric],value)
    routes = record["routes"]
    require(sum(routes.get(k,0) for k in ("normal","familiar","direct"))==n,"routing total")
    return fees


def audit(row,raw,dev=False):
    seed = row["seed"]
    require(set(row["target"])==set(TASKS),"target tasks")
    total = Counter()
    for task in ("weather",*TASKS):
        sid,stream = draw(seed,task)
        target_name = ("later" if Random(f"IDDCD/237/window/{sid}").getrandbits(1) else "earlier")
        data = period(raw,task if task=="weather" else target_name,dev)
        root,ticks,_ = calendar(sid,task,data)
        work = None if task=="weather" else workload(data)
        arms = {"source":row["source"]} if task=="weather" else row["target"][task]
        if work:
            require(set(arms)==set(ARMS),"arm membership")
        for name,r in arms.items():
            require((r["sid"],r["stream"])==(sid,stream),"paired seed or RNG")
            total.update(replay(r,root,ticks,work))
            total["paths"] += 1
    packet = row["packet"]
    if packet["timer"]==[2,0,24,6] and packet["except"]==["mode",12,False]:
        for task in TASKS:
            require(row["target"][task]["clock"]==row["target"][task]["fixed"],
                    "identical transferred and public timers diverged")
    for arm in ARMS:
        first,second = [track(row["target"][key][arm],len(data)) for key in TASKS]
        require(first[:120]==second[:120],"matched-prefix violation",arm)
    return total


def rows():
    seal = verify_lock()
    with gzip.open(ARCHIVE,"rb") as f:
        for seed,line in zip(range(FIRST,FIRST+N),f,strict=True):
            result = json.loads(line)
            require(result.pop("seal")==seal and result["seed"]==seed,"archive binding")
            yield result


def verify():
    raw = records()
    total = Counter()
    detail = {}
    for interval in PERIODS:
        segment = period(raw,interval)
        scenarios = ("weather",) if interval=="weather" else TASKS
        episodes = {task:calendar(draw(FIRST,task)[0],task,segment)[2] for task in scenarios}
        detail[interval] = dict(hours=len(segment),missing=segment.count(None),episodes=episodes)
    assignments = Counter()
    for i,r in enumerate(rows()):
        total.update(audit(r,raw))
        k = Random(f"IDDCD/237/window/{r['seed']+100}").getrandbits(1)
        assignments[("earlier","later")[k]] += 1
        if (i+1)%8==0:
            print("audited",i+1,"of",N,flush=True)
    out = dict(archive=digest(ARCHIVE),lock=verify_lock(),totals=dict(total),inputs=detail,assigned=dict(assignments))
    if AUDIT.exists():
        require(json.loads(AUDIT.read_bytes())==out,"prior audit changed")
    else:
        save(AUDIT,out)
    print(dict(total))


if __name__=="__main__":
    verify()
